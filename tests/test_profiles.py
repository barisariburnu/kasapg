import secrets
import io
import json
import paramiko
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kasapg.profiles import Store, validate, target_dsn
from kasapg.postgres import profile
from kasapg.source import Problem, scan, connection


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "archives"
        self.base.mkdir()
        for path, value in (("BACKUPS", self.base), ("PRIVATE", self.root/"private")):
            setting = patch("kasapg.profiles."+path, value)
            setting.start()
            self.addCleanup(setting.stop)
        self.store = Store(self.root)
        self.target = dict(kind="target", name="Sandbox", host="db.example.invalid",
                           port=5432, user="writer", database="demo", schema="copy",
                           password=secrets.token_urlsafe(28)+"' =\\")
        self.storage = dict(kind="storage", name="Local", mode="local", directory="")

    def test_key_selection_is_scoped(self):
        folder = self.root / "private" / "databasus"
        folder.mkdir(parents=True)
        (folder / "sample").write_bytes(secrets.token_bytes(32))
        key = self.store.save(dict(self.storage, decryption_key="sample", recursive=False, stable_seconds=90))
        conf = self.store.config(key)
        self.assertEqual(conf["decryption_key"], folder / "sample")
        self.assertFalse(conf["recursive"])
        self.assertEqual(conf["stable_seconds"], 90)
        with self.assertRaises(Problem):
            self.store.save(dict(self.storage, id=key, decryption_key="../outside"))
        with self.assertRaises(Problem):
            self.store.save(dict(self.storage, id=key, scan_seconds=1))

    def test_uploaded_key_is_encrypted_scoped_and_pinned(self):
        private = paramiko.RSAKey.generate(2048)
        host = paramiko.RSAKey.generate(2048)
        text = io.StringIO()
        private.write_private_key(text)
        remote = dict(self.storage, mode="sftp", directory="/", host="files.example.invalid",
                      user="reader", port=22, fingerprint=host.fingerprint)
        for invalid in (dict(ssh_upload="invalid"), dict(ssh_upload=text.getvalue(), fingerprint="")):
            with self.assertRaises(Problem):
                self.store.save(dict(remote, **invalid))
        key = self.store.save(dict(remote, ssh_upload=text.getvalue()))
        self.assertNotIn(b"PRIVATE KEY", self.store.path.read_bytes())
        store = Store(self.root)
        self.assertTrue(store.public()[0]["has_upload"])
        self.assertNotIn("PRIVATE KEY", json.dumps(store.public()))
        store.save(dict(remote, id=key, name="Renamed"))
        with self.assertRaises(Problem):
            store.save(dict(remote, id=key, host="other.example.invalid"))
        with patch("kasapg.source.paramiko.SSHClient") as ssh:
            client = ssh.return_value.__enter__.return_value
            client.open_sftp.return_value.__enter__.return_value.normalize.return_value = "/"
            with connection(store.config(key)):
                policy = client.set_missing_host_key_policy.call_args.args[0]
                policy.missing_host_key(client, remote["host"], host)
                with self.assertRaises(Problem):
                    policy.missing_host_key(client, remote["host"], private)
                self.assertEqual(client.connect.call_args.kwargs["pkey"].fingerprint, private.fingerprint)
        store.save(dict(self.storage, id=key))
        self.assertNotIn("ssh_upload", store.data[key])

    def test_password_roundtrip_and_no_redirect(self):
        tid = self.store.save(self.target)
        store = Store(self.root)
        self.assertNotIn(self.target["password"].encode(), store.path.read_bytes())
        self.assertNotIn("password", store.public()[0])
        edit = dict(self.target, id=tid, name="Renamed", password="")
        store.save(edit)
        self.assertEqual(profile(target_dsn(store.data[tid]))["password"], self.target["password"])
        with self.assertRaises(Problem):
            store.save(dict(edit, host="elsewhere.example.invalid"))
        with self.assertRaises(Problem):
            store.save(dict(edit, sslmode="disable"))
        self.assertEqual(store.data[tid]["host"], self.target["host"])

    def test_references(self):
        tid = self.store.save(self.target)
        sid = self.store.save(self.storage)
        src = dict(kind="source", name="Demo", storage=sid, label="demo", target=tid)
        key = self.store.save(src)
        for used in (tid, sid):
            with self.assertRaises(Problem):
                self.store.delete(used)
        with self.assertRaises(Problem):
            self.store.save(dict(src, name="Other", target=sid))
        self.store.delete(key)
        self.store.delete(tid)
        self.assertNotIn(tid, Store(self.root).data)

    def test_storage_isolation(self):
        for directory in ("../private", "/etc", "a/../b", r"C:\other"):
            with self.assertRaises(Problem):
                validate(dict(self.storage, directory=directory))
        for folder in ("one", "two"):
            path = self.base/folder
            path.mkdir()
            (path/"demo.dump").write_bytes(b"PGDMPdemo")
        a,b = [self.store.save(dict(self.storage, name=name, directory=name)) for name in ("one","two")]
        left, right = [scan(self.store.config(k))[0] for k in (a,b)]
        self.assertNotEqual(left["id"], right["id"])

    def test_tamper_rejected(self):
        self.store.save(self.target)
        raw = bytearray(self.store.path.read_bytes())
        raw[-1] ^= 1
        self.store.path.write_bytes(raw)
        with self.assertRaises(Problem):
            Store(self.root)

    def test_invalid_profile(self):
        for changes in ({"host":"/tmp"}, {"port":0}, {"sslmode":"prefer"}, {"user":""},
                        {"sslrootcert":"/arbitrary"}, {"database":"x=1"}, {"schema":"pg_catalog"}):
            with self.assertRaises(Problem):
                self.store.save(dict(self.target, **changes))
