"""Run inside tests/compose.yaml only. No host DSNs or production backups."""
import tempfile
import os
import secrets
from psycopg import sql, errors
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
        db.execute("CREATE TABLE sample.road(id serial PRIMARY KEY, geom geometry(Point,4326))")
        db.execute("CREATE INDEX road_geom ON sample.road USING gist(geom)")
        db.execute("INSERT INTO sample.road(geom) VALUES (ST_SetSRID(ST_Point(29,40),4326))")
        db.execute("CREATE TABLE sample.other(id integer)")
        db.execute("INSERT INTO sample.other VALUES (4),(5)")
        db.execute("CREATE SCHEMA linked")
        db.execute("CREATE TABLE linked.parent(id integer PRIMARY KEY)")
        db.execute("CREATE TABLE linked.child(id serial PRIMARY KEY, parent_id integer REFERENCES linked.parent)")
        db.execute("CREATE INDEX child_parent ON linked.child (parent_id)")
        db.execute("CREATE FUNCTION linked.audit() RETURNS trigger LANGUAGE plpgsql AS "
                   "$$ BEGIN RETURN NEW; END $$")
        db.execute("CREATE TRIGGER audit BEFORE INSERT ON linked.child FOR EACH ROW EXECUTE FUNCTION linked.audit()")
        db.execute("INSERT INTO linked.parent VALUES (1)")
        db.execute("INSERT INTO linked.child(parent_id) VALUES (1)")
        db.execute("CREATE VIEW linked.unrelated AS SELECT * FROM sample.road")
        db.execute("CREATE SCHEMA spatial")
        db.execute("CREATE FUNCTION spatial.valid_point(g geometry) RETURNS boolean LANGUAGE plpgsql "
                   "IMMUTABLE SET search_path = public AS $$ BEGIN RETURN ST_IsValid(g) AND ST_X(g) > 0; END $$")
        db.execute("COMMENT ON FUNCTION spatial.valid_point(geometry) IS 'archive'")
        db.execute("CREATE TABLE spatial.site(id serial PRIMARY KEY, geom geometry(Point,4326), "
                   "CONSTRAINT positive CHECK (id>0), CONSTRAINT valid CHECK (spatial.valid_point(geom)))")
        db.execute("CREATE INDEX site_geom ON spatial.site USING gist(geom)")
        db.execute("INSERT INTO spatial.site(geom) VALUES (ST_SetSRID(ST_Point(1,2),4326))")
        db.execute("CREATE FUNCTION spatial.new_id() RETURNS integer LANGUAGE sql AS $$ SELECT 1 $$")
        db.execute("CREATE TABLE spatial.defaults(id int DEFAULT spatial.new_id())")
        db.execute("CREATE TABLE spatial.shared(id int DEFAULT spatial.new_id(), CHECK(id >= spatial.new_id()))")
        db.execute("CREATE SCHEMA helpers")
        db.execute("CREATE FUNCTION helpers.minimum() RETURNS integer LANGUAGE sql IMMUTABLE RETURN 0")
        db.execute("CREATE FUNCTION helpers.unused() RETURNS integer LANGUAGE sql IMMUTABLE RETURN 42")
        db.execute("CREATE SCHEMA records")
        db.execute("CREATE FUNCTION records.allowed(i int) RETURNS boolean LANGUAGE sql IMMUTABLE "
                   "RETURN i > helpers.minimum()")
        db.execute("CREATE TABLE records.entry(i int CHECK(records.allowed(i)))")
        db.execute("INSERT INTO records.entry VALUES (2)")
        db.execute("CREATE SCHEMA restricted")
        db.execute("CREATE FUNCTION restricted.admin() RETURNS int LANGUAGE sql SECURITY DEFINER RETURN 1")
        db.execute("CREATE TABLE restricted.item(i int DEFAULT restricted.admin())")
        db.execute("CREATE SCHEMA catalog")
        db.execute("CREATE TABLE catalog.kind(id integer PRIMARY KEY)")
        db.execute("INSERT INTO catalog.kind VALUES(1)")
        db.execute("CREATE SCHEMA orders")
        db.execute("CREATE TABLE orders.head(id integer PRIMARY KEY)")
        db.execute("CREATE TABLE orders.line(id int REFERENCES orders.head, kind int REFERENCES catalog.kind)")
        db.execute("INSERT INTO orders.head VALUES(1)")
        db.execute("INSERT INTO orders.line VALUES(1,1)")
        db.execute("CREATE SCHEMA simple")
        db.execute("CREATE TABLE simple.metrics(id integer)")
    pg.run("pg_dump", ["-Fc", "--compress=zstd:5", "-f", dump], source)
    cat = pg.inspect(dump)
    s = next(s for s in cat["schemas"] if s["name"] == "sample")
    t = next(t for t in s["tables"] if t["name"] == "road")
    spatial = next(ns for ns in cat["schemas"] if ns["name"] == "spatial")
    site = next(obj for obj in spatial["tables"] if obj["name"] == "site")
    params = dict(schema_id=spatial["id"], table_id=site["id"], schema="spatial_copy",
                  table="site_copy", structure=False)
    for structure in (False, True):
        copied = "site_empty" if structure else "site_copy"
        options = dict(params, table=copied, schema="spatial_empty" if structure else "spatial_copy",
                       structure=structure)
        plan = pg.prepare(dump, cat, options, work, admin, target)
        assert len(plan["functions"]) == 1 and "valid_point" in plan["functions"][0]
        assert plan["rows"] == {copied: 0 if structure else 1}
        pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT ST_AsEWKT(geom) FROM spatial_copy.site_copy").fetchone()[0] == "SRID=4326;POINT(1 2)"
        assert db.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='spatial_copy'").fetchone()[0] == 2
        assert db.execute("SELECT conname FROM pg_constraint WHERE conrelid='spatial_copy.site_copy'::regclass "
                          "AND contype='c' ORDER BY conname").fetchall() == [("positive",), ("valid",)]
        assert not db.execute("SELECT 1 FROM pg_proc WHERE proname='new_id'").fetchone()
        for ns, rel in [("spatial_copy", "site_copy"), ("spatial_empty", "site_empty")]:
            try:
                db.execute(sql.SQL("INSERT INTO {}(geom) VALUES (ST_SetSRID(ST_Point(-1,2),4326))").format(
                    sql.Identifier(ns, rel)))
            except errors.CheckViolation as exc:
                assert exc.diag.constraint_name == "valid"
            else:
                raise AssertionError("Lost CHECK validation")
    with pg.connect(pg.profile(target)) as db:
        db.execute("CREATE SCHEMA reuse")
        db.execute("CREATE FUNCTION reuse.valid_point(g geometry) RETURNS boolean LANGUAGE plpgsql "
                   "IMMUTABLE SET search_path = public AS $$ BEGIN RETURN ST_IsValid(g) AND ST_X(g) > 0; END $$")
        db.execute("COMMENT ON FUNCTION reuse.valid_point(geometry) IS 'keep'")
        oid = db.execute("SELECT 'reuse.valid_point(geometry)'::regprocedure::oid").fetchone()[0]
    reuse = dict(params, schema="reuse")
    plan = pg.prepare(dump, cat, reuse, work, admin, target)
    assert not plan["functions"] and len(plan["reused_functions"]) == 1
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT obj_description(%s,'pg_proc')", (oid,)).fetchone() == ("keep",)
        assert db.execute("SELECT count(*) FROM reuse.site_copy").fetchone() == (1,)
        db.execute("ALTER FUNCTION reuse.valid_point(geometry) STABLE")
    try:
        pg.prepare(dump, cat, dict(reuse, table="another"), work, admin, target)
    except Problem as exc:
        assert "valid_point" in str(exc) and "farklı" in str(exc) and "ST_IsValid" not in str(exc)
    else:
        raise AssertionError("Different function attributes accepted")
    with pg.connect(pg.profile(target)) as db:
        db.execute("ALTER FUNCTION reuse.valid_point(geometry) IMMUTABLE")
    plan = pg.prepare(dump, cat, dict(reuse, table="late_reuse"), work, admin, target)
    with pg.connect(pg.profile(target)) as db:
        db.execute("CREATE OR REPLACE FUNCTION reuse.valid_point(g geometry) RETURNS boolean LANGUAGE plpgsql "
                   "IMMUTABLE SET search_path = public AS $$ BEGIN RETURN true; END $$")
    try:
        pg.apply(plan, work, target)
    except Problem as exc:
        assert "valid_point" in str(exc) and "değişti" in str(exc)
    else:
        raise AssertionError("Function changed after rehearsal")
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT to_regclass('reuse.late_reuse')").fetchone() == (None,)
    print("PASS: reuse with original comments, definition mismatch and change after rehearsal")
    plan = pg.prepare(dump, cat, dict(params, table_id="", table="", schema="all_spatial"), work, admin, target)
    assert len(plan["functions"]) == 2
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("INSERT INTO all_spatial.shared DEFAULT VALUES RETURNING id").fetchone() == (1,)
        assert db.execute("SELECT count(*) FROM all_spatial.site").fetchone() == (1,)
    # A function can appear after rehearsal, even under a different overload.
    late = dict(params, schema="old", table="late")
    plan = pg.prepare(dump, cat, late, work, admin, target)
    with pg.connect(pg.profile(target)) as db:
        db.execute("CREATE FUNCTION old.valid_point(i integer) RETURNS boolean LANGUAGE sql RETURN false")
    try:
        pg.apply(plan, work, target)
    except Problem:
        pass
    else:
        raise AssertionError("Function name collision after rehearsal was ignored")
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT to_regclass('old.late'), old.valid_point(1)").fetchone() == (None, False)
    plan = pg.prepare(dump, cat, dict(params, schema="old", table="copied_defaults",
                      table_id=next(t["id"] for t in spatial["tables"] if t["name"] == "defaults")),
                      work, admin, target)
    assert plan["new_schemas"] == []
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("INSERT INTO old.copied_defaults DEFAULT VALUES RETURNING id").fetchone() == (1,)
    record = next(ns for ns in cat["schemas"] if ns["name"] == "records")
    for whole in (False, True):
        destination = target_dsn(dict(saved, database="without_gis")) if whole else target
        options = dict(schema_id=record["id"], table_id="" if whole else record["tables"][0]["id"],
                       schema="entries", table="" if whole else "entry", structure=False)
        plan = pg.prepare(dump, cat, options, work, admin, destination)
        assert len(plan["functions"]) == 2
        pg.apply(plan, work, destination)
        with pg.connect(pg.profile(destination)) as db:
            assert db.execute("SELECT entries.allowed(i) FROM entries.entry").fetchone() == (True,)
            assert db.execute("SELECT to_regprocedure('helpers.unused()')").fetchone() == (None,)
    restricted = next(ns for ns in cat["schemas"] if ns["name"] == "restricted")
    try:
        pg.prepare(dump, cat, dict(params, schema_id=restricted["id"], table_id="", schema="denied"),
                   work, admin, target)
    except Problem as exc:
        assert "SECURITY DEFINER" in str(exc)
    else:
        raise AssertionError("Privileged function accepted")
    print("PASS: table and schema functions, CHECK enforcement, default, transitive dependencies, consent and collisions")
    orders = next(ns for ns in cat["schemas"] if ns["name"] == "orders")
    spec = dict(schema_id=orders["id"], table_id="", schema="copied_orders", table="", structure=False)
    assert orders["external_foreign_keys"] == 1
    try:
        pg.prepare(dump, cat, spec, work, admin, target)
    except Problem as exc:
        assert "catalog.kind" in str(exc)
    else:
        raise AssertionError("Missing foreign table ignored")
    isolated = dict(spec, schema="isolated", omit_external_keys=True)
    plan = pg.prepare(dump, cat, isolated, work, admin, target)
    assert plan["omitted"]["foreign_keys"] == 1
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT count(*) FROM pg_constraint WHERE conrelid='isolated.line'::regclass "
                          "AND contype='f'").fetchone() == (1,)
        db.execute("CREATE SCHEMA catalog")
        db.execute("CREATE TABLE catalog.kind(id int PRIMARY KEY)")
    plan = pg.prepare(dump, cat, spec, work, admin, target)
    try:
        pg.apply(plan, work, target)
    except Problem as exc:
        assert "yabancı anahtar" in str(exc).lower()
    else:
        raise AssertionError("Unmatched foreign key rows committed")
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT to_regnamespace('copied_orders')").fetchone() == (None,)
        db.execute("INSERT INTO catalog.kind VALUES(1)")
    plan = pg.prepare(dump, cat, spec, work, admin, target)
    assert plan["references"] == ["catalog.kind"]
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT count(*) FROM pg_constraint WHERE conrelid='copied_orders.line'::regclass "
                          "AND contype='f' AND convalidated").fetchone() == (2,)
        assert db.execute("SELECT count(*) FROM catalog.kind").fetchone() == (1,)
    print("PASS: cross-schema foreign keys, explicit isolation, internal constraints retained")
    # The archive and even the selected schema contain geometry. Only the chosen
    # relation (including its defaults, indexes and constraints) should matter.
    no_gis = target_dsn(dict(saved, database="without_gis"))
    assert "postgis" in cat["extensions"]
    other = next(t for t in s["tables"] if t["name"] == "other")
    for structure in (False, True):
        name = "empty_copy" if structure else "data_copy"
        params = dict(schema_id=s["id"], table_id=other["id"], schema="recovered",
                      table=name, structure=structure)
        plan = pg.prepare(dump, cat, params, work, admin, no_gis)
        pg.apply(plan, work, no_gis)
        with pg.connect(pg.profile(no_gis)) as db:
            assert pg.counts(db, "recovered", [name]) == {name: 0 if structure else 2}
            assert not db.execute("SELECT 1 FROM pg_extension WHERE extname='postgis'").fetchone()
    plain_schema = next(ns for ns in cat["schemas"] if ns["name"] == "simple")
    params = dict(schema_id=plain_schema["id"], table_id="", schema="metrics_copy", table="", structure=False)
    plan = pg.prepare(dump, cat, params, work, admin, no_gis)
    pg.apply(plan, work, no_gis)
    for object_id in (t["id"], ""):
        params = dict(schema_id=s["id"], table_id=object_id, schema="spatial_copy",
                      table="road" if object_id else "", structure=False)
        try:
            pg.prepare(dump, cat, params, work, admin, no_gis)
        except Problem as exc:
            assert "PostGIS" in str(exc) and "seçim" in str(exc).lower(), str(exc)
        else:
            raise AssertionError("Spatial dependency ignored")
    with pg.connect(pg.profile(no_gis)) as db:
        assert not db.execute("SELECT 1 FROM pg_namespace WHERE nspname='spatial_copy'").fetchone()
        assert not db.execute("SELECT 1 FROM pg_extension WHERE extname='postgis'").fetchone()
    linked = next(ns for ns in cat["schemas"] if ns["name"] == "linked")
    child = next(obj for obj in linked["tables"] if obj["name"] == "child")
    assert child["links"] == {"triggers": 1, "foreign_keys": 1}
    try:
        pg.prepare(dump, cat, dict(schema_id=linked["id"], table_id=child["id"], schema="linked",
                   table="child", structure=True), work, admin, no_gis)
    except Problem as exc:
        assert "Bağımsız tablo" in str(exc) and "PostGIS" not in str(exc)
    else:
        raise AssertionError("Missing parent was ignored")
    copy_params = dict(schema_id=linked["id"], table_id=child["id"], schema="detached",
                       table="child_copy", structure=False, standalone=True)
    plan = pg.prepare(dump, cat, copy_params, work, admin, no_gis)
    assert plan["omitted"] == {"triggers": 1, "foreign_keys": 1}
    pg.apply(plan, work, no_gis)
    with pg.connect(pg.profile(no_gis)) as db:
        assert db.execute("SELECT * FROM detached.child_copy").fetchall() == [(1, 1)]
        assert db.execute("SELECT to_regclass('detached.parent')").fetchone()[0] is None
        assert db.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='detached'").fetchone()[0] == 2
        assert db.execute("INSERT INTO detached.child_copy DEFAULT VALUES RETURNING id").fetchone()[0] == 2
    print("PASS: standalone table, explicit omissions, unrelated views, indexes, owned sequence")
    print("PASS: mixed archive, ordinary table and schema, real PostGIS dependencies, unchanged target")
    for schema, table, structure in [("old", "copy_road", False), ("other", "new_road", True), ("recovered", "", False)]:
        params = dict(schema_id=s["id"], table_id=t["id"] if table else "", schema=schema,
                      table=table, structure=structure)
        print("prepare", schema, table, flush=True)
        plan = pg.prepare(dump, cat, params, work, admin, target)
        assert plan["rows"] == ({table: int(not structure)} if table else {"road": 1, "other": 2})
        pg.apply(plan, work, target)
        try:
            pg.apply(plan, work, target)
        except Problem as exc:
            assert "zaten var" in str(exc)
        else:
            raise AssertionError("Collision accepted")
    plain = next(s for s in cat["schemas"] if s["name"] == "simple")
    plan = pg.prepare(dump, cat, dict(schema_id=plain["id"], table_id=plain["tables"][0]["id"],
                      schema="old", table="plain_copy", structure=False), work, admin, target)
    pg.apply(plan, work, target)
    with pg.connect(pg.profile(target)) as db:
        assert db.execute("SELECT count(*) FROM old.plain_copy").fetchone()[0] == 0
        assert db.execute("SELECT ST_AsEWKT(geom) FROM old.copy_road").fetchone()[0] == "SRID=4326;POINT(29 40)"
        assert db.execute("SELECT count(*) FROM pg_indexes WHERE schemaname='old' AND tablename='copy_road'").fetchone()[0] == 2
        assert db.execute("INSERT INTO old.copy_road DEFAULT VALUES RETURNING id").fetchone()[0] == 2
        assert db.execute("SELECT to_regclass('old.other')").fetchone()[0] is None
    print("PASS: selected table, schema, structure only, PostGIS, sequence, indexes and collisions")

    elevated_target = target_dsn(elevated)
    params = dict(schema_id=plain["id"], table_id=plain["tables"][0]["id"],
                  schema="old", table="approved_copy", structure=False)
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
