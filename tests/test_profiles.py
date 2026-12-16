import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from kasapg.profiles import Store, validate, target_dsn
from kasapg.postgres import profile
from kasapg.source import Problem, scan


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "archives"
        self.base.mkdir()
        env = patch.dict(os.environ, BACKUP_DIR=str(self.base), BACKUP_SOURCE="local",
                         PROFILE_KEY_DIR=str(self.root/"keys"), PROFILE_DB_FILE="",
                         PROFILE_KEY_FILE="", FILE_STABLE_SECONDS="0")
        env.start()
        self.addCleanup(env.stop)
        self.store = Store(self.root)
        self.target = dict(kind="target", name="Sandbox", host="db.example.invalid",
                           port=5432, user="writer", database="demo", schema="copy",
                           password=secrets.token_urlsafe(28)+"' =\\")
        self.storage = dict(kind="storage", name="Local", mode="local", directory="")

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
