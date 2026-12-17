"""Read-only installation checks for the running web container."""
import json
from urllib.error import HTTPError
from urllib.request import ProxyHandler, build_opener

import psycopg

from . import postgres


def verify():
    opener = build_opener(ProxyHandler({}))

    def fetch(path):
        with opener.open("http://127.0.0.1:8000/" + path, timeout=5) as response:
            if response.status != 200:
                raise RuntimeError("Unexpected HTTP status")
            return response.read()

    session = json.loads(fetch("session"))
    if session.get("active") is not False or type(session.get("setup")) is not bool:
        raise RuntimeError("Unexpected anonymous session")
    if b'id="root"' not in fetch("") or not fetch("static/app.js") or not fetch("static/style.css"):
        raise RuntimeError("Missing web assets")
    try:
        fetch("api")
    except HTTPError as exc:
        if exc.code != 401:
            raise RuntimeError("Unexpected API status") from None
    else:
        raise RuntimeError("Anonymous API access was accepted")
    print("PASS web assets and anonymous access checks")
    with postgres.connect(dict(host="/run/stage", dbname="postgres", user="postgres")) as conn:
        if conn.info.server_version // 10000 != 16:
            raise RuntimeError("Expected PostgreSQL 16 staging")
        if not conn.execute("SELECT 1 FROM pg_available_extensions WHERE name='postgis'").fetchone():
            raise RuntimeError("Staging image lacks PostGIS")
    print("PASS staging socket, PostgreSQL 16 and PostGIS availability")
    print("Operator enrollment pending" if session["setup"] else "Operator login configured")


if __name__ == "__main__":
    try:
        verify()
    except (OSError, ValueError, psycopg.Error, RuntimeError) as error:
        reason = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        raise SystemExit("Installation check failed — " + reason) from None
