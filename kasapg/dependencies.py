"""Target dependency checks. Only catalog metadata is read during planning."""
from collections import defaultdict
import re

from psycopg import sql

from .source import Problem


# Compare PostgreSQL's own reconstructed definitions in the same namespace
# context. No function bodies or connection-specific OIDs enter the plan.
FINGERPRINT = """
    CASE WHEN p.prokind='f' AND NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_depend e WHERE e.classid='pg_catalog.pg_proc'::regclass
        AND e.objid=p.oid AND e.deptype='e')
    THEN pg_catalog.encode(pg_catalog.sha256(pg_catalog.convert_to(
        pg_catalog.pg_get_functiondef(p.oid), 'UTF8')), 'hex') ELSE 'unsupported' END
"""
LOOKUP = """
    FROM pg_catalog.pg_proc p JOIN pg_catalog.pg_namespace n ON n.oid=p.pronamespace
    WHERE n.nspname={} AND p.proname={}
"""


def compare_functions(source, target, functions):
    """Match signatures including overloads, then compare the entire definition."""
    reused, guards = set(), []
    groups = defaultdict(list)
    for ns, name, args, oid in functions:
        groups[ns, name].append((args, oid))
    with source.transaction(), target.transaction():
        for conn in (source, target):
            conn.execute("SET LOCAL search_path = pg_catalog")
        for (ns, name), group in groups.items():
            query = sql.SQL("SELECT " + FINGERPRINT + """, pg_catalog.oidvectortypes(p.proargtypes),
                has_schema_privilege(n.oid,'USAGE') AND has_function_privilege(p.oid,'EXECUTE')
            """ + LOOKUP).format(sql.Placeholder(), sql.Placeholder())
            rows = target.execute(query, (ns, name)).fetchall()
            guards.append((ns, name, sorted(row[0] for row in rows)))
            if not rows:
                continue
            expected = {}
            for args, oid in group:
                definition, types = source.execute(
                    "SELECT " + FINGERPRINT + ", pg_catalog.oidvectortypes(p.proargtypes) "
                    "FROM pg_catalog.pg_proc p WHERE p.oid=%s", (oid,)).fetchone()
                expected[types] = (definition, oid, args)
            for actual, types, allowed in rows:
                if types not in expected:
                    raise Problem(f"{ns}.{name} için hedefte farklı bir imza var. Mevcut fonksiyon korunuyor.")
                wanted, oid, args = expected[types]
                if actual != wanted:
                    raise Problem(f"{ns}.{name}({args}) fonksiyonunun hedefteki tanımı yedekten farklı. "
                                  "Mevcut tanım korunuyor. Uyumlu bir hedef seçin.")
                if not allowed:
                    raise Problem(f"{ns}.{name} için şema kullanım veya fonksiyon çalıştırma yetkisi eksik.")
                reused.add(oid)
    return reused, guards


def recheck_functions(conn, guards):
    """Name stale dependencies without exposing either definition."""
    if not guards:
        return
    with conn.transaction():
        conn.execute("SET LOCAL search_path = pg_catalog")
        query = sql.SQL("SELECT " + FINGERPRINT + LOOKUP).format(sql.Placeholder(), sql.Placeholder())
        for ns, name, expected in guards:
            current = sorted(row[0] for row in conn.execute(query, (ns, name)))
            if current != expected:
                raise Problem(f"{ns}.{name} fonksiyonu provadan sonra değişti. Yeniden prova yapın.")


def function_guards(conn, guards):
    if not guards:
        return ""
    statements = ["SET LOCAL search_path = pg_catalog;\n"]
    for ns, name, hashes in guards:
        statement = sql.SQL("SELECT 1 / (ARRAY(SELECT " + FINGERPRINT + LOOKUP +
                            ' ORDER BY 1) = {}::text[])::int;\n')
        statements.append(statement.format(sql.Literal(ns), sql.Literal(name),
                                           sql.Literal(hashes)).as_string(conn))
    return "".join(statements)


def skip_reused(toc, entries, deps, reused):
    # Use the freshly generated package's catalog OIDs. Names cannot
    # disambiguate overloads and are never copied to a restore list.
    skip = {key for key, oid in re.findall(r"^(\d+); 1255 (\d+) FUNCTION ", toc, re.M)
            if int(oid) in reused}
    if len(skip) != len(reused):
        raise Problem("Yeniden kullanılacak fonksiyonlar paketle eşleşmedi.")
    for key, desc in entries.items():
        if desc.startswith(("COMMENT ", "ACL ", "SECURITY LABEL ")) and deps[key] & skip:
            skip.add(key)
    return skip


def external_keys(entries, deps):
    """Find archive FK edges whose parent is outside the child namespace."""
    result = defaultdict(dict)
    for key, desc in entries.items():
        if not desc.startswith("FK CONSTRAINT "):
            continue
        parts = desc.split()
        for dep in deps[key]:
            parent = entries.get(dep, "").split()
            if len(parent) == 4 and parent[0] == "TABLE" and parent[1] != parts[2]:
                if key in result[parts[2]]:
                    raise Problem("Şemalar arası yabancı anahtar belirsiz.")
                result[parts[2]][key] = (parent[1], parent[2])
    return result


def reference_stub(stage, target, ns, table):
    """Reproduce only the target's unique key types, never its data or code."""
    keys = target.execute("""
        SELECT i.indexrelid, a.attname, t.typname
        FROM pg_catalog.pg_class c JOIN pg_catalog.pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_catalog.pg_index i ON i.indrelid=c.oid
        JOIN LATERAL unnest(i.indkey) WITH ORDINALITY k(num,pos) ON k.pos<=i.indnkeyatts
        JOIN pg_catalog.pg_attribute a ON a.attrelid=c.oid AND a.attnum=k.num
        JOIN pg_catalog.pg_type t ON t.oid=a.atttypid
        WHERE n.nspname=%s AND c.relname=%s AND c.relkind IN ('r','p')
          AND i.indisunique AND i.indisvalid AND i.indimmediate
          AND i.indpred IS NULL AND i.indexprs IS NULL
          AND NOT EXISTS (SELECT 1 FROM pg_catalog.pg_attribute col
              WHERE col.attrelid=c.oid AND col.attnum=ANY(i.indkey)
              AND col.atttypid NOT IN (SELECT oid FROM pg_catalog.pg_type WHERE typnamespace='pg_catalog'::regnamespace))
          AND has_schema_privilege(n.oid,'USAGE') AND has_table_privilege(c.oid,'REFERENCES')
        ORDER BY i.indexrelid,k.pos
    """, (ns, table)).fetchall()
    if not keys:
        raise Problem(f"Yabancı anahtar için hedefte {ns}.{table} tablosu, uygun benzersiz anahtar "
                      "ve REFERENCES yetkisi gerekiyor. Önce ilgili tabloyu hazırlayın veya dış ilişkileri hariç tutun.")
    columns, unique = {}, defaultdict(list)
    for idx, col, typ in keys:
        columns[col] = sql.SQL("{} {}").format(sql.Identifier(col), sql.Identifier("pg_catalog", typ))
        unique[idx].append(sql.Identifier(col))
    fields = list(columns.values()) + [sql.SQL("UNIQUE ({})").format(sql.SQL(", ").join(cols))
                                       for cols in unique.values()]
    stage.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(ns)))
    stage.execute(sql.SQL("CREATE TABLE {} ({})").format(sql.Identifier(ns, table), sql.SQL(", ").join(fields)))


def collect_keys(stage, src, dst, parents, expected):
    """Take canonical DDL from the empty staging copy, then remove its stubs."""
    with stage.transaction():
        stage.execute("SET LOCAL search_path = pg_catalog")
        rows = stage.execute("""
            SELECT t.relname, k.conname, p.nspname, r.relname, pg_catalog.pg_get_constraintdef(k.oid)
            FROM pg_catalog.pg_constraint k
            JOIN pg_catalog.pg_class t ON t.oid=k.conrelid
            JOIN pg_catalog.pg_namespace n ON n.oid=t.relnamespace
            JOIN pg_catalog.pg_class r ON r.oid=k.confrelid
            JOIN pg_catalog.pg_namespace p ON p.oid=r.relnamespace
            WHERE k.contype='f' AND n.nspname=%s AND p.nspname<>n.nspname
            ORDER BY t.relname, k.conname
        """, (src,)).fetchall()
        if len(rows) != expected or {(ns, rel) for _, _, ns, rel, _ in rows} != parents:
            raise Problem("Şemalar arası yabancı anahtar kapsamı doğrulanamadı.")
        statements = []
        for child, key, _, _, definition in rows:
            statements.append(sql.SQL("ALTER TABLE {} ADD CONSTRAINT {} {};").format(
                sql.Identifier(dst, child), sql.Identifier(key), sql.SQL(definition)).as_string(stage))
            stage.execute(sql.SQL("ALTER TABLE {} DROP CONSTRAINT {} RESTRICT").format(
                sql.Identifier(src, child), sql.Identifier(key)))
        for ns, rel in parents:
            stage.execute(sql.SQL("DROP TABLE {} RESTRICT").format(sql.Identifier(ns, rel)))
        return statements
