"""Only simulated endpoints, no real credentials or connections."""
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import psycopg
from pydantic import ValidationError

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
    def test_direct_save_checks_role_without_extra_prompt(self, check):
        check.return_value = dict(schemas=[], superuser=True, tls_supported=True)
        with patch.object(app, "store", self.store, create=True):
            key = app.save_profile(self.raw)["id"]
            check.assert_called_once()
            self.assertNotIn("password", self.store.public()[0])
            self.assertEqual(app.save_profile(dict(self.raw, id=key, password=""))["id"], key)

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

    def test_legacy_restore_flags_are_rejected_instead_of_copying_rows(self):
        request = dict(backup="example", schema_id="1", table_id="2",
                       schema="sample", table="demo", profile="test")
        self.assertEqual(app.Selection(**request).model_dump(by_alias=True, exclude_unset=True), request)
        for flag in ("structure", "standalone", "omit_external_keys"):
            with self.assertRaises(ValidationError):
                app.Selection(**request, **{flag: True})

    def test_multiple_table_ids_must_be_explicit_and_unambiguous(self):
        request = dict(backup="example", schema_id="1", schema="sample", profile="test")
        valid = app.Selection(**request, table_ids=["2", "3"])
        self.assertEqual(valid.table_ids, ["2", "3"])
        for invalid in ([], None, [""], ["2", "2"], ["2", 3]):
            with self.subTest(ids=invalid), self.assertRaises(ValidationError):
                app.Selection(**request, table_ids=invalid)
        for extra in (dict(table_id="2"), dict(table_id=""), dict(table="renamed")):
            with self.assertRaises(ValidationError):
                app.Selection(**request, table_ids=["2", "3"], **extra)

    def test_table_names_are_bound_to_the_exact_selection(self):
        request = dict(backup="example", schema_id="1", schema="sample", profile="test")
        names = {"3": "third", "2": "second"}
        valid = app.Selection(**request, table_ids=["2", "3"], table_names=names)
        self.assertEqual(valid.table_names, names)
        for invalid in ({}, {"2": "one"}, {"2": "one", "4": "two"}, {"2": "same", "3": "same"},
                        {"2": "", "3": "two"}, {"2": "a" * 64, "3": "two"}):
            with self.subTest(names=invalid), self.assertRaises(ValidationError):
                app.Selection(**request, table_ids=["2", "3"], table_names=invalid)
        with self.assertRaises(ValidationError):
            app.Selection(**request, table_names=names)
        with self.assertRaises(ValidationError):
            app.Selection(**request, table_ids=["2"], table_names={"2": "one"}, table="another")

    def test_approval_must_be_explicit_and_plan_scoped(self):
        result = dict(superuser=True, schema="example", table="demo")
        with patch.dict(app.plans, {"once": (None, result, None, 0, "target")}), \
                patch.object(app, "submit") as submit:
            app.approve("once")
            submit.assert_called_once()
            self.assertNotIn("once", app.plans)
            with self.assertRaises(Problem):
                app.approve("once")
