"""Single-writer encrypted profile store, independent of the backup and restore servers."""
import json
import os
import re
import secrets
import tempfile
from pathlib import Path, PurePosixPath

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg.conninfo import make_conninfo

from . import postgres
from .source import Problem

FIELDS = {
    "storage": {"mode", "directory", "host", "port", "user"},
    "source": {"storage", "label", "target"},
    "target": {"host", "port", "user", "database", "schema", "sslmode", "password"},
}
ENDPOINT = ("host", "port", "user", "database", "sslmode")
CONTEXT = b"kasapg-profiles-v1"


def validate(raw, previous=None):
    kind = raw.get("kind")
    if not isinstance(kind, str) or kind not in FIELDS or raw.keys() - FIELDS[kind] - {"kind", "name", "id", "enabled"}:
        raise Problem("Profil alanları geçersiz.")
    if previous and previous["kind"] != kind:
        raise Problem("Profil türü değiştirilemez.")
    row = {"kind": kind, "enabled": raw.get("enabled", True)}
    if type(row["enabled"]) is not bool:
        raise Problem("Profil durumu geçersiz.")

    def field(key, required=True, limit=128, default=""):
        value = raw.get(key, default)
        if not isinstance(value, str) or len(value) > limit or not value.isprintable() or (required and not value.strip()):
            raise Problem("Gerekli alanları ve girdi uzunluklarını kontrol edin.")
        row[key] = value.strip()
        return row[key]

    field("name", limit=80)
    if kind == "source":
        field("storage")
        field("label")
        field("target", False)
        return row

    if kind == "storage":
        mode = field("mode")
        directory = field("directory", mode == "sftp", 512)
        if mode not in ("local", "sftp") or "\\" in directory or ":" in directory or ".." in directory.split("/"):
            raise Problem("Dizin geçersiz.")
        if (mode == "sftp") != PurePosixPath(directory).is_absolute():
            raise Problem("Yerel dizin köke göre, SFTP dizini mutlak olmalı.")
        if mode == "local":
            if not local_root():
                raise Problem("Önce izinli yerel yedek kökünü bağlayın.")
            return row
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:-]*", field("host", limit=253)):
        raise Problem("Sunucu adı veya IP adresi geçersiz.")
    port = raw.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise Problem("Port 1 ile 65535 arasında olmalı.")
    row["port"] = port
    field("user")
    if kind == "target":
        postgres.identifier(field("database"))
        if field("schema", False):
            postgres.identifier(row["schema"])
        if field("sslmode", default="verify-full") not in ("verify-full", "require", "disable"):
            raise Problem("TLS ayarı geçersiz.")
        password = raw.get("password", "")
        if not isinstance(password, str) or len(password) > 4096 or "\0" in password:
            raise Problem("Parola biçimi geçersiz.")
        if not password and previous and all(row[k] == previous[k] for k in ENDPOINT):
            password = previous["password"]
        if not password:
            raise Problem("Yeni veya bağlantı bilgileri değişen hedef için parola girin.")
        row["password"] = password
    return row


def local_root():
    return os.getenv("LOCAL_BACKUP_ROOT") or (
        os.getenv("BACKUP_DIR") if os.getenv("BACKUP_SOURCE", "local") == "local" else None)


def target_dsn(row):
    params = {k: row[k] for k in ("host", "port", "user", "password", "sslmode")}
    if row["sslmode"] == "verify-full" and os.getenv("TARGET_CA_FILE"):
        params["sslrootcert"] = os.environ["TARGET_CA_FILE"]
    return make_conninfo(dbname=row["database"], **params)


def check_target(row):
    db = postgres.profile(target_dsn(row))
    with postgres.connect(db) as conn:
        if conn.info.server_version // 10000 != 16:
            raise Problem("Hedef PostgreSQL 16 olmalı.")
        if conn.execute("SELECT rolsuper FROM pg_roles WHERE rolname=current_user").fetchone()[0]:
            raise Problem("Süper kullanıcı hedef profili olarak kullanılamaz.")
        return [r[0] for r in conn.execute("""
            SELECT nspname FROM pg_namespace
            WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
              AND has_schema_privilege(oid,'CREATE') ORDER BY nspname
        """)]


class Store:
    def __init__(self, work):
        self.path = work / "profiles.enc"
        dbfile = os.getenv("PROFILE_DB_FILE")
        self.db = Path(dbfile).read_text().strip() if dbfile else None
        if dbfile and not self.db:
            raise Problem("Profil veritabanı bağlantı dosyası boş.")
        if self.db:
            with psycopg.connect(self.db, connect_timeout=8) as conn:
                conn.execute("CREATE TABLE IF NOT EXISTS kasapg_profiles (id int PRIMARY KEY, payload bytea NOT NULL)")
                row = conn.execute("SELECT payload FROM kasapg_profiles WHERE id=1").fetchone()
                blob = bytes(row[0]) if row else None
        else:
            blob = self.path.read_bytes() if self.path.exists() else None
        external = os.getenv("PROFILE_KEY_FILE")
        if external:
            key = Path(external).read_bytes()
        else:
            folder = Path(os.getenv("PROFILE_KEY_DIR") or work / "keys")
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            path = folder / "profiles.key"
            if not path.exists() and blob is None:
                with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY |
                                      getattr(os, "O_BINARY", 0), 0o600), "wb") as stream:
                    stream.write(secrets.token_bytes(32))
            key = path.read_bytes()
        if len(key) != 32:
            raise Problem("Profil anahtarı 32 bayt olmalı.")
        self.cipher = AESGCM(key)
        try:
            self.data = {} if blob is None else json.loads(self.cipher.decrypt(blob[:12], blob[12:], CONTEXT))
        except (InvalidTag, ValueError) as exc:
            raise Problem("Profil deposu açılamadı. Anahtarı ve bütünlüğü kontrol edin.") from exc

    def _write(self, data):
        nonce = secrets.token_bytes(12)
        blob = nonce + self.cipher.encrypt(nonce, json.dumps(data).encode(), CONTEXT)
        if self.db:
            with psycopg.connect(self.db, connect_timeout=8) as conn:
                conn.execute("INSERT INTO kasapg_profiles VALUES (1,%s) ON CONFLICT(id) "
                             "DO UPDATE SET payload=excluded.payload", (blob,))
        else:
            with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False) as f:
                f.write(blob)
                f.flush()
                os.fsync(f.fileno())
            try:
                os.replace(f.name, self.path)
            finally:
                Path(f.name).unlink(missing_ok=True)
        self.data = data

    def public(self):
        return [{k: v for k, v in row.items() if k != "password"} for row in self.data.values()]

    def candidate(self, raw):
        key = raw.get("id", "")
        if not isinstance(key, str) or (key and key not in self.data):
            raise Problem("Profil bulunamadı.")
        row = validate(raw, self.data.get(key))
        if any(other["kind"] == row["kind"] and other["name"].casefold() == row["name"].casefold()
               and other["id"] != key for other in self.data.values()):
            raise Problem("Bu isimde bir profil zaten var.")
        if row["kind"] == "source":
            for field, kind in (("storage", "storage"), ("target", "target")):
                if row[field] and self.data.get(row[field], {}).get("kind") != kind:
                    raise Problem("Bağlı profil bulunamadı.")
            if any(p["kind"] == "source" and p["storage"] == row["storage"] and
                   p["label"] == row["label"] and p["id"] != key for p in self.data.values()):
                raise Problem("Bu depolama ve yedek grubu daha önce eklendi.")
        return dict(row, id=key or secrets.token_hex(16))

    def save(self, raw):
        row = self.candidate(raw)
        self._write({**self.data, row["id"]: row})
        return row["id"]

    def delete(self, key):
        if key not in self.data:
            raise Problem("Profil bulunamadı.")
        if any(key in (p.get("storage"), p.get("target")) for p in self.data.values()):
            raise Problem("Önce bu profili kullanan kaynak bağlantısını kaldırın.")
        self._write({k: v for k, v in self.data.items() if k != key})

    def config(self, key, candidate=None):
        row = candidate or self.data[key]
        if row["mode"] == "local":
            if not local_root():
                raise Problem("Yerel yedek kökü bağlı değil.")
            base = Path(local_root()).resolve(strict=True)
            root = base
            for part in PurePosixPath(row["directory"]).parts:
                root /= part
                if root.is_symlink() or root.is_junction() or not root.resolve().is_relative_to(base):
                    raise Problem("Yerel dizin izinli kökün dışında.")
            return dict(mode="local", id=key, root=str(root))
        return dict(mode="sftp", id=key, root=row["directory"], host=row["host"],
                    port=row["port"], user=row["user"])
