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
from . import dependencies

SAFE = re.compile(r"[^\W\d][\w$]*\Z", re.UNICODE)
OPTIONS = ["--no-owner", "--no-privileges", "--no-tablespaces"]
LINE = re.compile(r"^(\d+); \d+ \d+ (.+)$")


class ForeignKeyViolation(Problem):
    """Sanitized psql error for a rolled-back transaction."""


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
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE if tool == "psql" else subprocess.DEVNULL,
                                timeout=3600)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Problem(f"{tool} başlatılamadı veya zaman aşımına uğradı.") from exc
    if result.returncode:
        if tool == "psql" and result.returncode == 3 and re.search(rb"ERROR:\s+23503\b", result.stderr):
            raise ForeignKeyViolation("Yabancı anahtar doğrulanamadı. Hedefteki ilişkili kayıtları kontrol edin. "
                                      "Aktarım geri alındı.")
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
    external = dependencies.external_keys(graph, deps)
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
    entries = [dict(id=ident, name=s, external_foreign_keys=len(external[s]), tables=[
        dict(id=tid, name=t, data_id=data.get((s, t)), links=links.get((s, t)))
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
        if exists and not table and conn.execute(
                "SELECT 1 FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname=%s AND c.relkind IN ('r','p','v','m','S','f')", (schema,)).fetchone():
            raise Problem("Hedef şemada tablo veya ilişki zaten var. Yeni bir şema adı seçin.")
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


def table_definition(entries, deps, schema, table, standalone):
    """Keep archive order. Follow ownership edges, never all reverse dependencies."""
    ident = table["id"]
    name = identifier(table["name"])
    if not entries.get(ident, "").startswith(f"TABLE {schema} {name} "):
        raise Problem("Tablo tanımı katalogla eşleşmiyor.")
    selected = {ident}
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
    return selected, omitted


def definitions(path, work, schema, table, standalone, omit_external):
    """Follow function edges from every selected definition, including indexes and defaults."""
    entries, deps = toc_graph(run("pg_restore", ["--list", "--verbose", path]))
    external = {}
    if table:
        if omit_external:
            raise Problem("Dış ilişki seçeneği yalnızca tüm şema için geçerlidir.")
        selected, omitted = table_definition(entries, deps, schema, table, standalone)
    else:
        if standalone:
            raise Problem("Bağımsız kopya yalnızca tek tablo için kullanılabilir.")
        scoped, _ = toc_graph(run("pg_restore", ["--list", "--schema", schema, path]))
        selected, omitted = set(scoped), None
        external = dependencies.external_keys(entries, deps)[schema]
        if not external.keys() <= selected:
            raise Problem("Yabancı anahtar listesi şema seçimiyle eşleşmiyor.")
        selected.difference_update(external)
        selected.difference_update({k for k in selected if entries[k].startswith("COMMENT ") and deps[k] & external.keys()})
        if omit_external:
            omitted = dict(foreign_keys=len(external), triggers=0)
            external = {}
    pending = list(selected)
    while pending:
        key = pending.pop()
        for dep in deps[key] - selected:
            if entries.get(dep, "").startswith("FUNCTION "):
                selected.add(dep)
                pending.append(dep)
    functions = [entries[k] for k in selected if entries[k].startswith("FUNCTION ")]
    namespaces = {identifier(f.split()[1]) for f in functions}
    manifest = work / "definition.list"
    manifest.write_text("".join(f"{k};\n" for k in entries if k in selected), encoding="ascii")
    return manifest, omitted, namespaces, len(functions), external


def routines(conn, namespaces, renamed=()):
    """Return only non-extension routines and validate the executable scope."""
    rows = conn.execute("""
        SELECT n.nspname, p.proname, pg_catalog.oidvectortypes(p.proargtypes),
               l.lanname, p.prosecdef, p.prokind, p.prosrc, p.proconfig, p.oid
        FROM pg_catalog.pg_proc p
        JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
        JOIN pg_catalog.pg_language l ON l.oid=p.prolang
        WHERE n.nspname=ANY(%s) AND NOT EXISTS (
            SELECT 1 FROM pg_catalog.pg_depend e WHERE e.classid='pg_catalog.pg_proc'::regclass
            AND e.objid=p.oid AND e.deptype='e')
        ORDER BY 1,2,3
    """, (sorted(namespaces),)).fetchall()
    result = []
    for ns, name, args, language, definer, kind, body, settings, oid in rows:
        if definer or kind != "f" or language not in ("sql", "plpgsql"):
            raise Problem("Yalnızca SQL ve PL/pgSQL fonksiyonları desteklenir. SECURITY DEFINER aktarılamaz.")
        for old in renamed:
            if (re.search(r'(?<![\w$])"?' + re.escape(old) + r'"?\s*\.', body, re.I)
                    or any(v.startswith("search_path=") and old.lower() in v.lower() for v in settings or [])):
                raise Problem("Fonksiyon eski şema adına başvuruyor. Kaynak şema adını koruyun.")
        result.append((ns, identifier(name), args, oid))
    return result


def move_functions(conn, functions, src, dst):
    for ns, name, _, oid in functions:
        if ns != src:
            continue
        types = conn.execute("""
            SELECT n.nspname, t.typname FROM pg_catalog.pg_proc p
            CROSS JOIN LATERAL unnest(p.proargtypes) WITH ORDINALITY a(type_id, pos)
            JOIN pg_catalog.pg_type t ON t.oid=a.type_id
            JOIN pg_catalog.pg_namespace n ON n.oid=t.typnamespace
            WHERE p.oid=%s ORDER BY a.pos
        """, (oid,)).fetchall()
        conn.execute(sql.SQL("ALTER FUNCTION {}({}) SET SCHEMA {}").format(
            sql.Identifier(src, name), sql.SQL(", ").join(sql.Identifier(*row) for row in types),
            sql.Identifier(dst)))


def function_targets(source, db, functions, dst, existing):
    present = {dst} if existing else set()
    extra = {ns for ns, _, _, _ in functions} - {dst}
    if not extra and not existing:
        return present, set(), [(ns, name, []) for ns, name in sorted({f[:2] for f in functions})]
    if not functions:
        return present, set(), []
    with target_connection(db) as conn:
        reused, guards = dependencies.compare_functions(source, conn, functions)
        for ns in sorted(extra):
            row = conn.execute("SELECT has_schema_privilege(oid,'CREATE') FROM pg_catalog.pg_namespace "
                               "WHERE nspname=%s", (ns,)).fetchone()
            if row:
                if not row[0] and any(f[0] == ns and f[3] not in reused for f in functions):
                    raise Problem("Bağımlı fonksiyonun şemasında oluşturma yetkisi yok.")
                present.add(ns)
            elif not conn.execute("SELECT has_database_privilege(current_database(),'CREATE')").fetchone()[0]:
                raise Problem("Bağımlı fonksiyon için şema oluşturma yetkisi yok.")
    return present, reused, guards


def package_scope(conn, work, tmp, package, dst, dest, functions, present, reused):
    # A table-only pg_dump would silently lose functions. This database contains
    # only the selected definitions. Exclude extension-owned relations explicitly.
    namespaces = {dst} | {ns for ns, _, _, _ in functions}
    if dest and not functions:
        scope = ["-t", sql.Identifier(dst, dest).as_string(conn)]
    else:
        scope = [arg for ns in sorted(namespaces) for arg in ("-n", sql.Identifier(ns).as_string(conn))]
        for ns, rel in conn.execute("""
            SELECT n.nspname, c.relname FROM pg_catalog.pg_class c
            JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
            JOIN pg_catalog.pg_depend d ON d.classid='pg_catalog.pg_class'::regclass AND d.objid=c.oid
            WHERE n.nspname=ANY(%s) AND d.deptype='e' AND c.relkind IN ('r','p','f','m','S')
        """, (sorted(namespaces),)):
            scope += ["--exclude-table", sql.Identifier(ns, rel).as_string(conn)]
    run("pg_dump", ["-Fc", *OPTIONS, *scope, "--file", package], tmp)
    toc = run("pg_restore", ["--list", "--verbose", package])
    entries, deps = toc_graph(toc)
    skip = dependencies.skip_reused(toc, entries, deps, reused)
    listing = work / "package.list"
    include = []
    for key, text in entries.items():
        if text.startswith("SCHEMA - ") and text.split()[2] in present:
            continue
        if text.startswith("COMMENT - SCHEMA ") and text.split()[3] in present:
            continue
        include.append(key)
    # Rehearsal needs the equivalent definitions in the empty database.
    listing.write_text("".join(f"{k};\n" for k in include), encoding="ascii")
    publish = work / "publish.list"
    publish.write_text("".join(f"{k};\n" for k in include if k not in skip), encoding="ascii")
    return ["--use-list", listing], ["--use-list", publish]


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
    definition, omitted, namespaces, expected_functions, external = definitions(
        path, work, src, table, params.get("standalone") is True, params.get("omit_external_keys") is True)
    parents = {(identifier(ns), identifier(rel)) for ns, rel in external.values()}
    if any(ns == dst for ns, _ in parents):
        raise Problem("Hedef şema, dış ilişkinin kaynak şemasıyla çakışıyor.")
    foreign_sql = []
    if src != dst and dst in namespaces:
        raise Problem("Hedef şema, bağımlı bir fonksiyonun şemasıyla çakışıyor.")
    schema_filter = ["--use-list", definition]
    ids = [t["data_id"] for t in selected]
    gis = "postgis" in cat["extensions"]
    if src in ("tiger", "tiger_data", "topology") or dst in ("tiger", "tiger_data", "topology"):
        raise Problem("Eklenti şemaları desteklenmiyor.")
    with stage(admin) as tmp:
        with connect(tmp) as c:
            if gis:
                c.execute("CREATE EXTENSION postgis")
            for ns in sorted(({src} | namespaces) - {"public"}):
                c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(ns)))
            run("pg_restore", [*args, *schema_filter, "--section=pre-data", path], tmp)
            functions = routines(c, namespaces | {src}, [src] if src != dst else [])
            if len(functions) != expected_functions:
                raise Problem("Fonksiyon tanımları seçimle eşleşmiyor.")
            bad = c.execute("""
                SELECT 1 FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
                WHERE n.nspname=%s AND (c.relispartition OR c.relkind IN ('p','m','f') OR c.relrowsecurity)
                """, (src,)).fetchone()
            if bad:
                raise Problem("Bölümlü tablo, yabancı tablo, RLS veya materyalize görünüm desteklenmiyor.")
            if external:
                # Resolve the foreign keys on empty tables, before loading any rows.
                # Actual row references are validated by PostgreSQL in the target transaction.
                with target_connection(target) as conn:
                    for ns, rel in sorted(parents):
                        dependencies.reference_stub(c, conn, ns, rel)
                keys = work / "foreign.list"
                keys.write_text("".join(f"{key};\n" for key in external), encoding="ascii")
                try:
                    run("pg_restore", [*args, "--use-list", keys, "--section=post-data", path], tmp)
                except Problem:
                    raise Problem("Dış yabancı anahtarlar hedefteki sütun ve anahtarlarla uyumlu değil.") from None
                foreign_sql = dependencies.collect_keys(c, src, dst, parents, len(external))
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
            if table:
                old = identifier(table["name"])
                if src != dst:
                    if dst != "public":
                        c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(dst)))
                    move_functions(c, functions, src, dst)
                    c.execute(sql.SQL("ALTER TABLE {} SET SCHEMA {}").format(sql.Identifier(src, old), sql.Identifier(dst)))
                if old != dest:
                    c.execute(sql.SQL("ALTER TABLE {} RENAME TO {}").format(sql.Identifier(dst, old), sql.Identifier(dest)))
            else:
                if src != dst:
                    c.execute(sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(sql.Identifier(src), sql.Identifier(dst)))
            names = [dest] if table else [t["name"] for t in selected]
            expected = counts(c, dst, names)
            function_schemas = (namespaces - {src}) | {dst}
            functions = routines(c, function_schemas)
            if len(functions) != expected_functions:
                raise Problem("Paketin fonksiyon kapsamı seçimle eşleşmiyor.")
            present, reused, guards = function_targets(c, target, functions, dst, existing)
            if existing and not table and not any(f[0] == dst and f[3] in reused for f in functions):
                raise Problem("Hedef şema zaten var. Yeni bir şema adı seçin.")
            package_filter, publish_filter = package_scope(c, work, tmp, package, dst, dest, functions, present, reused)
            signatures, shared = [], []
            for ns, name, types, oid in functions:
                (shared if oid in reused else signatures).append(f"{ns}.{name}({types})")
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
                for ns in sorted((present | ({dst} if table and not functions else set())) - {"public"}):
                    c.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(ns)))
                run("pg_restore", [*args, *package_filter, "--single-transaction", package], trial)
                verified = routines(c, function_schemas)
                if [r[:3] for r in verified] != [r[:3] for r in functions]:
                    raise Problem("Prova fonksiyonları paketle eşleşmiyor.")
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
    run("pg_restore", [*OPTIONS, *publish_filter, "--file", script, package])
    if foreign_sql:
        with script.open("a", encoding="utf8", newline="\n") as out:
            out.write("\nSET LOCAL search_path = pg_catalog;\n" + "\n".join(foreign_sql) + "\n")
    return dict(rows=expected, existing=existing, schema=dst, table=dest, omitted=omitted, functions=signatures,
                references=sorted(f"{ns}.{rel}" for ns, rel in parents),
                new_schemas=sorted(function_schemas - present),
                reused_functions=shared, function_guards=guards,
                superuser=superuser, user=target["user"],
                database=target["dbname"], host=target["host"], sha256=digest(script))


def apply(plan, work, target_dsn):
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
        dependencies.recheck_functions(c, plan["function_guards"])
        start = "SET LOCAL lock_timeout='10s'; SELECT pg_advisory_xact_lock(716248201);\n"
        # Recheck on the actual psql session, before the first DDL statement.
        start += sql.SQL("SELECT 1 / ((current_user = {} AND current_setting('is_superuser')::bool = {})::int);\n").format(
            sql.Literal(plan["user"]), sql.Literal(superuser)).as_string(c)
        start += dependencies.function_guards(c, plan["function_guards"])
        if table and not exists and not plan["function_guards"]:
            start += sql.SQL("CREATE SCHEMA {};\n").format(sql.Identifier(schema)).as_string(c)
        guards.write_text(start, encoding="utf8")
        verify.write_text("\n".join(sql.SQL("SELECT 1 / ((SELECT count(*) FROM {}) = {})::int;").format(
            sql.Identifier(schema, name), sql.Literal(count)).as_string(c) for name, count in plan["rows"].items()), encoding="utf8")
    try:
        run("psql", ["-X", "--single-transaction", "-v", "VERBOSITY=sqlstate", "-v", "ON_ERROR_STOP=1", "-f", guards,
                     "-f", script, "-f", verify], db)
    except ForeignKeyViolation:
        raise
    except Problem as exc:
        raise Problem("Hedef işlemi doğrulanamadı. Yeniden denemeden önce hedefi kontrol edin.") from exc
