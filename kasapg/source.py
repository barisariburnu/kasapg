"""Read-only filesystem and SFTP catalog. Never send cryptographic metadata to the UI."""
import base64
import hashlib
import json
import os
import posixpath
import re
import shutil
import stat
import struct
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from uuid import UUID

import paramiko
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MAGIC = b"PGRSUS01"
NAME = re.compile(r"^(.+)-(\d{8})-(\d{6})-([0-9a-fA-F-]{36})$")


class Problem(Exception):
    """Operator-facing error with no credentials or data values."""


def info():
    mode = os.getenv("BACKUP_SOURCE", "local")
    root = os.environ["BACKUP_DIR"]
    if mode not in ("local", "sftp") or not root.strip():
        raise Problem("BACKUP_SOURCE veya BACKUP_DIR geçersiz.")
    return dict(mode=mode, root=root, host=os.getenv("SSH_HOST") if mode == "sftp" else None)


@contextmanager
def connection(config=None):
    config = config or info()
    if config["mode"] == "local":
        root = Path(config["root"]).resolve(strict=True)
        if not root.is_dir():
            raise Problem("Yedek dizini bulunamadı.")
        yield root, None
        return
    with paramiko.SSHClient() as client:
        client.load_host_keys(os.path.expanduser(os.getenv("SSH_KNOWN_HOSTS") or "~/.ssh/known_hosts"))
        client.set_missing_host_key_policy(paramiko.RejectPolicy())
        key = os.getenv("SSH_KEY_FILE")
        client.connect(config["host"], port=int(config.get("port") or os.getenv("SSH_PORT", "22")),
                       username=config.get("user") or os.environ["SSH_USER"], key_filename=key or None,
                       allow_agent=not key, look_for_keys=not key, timeout=10,
                       auth_timeout=12, banner_timeout=12)
        with client.open_sftp() as sftp:
            sftp.get_channel().settimeout(45)
            root = config["root"]
            if not root.startswith("/") or sftp.normalize(root) != root.rstrip("/"):
                raise Problem("SFTP için doğrudan, mutlak bir dizin belirtin.")
            yield root.rstrip("/"), sftp


def walk(root, remote, prefix="", depth=0):
    if depth > 32:
        raise Problem("Dizinler en fazla 32 düzey iç içe olabilir.")
    path = posixpath.join(root, prefix) if remote else root / prefix
    if remote:
        entries = ((e.filename, e) for e in remote.listdir_attr(path))
    else:
        entries = ((e.name, e.stat(follow_symlinks=False)) for e in os.scandir(path))
    for name, attrs in entries:
        if name in ("", ".", "..") or "/" in name or "\\" in name:
            continue
        if getattr(attrs, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            continue
        rel = posixpath.join(prefix, name)
        if stat.S_ISREG(attrs.st_mode):
            yield rel, attrs
        elif stat.S_ISDIR(attrs.st_mode) and os.getenv("BACKUP_RECURSIVE", "true").lower() == "true":
            yield from walk(root, remote, rel, depth + 1)


def checked(root, remote, rel):
    parts = rel.split("/")
    path = root
    for part in parts:
        if part in ("", ".", "..") or "\\" in part:
            raise Problem("Geçersiz dosya yolu.")
        path = posixpath.join(path, part) if remote else path / part
        attrs = remote.lstat(path) if remote else path.lstat()
        if stat.S_ISLNK(attrs.st_mode) or getattr(attrs, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise Problem("Sembolik bağlantılar desteklenmiyor.")
    if not stat.S_ISREG(attrs.st_mode):
        raise Problem("Normal dosya gerekli.")
    return path, (attrs.st_size, getattr(attrs, "st_mtime_ns", attrs.st_mtime))


def opened(root, remote, rel):
    path, _ = checked(root, remote, rel)
    if remote:
        return remote.open(path, "rb")
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
    return os.fdopen(fd, "rb")


def metadata(root, remote, rel):
    with opened(root, remote, rel + ".metadata") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise Problem("Metadata dosyası çok büyük.")
    try:
        obj = json.loads(raw)
        if not isinstance(obj, dict):
            raise ValueError
        if "backupId" in obj:
            UUID(obj["backupId"])
        match = NAME.match(posixpath.basename(rel))
        if match and match[4].lower() != str(obj.get("backupId")).lower():
            raise Problem("Metadata kimliği dosyayla eşleşmiyor.")
        return obj, hashlib.sha256(raw).hexdigest()
    except (ValueError, TypeError, AttributeError, RecursionError) as exc:
        raise Problem("Metadata okunamadı.") from exc


def scan(config=None):
    items = []
    config = config or info()
    storage = config.get("id", "legacy")
    with connection(config) as (root, remote):
        files = dict(walk(root, remote))
        for rel, attrs in files.items():
            if rel.endswith(".metadata") and rel[:-9] in files:
                continue
            name = posixpath.basename(rel)
            match = NAME.match(name)
            label = match[1] if match else name.split("_backup_")[0]
            item = dict(file=rel, label=label, size=attrs.st_size, modified=attrs.st_mtime,
                        id=hashlib.sha256((storage+"\0"+rel).encode()).hexdigest(), encrypted=False,
                        storage=storage, mode=config["mode"],
                        paired=rel + ".metadata" in files, backup_id=None, reason="", stamp=None)
            items.append(item)
            try:
                if name.endswith(".metadata"):
                    raise Problem("Yedek dosyası bulunamadı.")
                if match:
                    try:
                        item["stamp"] = datetime.strptime(match[2]+match[3], "%Y%m%d%H%M%S").isoformat()
                    except ValueError:
                        pass
                _, item["signature"] = checked(root, remote, rel)
                with opened(root, remote, rel) as data:
                    prefix = data.read(8)
                item["encrypted"] = prefix == MAGIC
                meta = {}
                if item["paired"]:
                    meta, item["digest"] = metadata(root, remote, rel)
                    item["backup_id"] = meta.get("backupId")
                age = time.time() - max(attrs.st_mtime, files.get(rel+".metadata", attrs).st_mtime)
                if age < int(os.getenv("FILE_STABLE_SECONDS", "60")):
                    raise Problem("Yazılıyor olabilir. Bir sonraki taramayı bekleyin.")
                if item["encrypted"]:
                    if str(meta.get("encryption")).lower() != "encrypted":
                        raise Problem("Şifreli yedeğin .metadata dosyası eksik veya uyumsuz.")
                    if not os.getenv("DATABASUS_KEY_FILE"):
                        raise Problem("İçeriği açmak için DATABASUS_KEY_FILE tanımlanmalı.")
                elif not prefix.startswith(b"PGDMP") or str(meta.get("encryption")).lower() == "encrypted":
                    raise Problem("Biçim desteklenmiyor veya metadata uyumsuz.")
            except Problem as exc:
                item["reason"] = str(exc)
            except OSError:
                item["reason"] = "Dosya okunamadı."
    return sorted(items, key=lambda item: item["modified"], reverse=True)


def decrypt(stream, out, meta, master):
    try:
        if not master or str(meta["encryption"]).lower() != "encrypted":
            raise ValueError
        salt = base64.b64decode(meta["encryptionSalt"], validate=True)
        iv = base64.b64decode(meta["encryptionIV"], validate=True)
        UUID(meta["backupId"])
        header = stream.read(64)
        if len(iv) != 12 or not salt or len(header) != 64 or not header.startswith(MAGIC):
            raise ValueError
        secret = hashlib.pbkdf2_hmac("sha256", master + meta["backupId"].encode(), salt, 100000, 32)
        cipher = AESGCM(secret)
        counter = 0
        while length := stream.read(4):
            size, = struct.unpack(">I", length)
            if not 16 < size <= 1024*1024 + 16:
                raise ValueError
            data = stream.read(size)
            if len(data) != size:
                raise ValueError
            out.write(cipher.decrypt(iv[:4] + struct.pack(">Q", counter), data, None))
            counter += 1
        if not counter:
            raise ValueError
    except (InvalidTag, ValueError, TypeError, AttributeError, KeyError, struct.error) as exc:
        raise Problem("Şifre çözülemedi. Anahtarı, metadata eşleşmesini ve dosya bütünlüğünü kontrol edin.") from exc


@contextmanager
def archive(item, work, snapshot=False, config=None):
    if item["reason"]:
        raise Problem(item["reason"])
    rel = item["file"]
    dest = work / "selected.dump"
    with connection(config) as (root, remote):
        def verify():
            path, sig = checked(root, remote, rel)
            if sig != item["signature"]:
                raise Problem("Dosya değişti. Yeniden tarayın.")
            meta = {}
            if item["paired"]:
                meta, digest = metadata(root, remote, rel)
                if digest != item["digest"]:
                    raise Problem("Metadata değişti. Yeniden tarayın.")
            return path, meta
        path, meta = verify()
        if not remote and not item["encrypted"] and not snapshot:
            yield path
            verify()
            return
        if shutil.disk_usage(work).free < item["size"] + 64 * 1024**2:
            raise Problem("Çalışma dizininde yeterli boş alan yok.")
        with opened(root, remote, rel) as src, dest.open("xb") as target:
            if remote:
                src.prefetch(item["size"], max_concurrent_requests=32)
            if item["encrypted"]:
                decrypt(src, target, meta, Path(os.environ["DATABASUS_KEY_FILE"]).read_bytes().strip())
            else:
                shutil.copyfileobj(src, target, 1024*1024)
            if src.tell() != item["size"]:
                raise Problem("Kaynak dosya eksik okundu.")
        verify()
    with dest.open("rb") as test:
        if test.read(5) != b"PGDMP":
            raise Problem("Açılan dosya bir PostgreSQL CUSTOM arşivi değil.")
    yield dest
