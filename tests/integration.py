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
        db.execute("CREATE SCHEMA simple")
        db.execute("CREATE TABLE simple.metrics(id integer)")
    pg.run("pg_dump", ["-Fc", "--compress=zstd:5", "-f", dump], source)
    cat = pg.inspect(dump)
    s = next(s for s in cat["schemas"] if s["name"] == "sample")
    t = next(t for t in s["tables"] if t["name"] == "road")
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
    try:
        pg.apply(plan, work, elevated_target)
    except Problem as exc:
        assert "onay" in str(exc)
    else:
        raise AssertionError("Missing superuser consent")
    pg.apply(plan, work, elevated_target, confirm_superuser=True)
    try:
        pg.apply(plan, work, elevated_target, confirm_superuser=True)
    except Problem as exc:
        assert "zaten var" in str(exc)
    else:
        raise AssertionError("Superuser collision accepted")
    params["table"] = "changed_role"
    plan = pg.prepare(dump, cat, params, work, admin, target)
    with pg.connect(pg.profile(elevated_target)) as db:
        db.execute("ALTER ROLE pilot SUPERUSER")
        try:
            pg.apply(plan, work, target, confirm_superuser=True)
        except Problem as exc:
            assert "yetkisi değişti" in str(exc)
        else:
            raise AssertionError("Privilege change accepted")
        finally:
            db.execute("ALTER ROLE pilot NOSUPERUSER")
        assert db.execute("SELECT to_regclass('old.changed_role')").fetchone()[0] is None
    print("PASS: privileged restore, explicit consent, collision and role change guards")
