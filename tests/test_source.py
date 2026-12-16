import base64
import hashlib
import json
import secrets
import struct
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from kasapg import postgres, source


class Catalog(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.backups = self.root / "archives"
        self.backups.mkdir()
        self.key = secrets.token_bytes(32).hex().encode()
        keyfile = self.root / "test_key"
        keyfile.write_bytes(self.key)
        self.config = dict(mode="local", id="test", root=str(self.backups), stable_seconds=0,
                           decryption_key=keyfile)

    def test_no_implicit_source(self):
        with self.assertRaises(TypeError):
            source.scan()

    def test_sftp_root_and_host_verification(self):
        config = dict(mode="sftp", root="/", host="files.example.invalid", port=22,
                      user="reader", known_hosts="known_hosts", ssh_key="key")
        with patch.object(source.paramiko, "SSHClient") as ssh:
            client = ssh.return_value.__enter__.return_value
            remote = client.open_sftp.return_value.__enter__.return_value
            remote.normalize.return_value = "/"
            with source.connection(config) as (root, _):
                self.assertEqual(root, "/")
            client.load_host_keys.assert_called_once_with("known_hosts")
            policy = client.set_missing_host_key_policy.call_args.args[0]
            self.assertIsInstance(policy, source.paramiko.RejectPolicy)
            with self.assertRaises(source.Problem):
                with source.connection(dict(config, root="/elsewhere")):
                    self.fail("Unexpected remote path")

    def test_storage_options(self):
        sub = self.backups / "sub"
        sub.mkdir()
        (sub / "sample").write_bytes(b"PGDMPtest")
        self.assertEqual(source.scan(dict(self.config, recursive=False)), [])
        row, = source.scan(dict(self.config, stable_seconds=60))
        self.assertIn("Yazılıyor", row["reason"])

    def pair(self):
        ident = str(uuid.uuid4())
        salt, iv = secrets.token_bytes(16), secrets.token_bytes(12)
        meta = {"encryption": "ENCRYPTED", "backupId": ident,
                "encryptionIV": base64.b64encode(iv).decode(),
                "encryptionSalt": base64.b64encode(salt).decode()}
        aes = AESGCM(hashlib.pbkdf2_hmac("sha256", self.key+ident.encode(), salt, 100000, 32))
        archive = self.backups / ("demo-20000101-000000-"+ident)
        archive.with_suffix(".metadata").write_text(json.dumps(meta))
        with archive.open("wb") as stream:
            stream.write(source.MAGIC+b"\0"*56)
            for i, block in enumerate((b"PGDMP", b"example")):
                payload = aes.encrypt(iv[:4] + i.to_bytes(8,"big"), block, None)
                stream.write(struct.pack(">I", len(payload))+payload)
        return archive

    def test_encrypted_pair(self):
        self.pair()
        row, = source.scan(self.config)
        self.assertTrue(row["paired"] and row["encrypted"])
        self.assertNotIn("encryptionIV", row)
        with source.archive(row, self.root, self.config) as path:
            self.assertEqual(path.read_bytes(), b"PGDMPexample")

    def test_locked_can_list(self):
        self.pair()
        row, = source.scan(dict(self.config, decryption_key=None))
        self.assertIn("anahtar", row["reason"])

    def test_corrupt_chunk(self):
        archive = self.pair()
        archive.write_bytes(archive.read_bytes()[:-1])
        with self.assertRaises(source.Problem):
            with source.archive(source.scan(self.config)[0], self.root, self.config):
                self.fail("Bad authentication accepted")

    def test_missing_and_changed_metadata(self):
        meta = self.pair().with_suffix(".metadata")
        row, = source.scan(self.config)
        meta.write_text("{}")
        with self.assertRaises(source.Problem):
            with source.archive(row, self.root, self.config):
                self.fail()
        meta.unlink()
        self.assertTrue(source.scan(self.config)[0]["reason"])

    def test_local_and_orphan(self):
        path = self.backups / "sub"
        path.mkdir()
        (path/"sample").write_bytes(b"PGDMPtest")
        (self.backups/"missing.metadata").write_text("{}")
        rows = source.scan(self.config)
        self.assertEqual(len(rows), 2)
        self.assertEqual(sum(bool(i["reason"]) for i in rows), 1)
        with self.assertRaises(source.Problem):
            source.checked(self.backups, None, "../test_key")

    def test_catalog_types(self):
        listing = """;     Format: CUSTOM
;     dbname: demo
1; 1 1 SCHEMA - sample owner
2; 1 1 TABLE sample abc owner
3; 1 1 TABLE DATA sample abc owner
4; 1 1 TABLE DATA sample extra owner
5; 1 1 TABLE sample two words owner"""
        with patch.object(postgres,"run",return_value=listing):
            cat = postgres.inspect("synthetic")
        self.assertEqual((cat["count"], cat["unmatched"], cat["ambiguous"]), (1,1,1))
        self.assertEqual(cat["schemas"][0]["tables"][0]["data_id"], "3")

    def test_unsafe_destinations(self):
        for name in ("pg_catalog", "information_schema", "a.b", "", "a"*64, "a\nb"):
            with self.assertRaises(source.Problem):
                postgres.identifier(name)
