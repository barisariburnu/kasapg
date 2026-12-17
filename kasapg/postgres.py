"""PostgreSQL 16 pilot. Only trusted dumps, disposable staging DBs and new target objects."""
import hashlib
import os
import re
import secrets
import subprocess
from contextlib import contextmanager

import psycopg
from pg_query import PgQueryError, deparse, parse, pg_query_pb2
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict

from .source import Problem

SAFE = re.compile(r"[^\W\d][\w$]*\Z", re.UNICODE)
OPTIONS = ["--no-owner", "--no-privileges", "--no-tablespaces"]
LINE = re.compile(r"^(\d+); \d+ \d+ (.+)$")


def run(tool, args, db=None):
    env = {k: v for k, v in os.environ.items() if k.upper() in
           {"PATH", "SYSTEMROOT", "TEMP", "TMP", "WINDIR", "HOME", "LANG", "LD_LIBRARY_PATH"}}
    env.update(LC_ALL="C", PGCLIENTENCODING="UTF8", PGCONNECT_TIMEOUT="10")
    if db:
        for field in ("host", "port", "user", "password", "sslmode", "sslrootcert", "sslcert", "sslkey"):
            if field in db:
                env["PG" + field.upper()] = db[field]
        args = ["--no-password", "--dbname", db["dbname"], *args]
    try:
        result = subprocess.run([tool, *args], env=env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Problem(f"{tool} başlatılamadı veya zaman aşımına uğradı.") from exc
    if result.returncode:
        if tool == "pg_restore":
            if "--data-only" in args:
                raise Problem("Tablo verisi yüklenemedi. Yedeği ve sütun tiplerini kontrol edin.")
            raise Problem("Yedek kataloğu veya tablo tanımları okunamadı.")
        raise Problem(f"{tool} başarısız. Sürümü, yetkileri ve nesne bağımlılıklarını kontrol edin.")
    return result.stdout.decode("utf-8", "replace")


def inspect(path):
    toc = run("pg_restore", ["--list", path])
    if not re.search(r"^;\s+Format: CUSTOM\s*$", toc, re.M):
        raise Problem("Yalnızca PostgreSQL CUSTOM arşivleri destekleniyor.")
    fields = dict(re.findall(r"^; +([^:\n]+): (.*)$", toc, re.M))
    schemas, tables, data, extensions = {}, {}, {}, []
    unsupported = []
    seen = set()
    for line in toc.splitlines():
        match = LINE.match(line)
        if not match:
            continue
        key, text = match.groups()
        if key in seen:
            raise Problem("Yinelenen katalog kimliği.")
        seen.add(key)
        parts = text.split()
        if text.startswith("SCHEMA - "):
            if len(parts) == 4:
                schemas[parts[2]] = key
            else:
                unsupported.append(key)
        elif text.startswith("EXTENSION - "):
            extensions.append(parts[2])
        elif text.startswith(("TABLE ", "FOREIGN TABLE ")):
            isdata = text.startswith("TABLE DATA ")
            if len(parts) != 4 + isdata or text.startswith(("TABLE ATTACH ", "FOREIGN TABLE ")):
                unsupported.append(key)
                continue
            pair = tuple(parts[1+isdata:3+isdata])
            group = data if isdata else tables
            if pair in group:
                raise Problem("Tablo kimliği belirsiz.")
            group[pair] = key
            schemas.setdefault(pair[0], "schema-" + pair[0])
    entries = [dict(id=ident, name=s, tables=[
        dict(id=tid, name=t, data_id=data.get((s, t)))
        for (ns, t), tid in tables.items() if ns == s]) for s, ident in sorted(schemas.items())]
    return dict(database=fields.get("dbname"), version=fields.get("Dumped from database version"),
                dump_version=fields.get("Dumped by pg_dump version"), compression=fields.get("Compression"),
                created=fields.get("Archive created at"), extensions=extensions, schemas=entries,
                count=len(tables), data_count=len(data), unmatched=len(data.keys()-tables.keys()),
                ambiguous=len(unsupported), fingerprint=hashlib.sha256(toc.encode()).hexdigest())


def identifier(value):
    if not SAFE.fullmatch(value) or len(value.encode()) > 63 or value.lower().startswith("pg_") or value.lower() == "information_schema":
        raise Problem("Ad bir harf veya alt çizgiyle başlamalı, boşluk içermemeli ve 63 baytı aşmamalı.")
    return value


def profile(dsn):
    db = conninfo_to_dict(dsn)
    allowed = {"host", "port", "user", "password", "dbname", "sslmode", "sslrootcert", "sslcert", "sslkey"}
    if db.keys() - allowed or not all(db.get(k) for k in ("host", "user", "dbname")):
        raise Problem("Bağlantı profili eksik veya desteklenmeyen ayarlar içeriyor.")
    identifier(db["dbname"])
    return db


def connect(db):
    return psycopg.connect(**db, connect_timeout=10, autocommit=True)


def target_connection(db):
    """Expose only known categories. libpq errors may include host and login details."""
    try:
        return connect(db)
    except psycopg.Error as exc:
        text = str(exc).lower()
        code = exc.sqlstate
        if "pg_hba.conf" in text:
            reason = "Sunucunun pg_hba.conf kuralları bu istemciye, kullanıcıya veya TLS seçimine izin vermiyor."
        elif code == "28P01" or "password authentication failed" in text or "no password supplied" in text:
            reason = "Kullanıcı adı veya parola doğrulanamadı."
        elif code == "3D000" or ("database " in text and "does not exist" in text):
            reason = "Veritabanı bulunamadı. Hedef veritabanı adını kontrol edin."
        elif code == "42501" or "permission denied for database" in text:
            reason = "Bu kullanıcıya hedef veritabanında CONNECT yetkisi gerekiyor."
        elif code == "28000" or "is not permitted to log in" in text:
            reason = "Rolün oturum açma yetkisini ve sunucunun kimlik doğrulama kurallarını kontrol edin."
        elif "does not support ssl" in text:
            reason = "Sunucu TLS desteklemiyor. Sunucuda TLS etkinleştirin."
        elif "certificate" in text or "sslrootcert" in text:
            reason = "TLS sertifikası doğrulanamadı. Sunucu adını, geçerlilik süresini ve CA dosyasını kontrol edin."
        elif "ssl error" in text or "tls handshake" in text:
            reason = "TLS bağlantısı kurulamadı. Sunucunun TLS ayarlarını kontrol edin."
        elif "timeout" in text or "timed out" in text:
            reason = "Hedefe bağlantı zaman aşımına uğradı."
        elif "connection refused" in text:
            reason = "Bağlantı reddedildi. PostgreSQL hizmetini ve portu kontrol edin."
        elif "translate host name" in text or "resolve host" in text:
            reason = "Sunucu adı çözümlenemedi. DNS ayarlarını kontrol edin."
        else:
            reason = "PostgreSQL bağlantısı kurulamadı. Hedef sunucunun günlüklerini kontrol edin."
        raise Problem(reason) from None


def target_role(conn):
    if conn.info.server_version // 10000 != 16:
        raise Problem("Hedef PostgreSQL 16 olmalı.")
    return conn.execute("SELECT rolsuper FROM pg_catalog.pg_roles WHERE rolname=current_user").fetchone()[0]


@contextmanager
def stage(admin):
    db = dict(admin, dbname="kasapg_" + secrets.token_hex(12))
    ident = sql.Identifier(db["dbname"])
    with connect(admin) as conn:
        conn.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(ident))
        try:
            yield db
        finally:
            conn.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(ident))


def precheck(db, schema, names):
    with target_connection(db) as conn:
        superuser = target_role(conn)
        exists = conn.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s", (schema,)).fetchone()
        conflict = exists and conn.execute(
                "SELECT c.relname FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=%s AND c.relname=ANY(%s) ORDER BY c.relname LIMIT 1", (schema, names)).fetchone()
        if conflict:
            raise Problem(f"Hedefte {schema}.{conflict[0]} zaten var. Seçimi veya hedefi değiştirin.")
        allowed = conn.execute("SELECT has_schema_privilege(%s,'CREATE')", (schema,)) if exists else \
            conn.execute("SELECT has_database_privilege(current_database(),'CREATE')")
        if not allowed.fetchone()[0]:
            raise Problem("Hedefte oluşturma yetkisi yok.")
        return superuser, bool(exists), [r[0] for r in conn.execute("SELECT extname FROM pg_extension")]


def counts(conn, schema, names):
    return {table: conn.execute(sql.SQL("SELECT count(*) FROM {}").format(
        sql.Identifier(schema, table))).fetchone()[0] for table in names}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def table_columns(path, work, schema, tables):
    """Build new CREATE TABLE statements from column names and types alone."""
    listing = work / "tables.list"
    listing.write_text("".join(f"{t['id']};\n" for t in tables), encoding="ascii")
    ddl = run("pg_restore", [*OPTIONS, "--schema-only", "--use-list", listing, "--file=-", path])
    # Recent clients wrap the SQL in psql-only \restrict lines.
    ddl = re.sub(r"^\\(?:un)?restrict [a-zA-Z0-9]+\s*$", "", ddl, flags=re.M)
    expected = {t["name"] for t in tables}
    result = {}
    try:
        for raw in parse(ddl).stmts:
            if not raw.stmt.HasField("create_stmt"):
                continue
            original = raw.stmt.create_stmt
            name = original.relation.relname
            if original.relation.schemaname != schema or name not in expected or name in result:
                raise Problem("Tablo tanımı katalogla eşleşmiyor.")
            if original.inh_relations or original.HasField("partspec") or original.HasField("of_typename"):
                raise Problem("Kalıtım, bölümleme veya özel satır tipi kullanan tablolar desteklenmiyor.")
            clean = parse("CREATE TABLE placeholder ()")
            dest = clean.stmts[0].stmt.create_stmt
            dest.relation.schemaname, dest.relation.relname = schema, name
            for item in original.table_elts:
                if item.HasField("constraint"):
                    continue
                if not item.HasField("column_def"):
                    raise Problem("Tablo sütunları doğrulanamadı.")
                col = item.column_def
                if any(c.constraint.contype == pg_query_pb2.CONSTR_GENERATED for c in col.constraints):
                    raise Problem(f"{name} tablosunda hesaplanan sütun var. PostgreSQL bu sütunun değerini "
                                  "yedek satırına yazmadığı için eksiksiz kopya oluşturulamıyor.")
                bare = dest.table_elts.add().column_def
                bare.colname = col.colname
                bare.type_name.CopyFrom(col.type_name)
            result[name] = deparse(clean)
    except PgQueryError:
        raise Problem("Tablo sütunları yedekten okunamadı.") from None
    if set(result) != expected:
        raise Problem("Seçilen tabloların tanımları eksik.")
    return result


def validate_table_names(ids, mapping, single_name):
    if single_name or not ids or set(mapping) != set(ids):
        raise Problem("Seçilen her tablo için bir hedef adı belirtin.")
    if len(set(mapping.values())) != len(mapping):
        raise Problem("Hedef tablo adları birbirinden farklı olmalı.")
    for name in mapping.values():
        identifier(name)


def prepare(path, cat, params, work, stage_dsn, target_dsn):
    schema = next((s for s in cat["schemas"] if s["id"] == params["schema_id"]), None)
    if not schema or not (cat["version"] or "").startswith("16."):
        raise Problem("Geçersiz seçim veya PostgreSQL 16 dışındaki kaynak.")
    src, dst = identifier(schema["name"]), identifier(params["schema"])
    # The original API used a single ID, or an empty string for the entire schema.
    # An explicit list must match exactly, even when only one ID is stale.
    if "table_ids" in params:
        ids = params["table_ids"]
        if not ids or "table_id" in params:
            raise Problem("Tablo seçimi boş veya belirsiz.")
    else:
        ids = [params["table_id"]] if params.get("table_id") else [t["id"] for t in schema["tables"]]
    requested = set(ids)
    selected = [t for t in schema["tables"] if t["id"] in requested]
    if len(selected) != len(ids) or len(requested) != len(ids):
        raise Problem("Tüm tablolar aynı şemada ve benzersiz olmalı. Seçimi yenileyin.")
    if not selected or cat["ambiguous"]:
        raise Problem("Tablo bulunamadı veya katalog belirsiz.")
    if any(not t["data_id"] for t in selected):
        raise Problem("Seçimde satır verisi arşivlenmemiş bir tablo var. Veri içeren bir yedek seçin.")
    if len(selected) > 1 and params.get("table"):
        raise Problem("Hedef tablo adı yalnızca tek tablo seçildiğinde belirtilebilir.")
    mapping = params.get("table_names", {})
    if "table_names" in params:
        validate_table_names(params.get("table_ids"), mapping, params.get("table"))
    names = {identifier(t["name"]): mapping.get(t["id"]) or identifier(params.get("table") or t["name"])
             for t in selected}
    dest = next(iter(names.values())) if len(selected) == 1 else None
    target, admin = profile(target_dsn), profile(stage_dsn)
    if (admin["host"], admin.get("port", "5432")) == (target["host"], target.get("port", "5432")):
        raise Problem("Hazırlık ve hedef farklı PostgreSQL sunucularında olmalı.")
    superuser, existing, installed = precheck(target, dst, list(names.values()))
    definitions = table_columns(path, work, src, selected)
    data = work / "data.list"
    data.write_text("".join(f"{t['data_id']};\n" for t in selected), encoding="ascii")
    script = work / "restore.sql"
    with stage(admin) as tmp, connect(tmp) as c:
        if "postgis" in cat["extensions"]:
            c.execute("CREATE EXTENSION postgis")
        for ns in {src, dst} - {"public"}:
            c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(ns)))
        for name, statement in definitions.items():
            try:
                c.execute(statement)
            except psycopg.Error:
                raise Problem(f"{name} tablosunun sütun türleri hazırlık ortamında desteklenmiyor.") from None
        # Only TABLE DATA IDs are restored. No source DDL or sequence state is executed.
        run("pg_restore", [*OPTIONS, "--exit-on-error", "--data-only", "--use-list", data, path], tmp)
        # Free source names before assigning final names, including swaps and longer cycles.
        staged = {}
        for old, new in names.items():
            current = old
            if old != new:
                current = "kasapg_tmp_" + secrets.token_hex(16)
                c.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(
                    sql.Identifier(src, old), sql.Identifier(current)))
            staged[current] = new
        scope = []
        for old, new in staged.items():
            if src != dst:
                c.execute(sql.SQL("ALTER TABLE {} SET SCHEMA {}").format(sql.Identifier(src, old), sql.Identifier(dst)))
            if old != new:
                c.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(sql.Identifier(dst, old), sql.Identifier(new)))
            scope.extend(["-t", sql.Identifier(dst, new).as_string(c)])
        expected = counts(c, dst, names.values())
        run("pg_dump", [*OPTIONS, "--no-comments", "--no-security-labels", *scope, "--file", script], tmp)

    # Rehearse the exact plain-table package in an empty database before approval.
    def rehearse(gis):
        with stage(admin) as trial, connect(trial) as c:
            if gis:
                c.execute("CREATE EXTENSION postgis")
            if dst != "public":
                c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(dst)))
            run("psql", ["-X", "--single-transaction", "-v", "ON_ERROR_STOP=1", "-f", script], trial)
            if counts(c, dst, names.values()) != expected:
                raise Problem("Prova satır sayıları uyuşmuyor.")

    gis = "postgis" in cat["extensions"]
    try:
        rehearse(gis and "postgis" in installed)
    except Problem as original:
        if not gis or "postgis" in installed:
            raise
        try:
            rehearse(True)
        except Problem:
            raise original from None
        raise Problem("Bu tablonun sütun türleri için hedef veritabanında PostGIS gerekiyor.") from None
    return dict(rows=expected, names=names, existing=existing, schema=dst, table=dest, superuser=superuser,
                user=target["user"], database=target["dbname"], host=target["host"], sha256=digest(script))


def apply(plan, work, target_dsn):
    db = profile(target_dsn)
    schema = plan["schema"]
    script = work / "restore.sql"
    if digest(script) != plan["sha256"] or (db["dbname"], db["host"]) != (plan["database"], plan["host"]):
        raise Problem("Paket veya hedef değişti.")
    superuser, exists, _ = precheck(db, schema, list(plan["rows"]))
    if superuser != plan["superuser"] or db["user"] != plan["user"]:
        raise Problem("Hedef rolü veya yetkisi değişti. Yeniden prova yapın.")
    if exists != plan["existing"]:
        raise Problem("Hedef şema değişti.")
    guards = work / "before.sql"
    verify = work / "after.sql"
    with target_connection(db) as c:
        start = "SET LOCAL lock_timeout='10s'; SELECT pg_advisory_xact_lock(716248201);\n"
        # Recheck on the actual psql session, before the first DDL statement.
        start += sql.SQL("SELECT 1 / ((current_user = {} AND current_setting('is_superuser')::bool = {})::int);\n").format(
            sql.Literal(plan["user"]), sql.Literal(superuser)).as_string(c)
        if not exists:
            start += sql.SQL("CREATE SCHEMA {};\n").format(sql.Identifier(schema)).as_string(c)
        guards.write_text(start, encoding="utf8")
        verify.write_text("\n".join(sql.SQL("SELECT 1 / ((SELECT count(*) FROM {}) = {})::int;").format(
            sql.Identifier(schema, name), sql.Literal(count)).as_string(c) for name, count in plan["rows"].items()), encoding="utf8")
    try:
        run("psql", ["-X", "--single-transaction", "-v", "VERBOSITY=sqlstate", "-v", "ON_ERROR_STOP=1", "-f", guards,
                     "-f", script, "-f", verify], db)
    except Problem as exc:
        raise Problem("Hedef işlemi doğrulanamadı. Yeniden denemeden önce hedefi kontrol edin.") from exc
