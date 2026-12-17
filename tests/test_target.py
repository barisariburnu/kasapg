"""Only simulated endpoints, no real credentials or connections."""
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import psycopg

from kasapg import app, postgres, profiles
from kasapg.source import Problem


class TargetSafety(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.store = profiles.Store(Path(work.name))
        self.raw = dict(kind="target", name="Test", host="db.example.invalid", port=5432,
                        user="operator", database="example", password=secrets.token_hex(24))
        self.row = self.store.candidate(self.raw)

    @patch("kasapg.postgres.connect")
    @patch("kasapg.profiles.socket.create_connection")
    def test_no_tls_downgrade_or_credentials(self, dial, connect):
        sock = dial.return_value.__enter__.return_value
        sock.recv.return_value = b"N"
        for mode in ("verify-full", "require"):
            with self.assertRaisesRegex(Problem, "TLS desteklemiyor"):
                profiles.check_target(dict(self.row, sslmode=mode))
        self.assertEqual(sock.sendall.call_args.args[0], bytes.fromhex("0000000804d2162f"))
        sock.recv.return_value = b"?"
        with self.assertRaisesRegex(Problem, "PostgreSQL"):
            profiles.check_target(self.row)
        connect.assert_not_called()

    @patch("kasapg.profiles.socket.create_connection")
    def test_network_failures_are_sanitized(self, dial):
        for cause, expected in [(TimeoutError, "zaman"), (ConnectionRefusedError, "reddedildi"),
                                (profiles.socket.gaierror, "çözümlenemedi")]:
            dial.side_effect = cause(self.raw["password"])
            with self.assertRaisesRegex(Problem, expected) as raised:
                profiles.check_target(self.row)
            self.assertNotIn(self.raw["password"], str(raised.exception))

    @patch("kasapg.postgres.connect")
    def test_libpq_diagnostics_hide_input(self, connect):
        for message, expected in [("password authentication failed", "parola"),
                                  ("certificate verify failed", "sertifika"),
                                  ("no pg_hba.conf entry", "pg_hba.conf"),
                                  ('database "demo" does not exist', "Veritabanı"),
                                  ("unknown failure", "bağlantı")]:
            connect.side_effect = psycopg.OperationalError(message + " " + self.raw["password"])
            with self.assertRaisesRegex(Problem, expected) as raised:
                postgres.target_connection({})
            self.assertNotIn(self.raw["password"], str(raised.exception))

    @patch("kasapg.app.check_target")
    def test_direct_save_requires_explicit_consent(self, check):
        check.return_value = dict(schemas=[], superuser=True, tls_supported=True)
        with patch.object(app, "store", self.store, create=True):
            self.assertTrue(app.save_profile(self.raw)["confirmation_required"])
            self.assertFalse(self.store.data)
            for invalid in ("true", 1, None):
                with self.assertRaises(Problem):
                    app.save_profile(dict(self.raw, confirm_superuser=invalid))
            key = app.save_profile(dict(self.raw, confirm_superuser=True))["id"]
            self.assertNotIn("confirm_superuser", self.store.data[key])
            self.assertNotIn("password", self.store.public()[0])
            self.assertTrue(app.save_profile(dict(self.raw, id=key, password=""))["confirmation_required"])

    @patch("kasapg.app.check_target", side_effect=Problem("offline"))
    def test_only_disabling_unchanged_target_works_offline(self, check):
        key = self.store.save(self.raw)
        with patch.object(app, "store", self.store, create=True):
            data = dict(self.raw, id=key, enabled=False, password="")
            app.save_profile(data)
            check.assert_not_called()
            self.assertFalse(self.store.data[key]["enabled"])
            with self.assertRaisesRegex(Problem, "offline"):
                app.save_profile(dict(data, enabled=True))
            self.assertFalse(self.store.data[key]["enabled"])

    def test_approval_must_be_explicit_and_plan_scoped(self):
        result = dict(superuser=True, schema="example", table="demo", functions=["example.validate(integer)"])
        with patch.dict(app.plans, {"once": (None, result, None, 0, "target")}), \
                patch.object(app, "submit") as submit:
            with self.assertRaisesRegex(Problem, "onay"):
                app.approve("once", app.Approval())
            with self.assertRaisesRegex(Problem, "onay"):
                app.approve("once", app.Approval(confirm_superuser=True))
            with self.assertRaisesRegex(Problem, "onay"):
                app.approve("once", app.Approval(confirm_functions=True))
            submit.assert_not_called()
            self.assertIn("once", app.plans)
            app.approve("once", app.Approval(confirm_superuser=True, confirm_functions=True))
            submit.assert_called_once()
            self.assertNotIn("once", app.plans)
            with self.assertRaises(Problem):
                app.approve("once", app.Approval(confirm_superuser=True))
