"""Prevent common accidental disclosures without embedding any private denylist."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProjectPrivacy(unittest.TestCase):
    def test_examples_and_sources(self):
        patterns = [
            r"(?i)[A-Z]:[\\/]Users[\\/]|/(?:home|Users)/[^/\s]+/",
            r"\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b",
            r"(?i)-----BEGIN (?:OPENSSH |RSA |EC )?PRIVATE KEY-----",
            r"(?i)postgres(?:ql)?://[^/\s:]+:[^/\s]+@",
            r"(?i)[\w.-]+@[\w.-]+\.[a-z]{2,}",
            r"(?i)[a-z0-9_-]+-\d{8}-\d{6}-[0-9a-f-]{36}",
            r"(?i)\b[a-z0-9_-]+_backup_\d{4}-\d{2}-\d{2}",
        ]
        for glob in ("*.md", "docs/**/*.md", ".github/**/*.md", ".github/workflows/*.yml", "NOTICE", "kasapg/*.py", "kasapg/static/*.html", "kasapg/static/*.svg",
                     "frontend/*.json", "frontend/*.ts", "frontend/src/**/*.ts",
                     "frontend/src/**/*.tsx", "frontend/src/**/*.css", "tests/*.py",
                     "*.yaml", "tests/*.yaml", "Dockerfile", "*.txt", ".gitignore", ".dockerignore"):
            for file in ROOT.glob(glob):
                text = file.read_text(encoding="utf8")
                for pattern in patterns:
                    if re.search(pattern, text):
                        self.fail(f"Review private content in {file.relative_to(ROOT)}")

    def test_ignore_rules_default_deny(self):
        for name in (".gitignore", ".dockerignore"):
            lines = (ROOT / name).read_text().splitlines()
            first = next(line for line in lines if line and not line.startswith("#"))
            self.assertIn(first, {"*", "**"})
            for line in lines:
                if line.startswith("!"):
                    self.assertFalse(line.endswith((".dump", ".metadata", ".key", ".env", ".pem")))
