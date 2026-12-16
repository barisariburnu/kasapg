"""Local first-run enrollment. Keep only the salted scrypt verifier."""
import hashlib
import os
import secrets
import tempfile
from pathlib import Path

from .source import Problem


def verifier(password: str, salt: bytes) -> bytes:
    return salt + hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=1,
                                 dklen=32, maxmem=64 * 1024**2)


def enroll(path: Path, password: str):
    if len(password.strip()) < 16:
        raise Problem("Parola en az 16 karakter olmalı.")
    value = verifier(password, secrets.token_bytes(16))
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(value)
        f.flush()
        os.fsync(f.fileno())
    try:
        os.link(f.name, path)
    except FileExistsError:
        raise Problem("İlk kurulum tamamlanmış. Lütfen oturum açın.") from None
    finally:
        Path(f.name).unlink(missing_ok=True)


def matches(path: Path, password: str):
    if not path.is_file():
        return False
    data = path.read_bytes()
    return len(data) == 48 and secrets.compare_digest(data, verifier(password, data[:16]))
