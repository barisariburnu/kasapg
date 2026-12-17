"""Single-writer encrypted profile store, independent of the backup and restore servers."""
import json
import os
import re
import secrets
import socket
import struct
import tempfile
from pathlib import Path, PurePosixPath

import psycopg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from psycopg.conninfo import make_conninfo

from . import postgres
from .source import Problem, read_ssh_key

FIELDS = {
    "storage": {"mode", "directory", "host", "port", "user", "ssh_key", "decryption_key",
                "recursive", "scan_seconds", "stable_seconds", "ssh_upload", "fingerprint"},
    "source": {"storage", "label", "target"},
    "target": {"host", "port", "user", "database", "schema", "sslmode", "password", "ca"},
}
ENDPOINT = ("host", "port", "user", "database", "sslmode", "ca")
CONTEXT = b"kasapg-profiles-v1"
BACKUPS = Path("/backups")
PRIVATE = Path("/run/private")


def available_files(group):
    folder = PRIVATE / group
    if not folder.is_dir() or folder.is_symlink():
        return []
    return sorted(p.name for p in folder.iterdir() if not p.is_symlink() and p.is_file()
                  and re.fullmatch(r"[\w-][\w.-]{0,127}", p.name))


def private_file(group, name):
    if not name:
        return None
    if name not in available_files(group):
        raise Problem("Seçilen anahtar veya sertifika dosyası kullanılamıyor.")
    return PRIVATE / group / name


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
        row["recursive"] = raw.get("recursive", True)
        if type(row["recursive"]) is not bool:
            raise Problem("Alt dizin seçimi geçersiz.")
        for key, default, lower in (("scan_seconds", 300, 30), ("stable_seconds", 60, 0)):
            value = raw.get(key, default)
            if type(value) is not int or not lower <= value <= 86400:
                raise Problem("Tarama veya bekleme süresi geçersiz.")
            row[key] = value
        private_file("databasus", field("decryption_key", False))
        mode = field("mode")
        directory = field("directory", mode == "sftp", 512)
        if mode not in ("local", "sftp") or "\\" in directory or ":" in directory or ".." in directory.split("/"):
            raise Problem("Dizin geçersiz.")
        if (mode == "sftp") != PurePosixPath(directory).is_absolute():
            raise Problem("Yerel dizin köke göre, SFTP dizini mutlak olmalı.")
        if mode == "local":
            return row
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.:-]*", field("host", limit=253)):
        raise Problem("Sunucu adı veya IP adresi geçersiz.")
    port = raw.get("port")
    if type(port) is not int or not 1 <= port <= 65535:
        raise Problem("Port 1 ile 65535 arasında olmalı.")
    row["port"] = port
    field("user")
    if kind == "storage":
        mounted = field("ssh_key", False)
        pin = field("fingerprint", False)
        if pin and not re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", pin):
            raise Problem("Sunucunun SHA256 ile başlayan OpenSSH parmak izini girin.")
        upload = raw.get("ssh_upload", "")
        if not isinstance(upload, str) or len(upload) > 32768 or (mounted and upload):
            raise Problem("Tek bir özel anahtar seçin. Dosya en fazla 32 KB olabilir.")
        if mounted:
            private_file("ssh", mounted)
        else:
            if not pin:
                raise Problem("Sunucunun doğrulanmış SSH parmak izini girin.")
            if not upload and previous and all(row[k] == previous.get(k) for k in
                                               ("host", "port", "user", "fingerprint")):
                upload = previous.get("ssh_upload", "")
            if not upload:
                raise Problem("Bu bağlantı için SSH özel anahtar dosyasını seçin.")
            read_ssh_key(upload)
            row["ssh_upload"] = upload
    if kind == "target":
        postgres.identifier(field("database"))
        if field("schema", False):
            postgres.identifier(row["schema"])
        if field("sslmode", default="verify-full") not in ("verify-full", "require", "disable"):
            raise Problem("TLS ayarı geçersiz.")
        private_file("ca", field("ca", False))
        password = raw.get("password", "")
        if not isinstance(password, str) or len(password) > 4096 or "\0" in password:
            raise Problem("Parola biçimi geçersiz.")
        if not password and previous and all(row[k] == previous.get(k, "") for k in ENDPOINT):
            password = previous["password"]
        if not password:
            raise Problem("Yeni veya bağlantı bilgileri değişen hedef için parola girin.")
        row["password"] = password
    return row


def target_dsn(row):
    params = {k: row[k] for k in ("host", "port", "user", "password", "sslmode")}
    if row["sslmode"] == "verify-full":
        params["sslrootcert"] = str(private_file("ca", row.get("ca")) or "/etc/ssl/certs/ca-certificates.crt")
    return make_conninfo(dbname=row["database"], **params)


def tls_supported(row):
    # PostgreSQL SSLRequest contains only a length and a protocol code.
    try:
        with socket.create_connection((row["host"], row["port"]), timeout=5) as sock:
            sock.sendall(struct.pack("!II", 8, 80877103))
            reply = sock.recv(1)
    except socket.gaierror:
        raise Problem("Sunucu adı çözümlenemedi. DNS ayarlarını kontrol edin.") from None
    except ConnectionRefusedError:
        raise Problem("Bağlantı reddedildi. PostgreSQL hizmetini ve portu kontrol edin.") from None
    except TimeoutError:
        raise Problem("TLS denetimi zaman aşımına uğradı. Ağ ve güvenlik duvarını kontrol edin.") from None
    except OSError:
        raise Problem("Hedefe erişilemedi. Sunucu adresini, portu ve ağı kontrol edin.") from None
    if reply not in (b"S", b"N"):
        raise Problem("Bu porttan geçerli PostgreSQL TLS yanıtı alınamadı.")
    return reply == b"S"


def check_target(row):
    supported = tls_supported(row)
    if not supported and row["sslmode"] != "disable":
        raise Problem("Sunucu TLS desteklemiyor. Parola gönderilmedi. Sunucuda TLS etkinleştirin "
                      "veya yalnızca izole bir ağda Kapalı seçeneğini kullanın.")
    db = postgres.profile(target_dsn(row))
    try:
        with postgres.target_connection(db) as conn:
            superuser = postgres.target_role(conn)
            schemas = [r[0] for r in conn.execute("""
                SELECT nspname FROM pg_catalog.pg_namespace
                WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
                  AND has_schema_privilege(oid,'CREATE') ORDER BY nspname
            """)]
            return dict(schemas=schemas, superuser=superuser, tls_supported=supported)
    except psycopg.Error:
        raise Problem("Bağlantı kuruldu ancak hedef rolü ve şema yetkileri okunamadı.") from None


class Store:
    def __init__(self, work, *, dbfile=None, keys=None, external=None):
        self.path = work / "profiles.enc"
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
        if external:
            key = Path(external).read_bytes()
        else:
            folder = keys or work / "keys"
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
        return [dict({k: v for k, v in row.items() if k not in ("password", "ssh_upload")},
                     has_upload=bool(row.get("ssh_upload"))) for row in self.data.values()]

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
        common = dict(mode=row["mode"], id=key, recursive=row.get("recursive", True),
                      stable_seconds=row.get("stable_seconds", 60),
                      decryption_key=private_file("databasus", row.get("decryption_key")))
        if row["mode"] == "local":
            base = BACKUPS.resolve(strict=True)
            root = base
            for part in PurePosixPath(row["directory"]).parts:
                root /= part
                if root.is_symlink() or root.is_junction() or not root.resolve().is_relative_to(base):
                    raise Problem("Yerel dizin izinli kökün dışında.")
            return dict(common, root=str(root))
        ssh_key = private_file("ssh", row.get("ssh_key"))
        if not ssh_key and not row.get("ssh_upload"):
            raise Problem("Depolama profilinde SSH anahtarı seçin.")
        return dict(common, root=row["directory"], host=row["host"], port=row["port"],
                    user=row["user"], ssh_key=ssh_key, known_hosts=PRIVATE / "known_hosts",
                    ssh_upload=row.get("ssh_upload"), fingerprint=row.get("fingerprint"))
