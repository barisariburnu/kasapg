"""Run inside tests/compose.yaml only. No host DSNs or production backups."""
import tempfile
import os
import secrets
from psycopg import sql
from pathlib import Path

from kasapg import postgres as pg
from kasapg.profiles import Store, check_target, target_dsn
from kasapg.source import Problem

admin = "host=stage user=postgres dbname=postgres password=" + os.environ["TEST_PASSWORD"]
password = secrets.token_hex(32)
with pg.connect(pg.profile(admin.replace("host=stage", "host=target"))) as db:
    db.execute(sql.SQL("CREATE ROLE pilot LOGIN PASSWORD {}").format(sql.Literal(password)))
    db.execute("GRANT CREATE ON DATABASE postgres TO pilot")
    db.execute("CREATE SCHEMA old AUTHORIZATION pilot")
    db.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    db.execute("CREATE DATABASE without_gis TEMPLATE template0 OWNER pilot")

with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    settings = work / "db"
    settings.write_text(admin)
    vault = Store(work, dbfile=settings)
    key = vault.save(dict(kind="target", name="Test", host="target", port=5432, user="pilot",
                          database="postgres", password=password, sslmode="disable", schema="old"))
    saved = Store(work, dbfile=settings).data[key]
    verified = check_target(saved)
    assert "old" in verified["schemas"] and not verified["superuser"]
    elevated = dict(saved, user="postgres", password=os.environ["TEST_PASSWORD"])
    assert check_target(elevated)["superuser"]
    print("PASS: role detection for regular and superuser connections")
    target = target_dsn(saved)
    with pg.connect(pg.profile(admin)) as db:
        payload = db.execute("SELECT payload FROM kasapg_profiles WHERE id=1").fetchone()[0]
        assert password.encode() not in bytes(payload)
    print("PASS: encrypted PostgreSQL store, reload, connection and writable schema")
    dump = work / "source.dump"
    source = pg.profile(admin)
    with pg.connect(source) as db:
        db.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        db.execute("CREATE SCHEMA sample")
        db.execute("CREATE SCHEMA reference")
        db.execute("CREATE TABLE reference.parent(id int PRIMARY KEY)")
        db.execute("INSERT INTO reference.parent VALUES (1)")
        db.execute("CREATE FUNCTION sample.allowed(i int) RETURNS bool LANGUAGE sql IMMUTABLE RETURN i>0")
        db.execute("CREATE TABLE sample.road(id serial PRIMARY KEY, ref integer NOT NULL DEFAULT 1 "
                   "REFERENCES reference.parent, label varchar(40) UNIQUE, amount numeric(9,2) DEFAULT 2.50, "
                   "geom geometry(Point,4326), CHECK(sample.allowed(ref)), CHECK(amount>0))")
        db.execute("CREATE INDEX road_geom ON sample.road USING gist(geom)")
        db.execute("COMMENT ON TABLE sample.road IS 'not copied'")
        db.execute("COMMENT ON COLUMN sample.road.ref IS 'not copied'")
        db.execute("INSERT INTO sample.road(id,label,geom) VALUES (42,'text, (1)',ST_SetSRID(ST_Point(29,40),4326))")
        db.execute("CREATE TABLE sample.other(id int GENERATED ALWAYS AS IDENTITY (START 81), "
                   "\"Odd name\" text, flags int[], stamp timestamptz, raw bytea)")
        db.execute("INSERT INTO sample.other (\"Odd name\",flags,stamp,raw) VALUES "
                   "(%s,ARRAY[1,2],'2020-01-01 05:00+03',%s),(NULL,NULL,NULL,NULL)", ("x\t\\N\ny", b"\x00\xff"))
        db.execute("CREATE FUNCTION sample.reject() RETURNS trigger LANGUAGE plpgsql AS "
                   "$$ BEGIN RAISE EXCEPTION 'unexpected execution'; END $$")
        db.execute("CREATE TRIGGER reject BEFORE INSERT ON sample.other FOR EACH ROW EXECUTE FUNCTION sample.reject()")
        db.execute("CREATE VIEW sample.extra AS SELECT * FROM sample.other")
        db.execute("CREATE TABLE sample.empty(a int NOT NULL)")
        db.execute("CREATE SCHEMA generated")
        db.execute("CREATE TABLE generated.item(i int, computed int GENERATED ALWAYS AS (i+1) STORED)")
        db.execute("INSERT INTO generated.item(i) VALUES(2)")
    pg.run("pg_dump", ["-Fc", "--compress=zstd:5", "-f", dump], source)
    cat = pg.inspect(dump)
    sample = next(s for s in cat["schemas"] if s["name"] == "sample")
    tables = {t["name"]: t for t in sample["tables"]}

    def select(schema, table="", name=""):
        return dict(schema_id=sample["id"], table_id=tables[table]["id"] if table else "",
                    schema=schema, table=name)

    def check_plain(db, schema):
        assert db.execute("""
            SELECT relkind FROM pg_class c JOIN pg_namespace n ON c.relnamespace=n.oid
            WHERE n.nspname=%s AND (relkind<>'r' OR relhasindex OR relhastriggers OR relhasrules
                OR relrowsecurity OR obj_description(c.oid,'pg_class') IS NOT NULL)
        """, (schema,)).fetchall() == []
        assert not db.execute("SELECT 1 FROM pg_constraint k JOIN pg_namespace n ON n.oid=k.connamespace "
                              "WHERE n.nspname=%s", (schema,)).fetchone()
        assert not db.execute("SELECT 1 FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                              "WHERE n.nspname=%s", (schema,)).fetchone()
        assert not db.execute("""
            SELECT 1 FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
            JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname=%s AND a.attnum>0
            AND (attnotnull OR atthasdef OR attidentity<>'' OR attgenerated<>''
                 OR col_description(c.oid,a.attnum) IS NOT NULL)
        """, (schema,)).fetchone()

    with pg.connect(pg.profile(target)) as db:
        db.execute("CREATE SCHEMA recovered")
        db.execute("CREATE TABLE recovered.untouched(n int)")
        db.execute("INSERT INTO recovered.untouched VALUES(7)")
    ids = [tables[name]["id"] for name in ("other", "road")]
    subset = dict(schema_id=sample["id"], table_ids=ids, schema="subset")
    other_schema_id = next(s for s in cat["schemas"] if s["name"] == "reference")["tables"][0]["id"]
    for invalid in ([], [ids[0], ids[0]], [ids[0], other_schema_id], [ids[0], "99999999"]):
        try:
            pg.prepare(dump, cat, dict(subset, table_ids=invalid), work, admin, target)
        except Problem:
            pass
        else:
            raise AssertionError("Invalid or cross-schema table selection accepted")
    plan = pg.prepare(dump, cat, subset, work, admin, target)
    assert plan["rows"] == {"other": 2, "road": 1}
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT to_regnamespace('subset')").fetchone() == (None,)
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        check_plain(db, "subset")
        assert db.execute("SELECT to_regclass('subset.empty')").fetchone() == (None,)
        assert db.execute("SELECT id FROM subset.other ORDER BY id").fetchall() == [(81,), (82,)]
        assert db.execute("SELECT id FROM subset.road").fetchone() == (42,)
    # The ID mapping must survive a reversed request and even a cycle in the source schema.
    swapped = dict(subset, schema="sample", table_ids=ids[::-1], table_names={ids[0]: "road", ids[1]: "other"})
    plan = pg.prepare(dump, cat, swapped, work, admin, target)
    assert plan["names"] == {"other": "road", "road": "other"}
    assert plan["rows"] == {"road": 2, "other": 1}
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT id FROM sample.road ORDER BY id").fetchall() == [(81,), (82,)]
        assert db.execute("SELECT id FROM sample.other").fetchall() == [(42,)]
        check_plain(db, "sample")
    for invalid in ({ids[0]: "x"}, {ids[0]: "x", ids[1]: "x"}, {ids[0]: "bad name", ids[1]: "y"},
                    {ids[0]: "ç" * 32, ids[1]: "y"}, {ids[0]: "x", ids[1]: "pg_reserved"}):
        try:
            pg.prepare(dump, cat, dict(subset, table_names=invalid), work, admin, target)
        except Problem:
            pass
        else:
            raise AssertionError("Invalid destination names accepted")
    print("PASS: table-specific names, ID ordering, cyclic rename and invalid mappings")
    # A name conflict introduced after rehearsal must stop the whole batch.
    plan = pg.prepare(dump, cat, dict(subset, schema="old", table_names={ids[0]: "renamed", ids[1]: "road"}),
                      work, admin, target)
    with pg.connect(pg.profile(target)) as db:
        db.execute("CREATE TABLE old.renamed(n int)")
    try:
        pg.apply(plan, work, target)
    except Problem as exc:
        assert "old.renamed" in str(exc) and "zaten var" in str(exc)
    else:
        raise AssertionError("Batch collision accepted")
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT to_regclass('old.road')").fetchone() == (None,)
    print("PASS: exact multi-table subset, cross-schema rejection and all-or-nothing collision guard")
    cases = [select("old", "road", "copy_road"), select("recovered")]
    for params in cases:
        plan = pg.prepare(dump, cat, params, work, admin, target)
        assert plan["rows"] == ({"copy_road": 1} if params["table"] else {"road": 1, "other": 2, "empty": 0})
        pg.apply(plan, work, target)
        with pg.connect(pg.profile(target)) as db:
            check_plain(db, params["schema"])
            assert db.execute("SELECT n FROM recovered.untouched").fetchall() == [(7,)]
            assert not db.execute("SELECT 1 FROM pg_namespace WHERE nspname='reference'").fetchone()
            rel = sql.Identifier(params["schema"], params["table"] or "road")
            assert db.execute(sql.SQL("SELECT id,ref,label,amount::text,ST_AsEWKT(geom) FROM {}").format(
                rel)).fetchall() == [(42, 1, "text, (1)", "2.50", "SRID=4326;POINT(29 40)")]
            # Key duplicates, NULLs and formerly invalid values must be accepted.
            db.execute(sql.SQL("INSERT INTO {}(id,ref,amount) VALUES (42,NULL,-2)").format(rel))
            assert db.execute(sql.SQL("INSERT INTO {} DEFAULT VALUES RETURNING id,ref,amount").format(
                rel)).fetchone() == (None, None, None)
        try:
            pg.apply(plan, work, target)
        except Problem as exc:
            assert "zaten var" in str(exc)
        else:
            raise AssertionError("Collision accepted")
    print("PASS: only tables, types and values, no keys, defaults, sequences, views, functions or indexes")
    no_gis = target_dsn(dict(saved, database="without_gis"))
    params = select("plain", "other", "renamed")
    plan = pg.prepare(dump, cat, params, work, admin, no_gis)
    pg.apply(plan, work, no_gis)
    with pg.connect(pg.profile(no_gis)) as db:
        check_plain(db, "plain")
        assert db.execute("""SELECT id,"Odd name",flags,stamp AT TIME ZONE 'UTC' = '2020-01-01 02:00',raw
                             FROM plain.renamed ORDER BY id""").fetchall() == [
            (81, "x\t\\N\ny", [1,2], True, b"\x00\xff"), (82, None, None, None, None)]
        assert db.execute("INSERT INTO plain.renamed DEFAULT VALUES RETURNING id").fetchone() == (None,)
    print("PASS: identity values, nulls, quoted names, arrays, binary, time zones, no unrelated PostGIS")
    for params, db, expected in [
        (select("bad", "road", "copy"), no_gis, "PostGIS"),
        (dict(select("bad"), schema_id=next(s["id"] for s in cat["schemas"] if s["name"]=="generated")),
         target, "hesaplanan"),
    ]:
        try:
            pg.prepare(dump, cat, params, work, admin, db)
        except Problem as exc:
            assert expected in str(exc), str(exc)
        else:
            raise AssertionError("Unsupported copy silently accepted")
    print("PASS: missing required PostGIS and unrecorded generated values fail closed")
    missing = dict(sample, tables=[dict(tables["empty"], data_id=None)])
    try:
        pg.prepare(dump, dict(cat, schemas=[missing]), select("bad"), work, admin, target)
    except Problem as exc:
        assert "arşivlenmemiş" in str(exc)
    else:
        raise AssertionError("Structure-only data was treated as an empty table")

    elevated_target = target_dsn(elevated)
    params = select("old", "empty", "approved_copy")
    plan = pg.prepare(dump, cat, params, work, admin, elevated_target)
    assert plan["superuser"]
    pg.apply(plan, work, elevated_target)
    try:
        pg.apply(plan, work, elevated_target)
    except Problem as exc:
        assert "zaten var" in str(exc)
    else:
        raise AssertionError("Superuser collision accepted")
    params["table"] = "changed_role"
    plan = pg.prepare(dump, cat, params, work, admin, target)
    with pg.connect(pg.profile(elevated_target)) as db:
        db.execute("ALTER ROLE pilot SUPERUSER")
        try:
            pg.apply(plan, work, target)
        except Problem as exc:
            assert "yetkisi değişti" in str(exc)
        else:
            raise AssertionError("Privilege change accepted")
        finally:
            db.execute("ALTER ROLE pilot NOSUPERUSER")
        assert db.execute("SELECT to_regclass('old.changed_role')").fetchone()[0] is None
    print("PASS: privileged restore, single approval, collision and role change guards")
