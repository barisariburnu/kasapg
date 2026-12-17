"""PostgreSQL 16 pilot. Only trusted dumps, disposable staging DBs and new target objects."""
import hashlib
import os
import re
import secrets
import subprocess
from collections import defaultdict
from contextlib import contextmanager

import psycopg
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
            phase = ("Şema ve tablo tanımları" if "--section=pre-data" in args else
                     "İndeksler ve kısıtlar" if "--section=post-data" in args else
                     "Tablo verisi veya sayaçlar" if "--data-only" in args else
                     "Paket provası" if "--single-transaction" in args else "Arşiv okuma")
            raise Problem(f"{phase} aşamasında pg_restore başarısız. İlgili tipleri, şemaları ve bağımlılıkları kontrol edin.")
        raise Problem(f"{tool} başarısız. Sürümü, yetkileri ve nesne bağımlılıklarını kontrol edin.")
    return result.stdout.decode("utf-8", "replace")


def toc_graph(toc):
    entries, deps = {}, defaultdict(set)
    last = None
    for line in toc.splitlines():
        match = LINE.match(line)
        if match:
            last = match[1]
            if last in entries:
                raise Problem("Yinelenen katalog kimliği.")
            entries[last] = match[2]
        elif last and line.startswith(";") and "depends on:" in line:
            deps[last].update(line.split("depends on:", 1)[1].split())
    return entries, deps


def inspect(path):
    toc = run("pg_restore", ["--list", "--verbose", path])
    if not re.search(r"^;\s+Format: CUSTOM\s*$", toc, re.M):
        raise Problem("Yalnızca PostgreSQL CUSTOM arşivleri destekleniyor.")
    fields = dict(re.findall(r"^; +([^:\n]+): (.*)$", toc, re.M))
    schemas, tables, data, extensions = {}, {}, {}, []
    unsupported = []
    links = defaultdict(lambda: {"foreign_keys": 0, "triggers": 0})
    graph, deps = toc_graph(toc)
    functions = {key for key, text in graph.items() if text.startswith("FUNCTION ")}
    for key, text in graph.items():
        parts = text.split()
        if text.startswith("SCHEMA - "):
            if len(parts) == 4:
                schemas[parts[2]] = key
            else:
                unsupported.append(key)
        elif text.startswith(("TRIGGER ", "FK CONSTRAINT ")):
            offset = 1 if parts[0] == "TRIGGER" else 2
            if len(parts) < offset + 4:
                unsupported.append(key)
                continue
            links[tuple(parts[offset:offset+2])]["triggers" if offset == 1 else "foreign_keys"] += 1
        elif text.startswith("EXTENSION - "):
            extensions.append(parts[2])
        elif text.startswith(("BLOB ", "BLOBS ", "LARGE OBJECT ", "POLICY ", "ROW SECURITY ", "MATERIALIZED VIEW ")):
            unsupported.append(key)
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
        dict(id=tid, name=t, data_id=data.get((s, t)), links=links.get((s, t)),
             function_dependencies=len(deps[tid] & functions))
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


def precheck(db, schema, table):
    with target_connection(db) as conn:
        superuser = target_role(conn)
        exists = conn.execute("SELECT 1 FROM pg_namespace WHERE nspname=%s", (schema,)).fetchone()
        if exists and not table:
            raise Problem("Hedef şema zaten var. Yeni bir şema adı seçin.")
        if exists and conn.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                                   "WHERE n.nspname=%s AND c.relname=%s", (schema, table)).fetchone():
            raise Problem("Hedef tablo zaten var. Yeni bir ad seçin.")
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


def table_definition(path, work, schema, table, standalone, omit_function_checks):
    """Keep archive order. Follow ownership edges, never all reverse dependencies."""
    ident = table["id"]
    name = identifier(table["name"])
    entries, deps = toc_graph(run("pg_restore", ["--list", "--verbose", path]))
    if not entries.get(ident, "").startswith(f"TABLE {schema} {name} "):
        raise Problem("Tablo tanımı katalogla eşleşmiyor.")
    functions = {key for key in deps[ident] if entries.get(key, "").startswith("FUNCTION ")}
    if len(functions) != table["function_dependencies"]:
        raise Problem("Fonksiyon bağımlılıkları değişti. Kataloğu yeniden açın.")
    if functions and not omit_function_checks:
        raise Problem("Özel fonksiyonlara bağlı CHECK kısıtlarını dışlamak için açık onay gerekiyor.")
    if any(not entries[key].startswith(f"FUNCTION {schema} ") for key in functions):
        raise Problem("Başka şemadaki fonksiyona bağlı tablolar için bağımlılık incelemesi gerekiyor.")
    selected = {ident, *functions}
    sequences = set()
    omitted = {"foreign_keys": 0, "triggers": 0}
    for key, text in entries.items():
        direct = ident in deps[key]
        if text.startswith((f"TRIGGER {schema} {name} ", f"FK CONSTRAINT {schema} {name} ")):
            if not direct:
                raise Problem("Tablo bağımlılığı doğrulanamadı.")
            omitted["triggers" if text.startswith("TRIGGER ") else "foreign_keys"] += 1
        elif text.startswith(f"RULE {schema} {name} "):
            raise Problem("Yeniden yazma kuralı olan tablolar için bağımlılık incelemesi gerekiyor.")
        elif direct and text.startswith(f"SEQUENCE {schema} "):
            sequences.add(key)
        elif direct and text.startswith(("DEFAULT ", "CONSTRAINT ", "CHECK CONSTRAINT ", "INDEX ",
                                        "STATISTICS ", "COMMENT ", "TABLE AM ")):
            selected.add(key)
    if (table.get("links") or {"foreign_keys": 0, "triggers": 0}) != omitted:
        raise Problem("Tablo bağımlılıkları katalogla eşleşmiyor. Kataloğu yeniden açın.")
    if any(omitted.values()) and not standalone:
        raise Problem("Tabloda tetikleyici veya yabancı anahtar var. Bunları dışarıda bırakmak için "
                      "Bağımsız tablo kopyası seçeneğini onaylayın.")
    selected.update(sequences)
    for key, text in entries.items():
        if text.startswith(("SEQUENCE OWNED BY ", "COMMENT ")) and deps[key] & sequences:
            selected.add(key)
    # pg_restore accepts numeric dump IDs. Never copy object names into control files.
    manifest = work / "definition.list"
    manifest.write_text("".join(f"{key};\n" for key in entries if key in selected), encoding="ascii")
    return manifest, omitted


def detach_function_checks(conn, schema, table):
    """Only in a disposable, still empty staging DB. Never edit archived SQL."""
    # A function dependency might be a generated column or a default. Only
    # validated CHECK dependencies can be detached, before loading any rows.
    rows = conn.execute("""
        SELECT p.oid, p.proname, con.conname
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
        LEFT JOIN pg_catalog.pg_depend dep ON dep.refclassid='pg_proc'::regclass
            AND dep.refobjid=p.oid AND dep.classid='pg_constraint'::regclass
        LEFT JOIN pg_catalog.pg_constraint con ON con.oid=dep.objid AND con.contype='c'
            AND con.conrelid=(SELECT oid FROM pg_catalog.pg_class
                               WHERE relnamespace=n.oid AND relname=%s)
        WHERE n.nspname=%s AND NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_depend ext WHERE ext.classid='pg_proc'::regclass
            AND ext.objid=p.oid AND ext.deptype='e')
    """, (table["name"], schema)).fetchall()
    functions = {oid: name for oid, name, _ in rows}
    checks = {check for _, _, check in rows if check is not None}
    linked = {oid for oid, _, check in rows if check is not None}
    if (not checks or len(functions) != table["function_dependencies"]
            or linked != functions.keys() or len(set(functions.values())) != len(functions)):
        raise Problem("Özel fonksiyon bağımlılığı yalnızca CHECK kısıtlarıyla sınırlı değil. Aktarım durduruldu.")
    try:
        with conn.transaction():
            for name in sorted(checks):
                conn.execute(sql.SQL("ALTER TABLE {} DROP CONSTRAINT {} RESTRICT").format(
                    sql.Identifier(schema, table["name"]), sql.Identifier(name)))
            for name in functions.values():
                # RESTRICT also catches a routine shared by a CHECK and a default.
                conn.execute(sql.SQL("DROP FUNCTION {} RESTRICT").format(sql.Identifier(schema, name)))
    except psycopg.Error:
        raise Problem("CHECK dışında fonksiyon bağımlılığı veya belirsiz fonksiyon adı var. Aktarım durduruldu.") from None
    return len(checks)


def prepare(path, cat, params, work, stage_dsn, target_dsn):
    schema = next((s for s in cat["schemas"] if s["id"] == params["schema_id"]), None)
    if not schema or not (cat["version"] or "").startswith("16."):
        raise Problem("Geçersiz seçim veya PostgreSQL 16 dışındaki kaynak.")
    src, dst = identifier(schema["name"]), identifier(params["schema"])
    table = next((t for t in schema["tables"] if t["id"] == params["table_id"]), None)
    if params["table_id"] and not table:
        raise Problem("Seçilen tablo bulunamadı.")
    dest = identifier(params["table"]) if table else None
    selected = [table] if table else schema["tables"]
    if not selected or cat["ambiguous"]:
        raise Problem("Boş şema veya belirsiz katalog girdileri. Otomatik aktarım durduruldu.")
    if not params["structure"] and any(not t["data_id"] for t in selected):
        raise Problem("Seçimde veri girdisi olmayan tablo var. Yalnızca yapı seçeneğini kullanın.")
    target, admin = profile(target_dsn), profile(stage_dsn)
    if (admin["host"], admin.get("port", "5432")) == (target["host"], target.get("port", "5432")):
        raise Problem("Hazırlık ve hedef farklı PostgreSQL sunucularında olmalı.")
    superuser, existing, installed = precheck(target, dst, dest)
    args = ["--exit-on-error", *OPTIONS]
    package = work / "approved.dump"
    omitted = None
    if table:
        definition, omitted = table_definition(path, work, src, table, params.get("standalone") is True,
                                               params.get("omit_function_checks") is True)
        schema_filter = ["--use-list", definition]
    else:
        if params.get("standalone") or params.get("omit_function_checks"):
            raise Problem("Bağımsız kopya yalnızca tek tablo için kullanılabilir.")
        schema_filter = ["--schema", src]
    ids = [t["data_id"] for t in selected]
    gis = "postgis" in cat["extensions"]
    if src in ("tiger", "tiger_data", "topology") or dst in ("tiger", "tiger_data", "topology"):
        raise Problem("Eklenti şemaları desteklenmiyor.")
    with stage(admin) as tmp:
        with connect(tmp) as c:
            if gis:
                c.execute("CREATE EXTENSION postgis")
            if src != "public":
                c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(src)))
            run("pg_restore", [*args, *schema_filter, *([] if table else ["--strict-names"]), "--section=pre-data", path], tmp)
            if table and table["function_dependencies"]:
                omitted["function_checks"] = detach_function_checks(c, src, table)
            bad = c.execute("""
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
                WHERE n.nspname=%s AND (c.relispartition OR c.relkind IN ('p','m','f') OR c.relrowsecurity)
                """, (src,)).fetchone()
            if bad:
                raise Problem("Bölümlü tablo, yabancı tablo, RLS veya materyalize görünüm desteklenmiyor.")
            if not params["structure"]:
                listing = run("pg_restore", ["--list", path])
                lines = []
                owned = set(c.execute("""
                    SELECT n.nspname, seq.relname FROM pg_class seq
                    JOIN pg_namespace n ON n.oid=seq.relnamespace
                    JOIN pg_depend d ON d.objid=seq.oid AND d.classid='pg_class'::regclass
                    JOIN pg_class tab ON tab.oid=d.refobjid
                    JOIN pg_namespace ns ON ns.oid=tab.relnamespace
                    WHERE seq.relkind='S' AND ns.nspname=%s AND tab.relname=ANY(%s)
                    AND d.deptype IN ('a','i')
                    """, (src, [t["name"] for t in selected])).fetchall())
                matched = set()
                for line in listing.splitlines():
                    m = LINE.match(line)
                    if not m:
                        continue
                    if m[1] in ids:
                        lines.append(line)
                    elif m[2].startswith("SEQUENCE SET "):
                        pair = tuple(m[2].split()[2:4])
                        if pair in owned or (not table and pair[0] == src):
                            matched.add(pair)
                            lines.append(line)
                if owned - matched:
                    raise Problem("Sayaç değerleri eksik.")
                selection = work / "data.list"
                selection.write_text("\n".join(lines)+"\n", encoding="utf8")
                run("pg_restore", [*args, "--data-only", "--use-list", selection, path], tmp)
            # The pre-data pass already validated the schema. Tables may have no post-data.
            run("pg_restore", [*args, *schema_filter, "--section=post-data", path], tmp)
            if c.execute("SELECT 1 FROM pg_proc p JOIN pg_namespace n ON p.pronamespace=n.oid "
                         "WHERE n.nspname=%s AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE "
                         "d.classid='pg_proc'::regclass AND d.objid=p.oid AND d.deptype='e')", (src,)).fetchone():
                raise Problem("Şemadaki fonksiyonlar için bağımlılık incelemesi gerekiyor.")
            if table:
                old = identifier(table["name"])
                if src != dst:
                    if dst != "public":
                        c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(dst)))
                    c.execute(sql.SQL("ALTER TABLE {} SET SCHEMA {}").format(sql.Identifier(src, old), sql.Identifier(dst)))
                if old != dest:
                    c.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(sql.Identifier(dst, old), sql.Identifier(dest)))
                scope = ["-t", sql.Identifier(dst, dest).as_string(c)]
            else:
                if src != dst:
                    c.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(sql.Identifier(src), sql.Identifier(dst)))
                scope = ["-n", sql.Identifier(dst).as_string(c)]
            names = [dest] if table else [t["name"] for t in selected]
            expected = counts(c, dst, names)
            run("pg_dump", ["-Fc", *OPTIONS, *scope, "--file", package], tmp)
    manifest = inspect(package)
    actual = {(s["name"], t["name"]) for s in manifest["schemas"] for t in s["tables"]}
    if actual != {(dst, name) for name in names}:
        raise Problem("Paket kapsamı seçimle eşleşmiyor.")
    # Rehearse only the repackaged selection with the target's extension set.
    # An unrelated spatial table may exist even within the same source schema.
    def rehearse(with_postgis):
        with stage(admin) as trial:
            with connect(trial) as c:
                if with_postgis:
                    c.execute("CREATE EXTENSION postgis")
                if table and dst != "public":
                    c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(dst)))
                run("pg_restore", [*args, "--single-transaction", package], trial)
                if counts(c, dst, names) != expected:
                    raise Problem("Prova satır sayıları uyuşmuyor.")

    try:
        rehearse(gis and "postgis" in installed)
    except Problem as original:
        if not gis or "postgis" in installed:
            raise
        # Attribute a failed restore to PostGIS only if changing that one
        # prerequisite makes the same package succeed in a fresh staging DB.
        try:
            rehearse(True)
        except Problem:
            raise original from None
        raise Problem("Bu seçim PostGIS gerektiriyor. Hedef veritabanında PostGIS’i etkinleştirin "
                      "veya PostGIS etkin bir hedef seçip provayı tekrarlayın. Hedefe yazılmadı.") from None
    script = work / "restore.sql"
    run("pg_restore", [*OPTIONS, "--file", script, package])
    return dict(rows=expected, existing=existing, schema=dst, table=dest, omitted=omitted,
                superuser=superuser, user=target["user"],
                database=target["dbname"], host=target["host"], sha256=digest(script))


def apply(plan, work, target_dsn, *, confirm_superuser=False):
    if plan["superuser"] and confirm_superuser is not True:
        raise Problem("Süper kullanıcı ile aktarım için açık onay gerekiyor.")
    db = profile(target_dsn)
    schema, table = plan["schema"], plan["table"]
    script = work / "restore.sql"
    if digest(script) != plan["sha256"] or (db["dbname"], db["host"]) != (plan["database"], plan["host"]):
        raise Problem("Paket veya hedef değişti.")
    superuser, exists, _ = precheck(db, schema, table)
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
        if table and not exists:
            start += sql.SQL("CREATE SCHEMA {};\n").format(sql.Identifier(schema)).as_string(c)
        guards.write_text(start, encoding="utf8")
        verify.write_text("\n".join(sql.SQL("SELECT 1 / ((SELECT count(*) FROM {}) = {})::int;").format(
            sql.Identifier(schema, name), sql.Literal(count)).as_string(c) for name, count in plan["rows"].items()), encoding="utf8")
    try:
        run("psql", ["-X", "--single-transaction", "-v", "ON_ERROR_STOP=1", "-f", guards,
                     "-f", script, "-f", verify], db)
    except Problem as exc:
        raise Problem("Hedef işlemi doğrulanamadı. Yeniden denemeden önce hedefi kontrol edin.") from exc
