import secrets
import tempfile
import unittest
from pathlib import Path

from kasapg.auth import enroll, matches
from kasapg.source import Problem


class Enrollment(unittest.TestCase):
    def test_first_run_only(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "verifier"
            password = secrets.token_hex(24)
            self.assertFalse(matches(path, password))
            with self.assertRaises(Problem):
                enroll(path, "short")
            enroll(path, password)
            self.assertNotIn(password.encode(), path.read_bytes())
            with self.assertRaises(Problem):
                enroll(path, secrets.token_hex(24))
            self.assertTrue(matches(path, password))
            self.assertFalse(matches(path, "wrong"))
