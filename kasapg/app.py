"""Single-operator pilot. One process owns the queue and short-lived plans."""
import asyncio
import json
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import postgres, source, auth as credentials
from .profiles import Store, check_target, available_files, PRIVATE, target_dsn
from .source import Problem

static = Path(__file__).parent / "static"
work = Path("/work")
keys = Path("/profile-keys")
verifier = keys / "login.scrypt"
stage = "host=/run/stage dbname=postgres user=postgres"
pool = ThreadPoolExecutor(max_workers=1)
lock = threading.RLock()
sessions, jobs, plans, items, catalogs = {}, {}, {}, {}, {}
history = work / "history.jsonl"
last_scans = {}
failed_scans = {}
scan_error = ""
active = None
store: Store


def targets():
    return [dict(id=p["id"], name=p["name"], database=p["database"], schema=p["schema"])
            for p in store.data.values() if p["kind"] == "target" and p["enabled"]]


def resolve_target(key):
    row = store.data.get(key)
    if row and row["kind"] == "target" and row["enabled"]:
        return target_dsn(row)


def due(storage):
    return storage["enabled"] and time.monotonic() - last_scans.get(storage["id"], -float("inf")) >= storage.get("scan_seconds", 300)


def refresh(automatic=False):
    global items, scan_error
    storages = [p for p in store.data.values() if p["kind"] == "storage" and p["enabled"]]
    found = []
    for storage in storages:
        key = storage["id"]
        if automatic and not due(storage):
            found.extend(r for r in items.values() if r["storage"] == key)
            continue
        try:
            records = source.scan(store.config(key))
            failed_scans.pop(key, None)
        except Exception:
            failed_scans[key] = storage["name"]
            continue
        finally:
            last_scans[key] = time.monotonic()
        for row in records:
            src = next((p for p in store.data.values() if p["kind"] == "source" and
                        p["storage"] == storage["id"] and p["label"] == row["label"]), None)
            if src and not src["enabled"]:
                continue
            row.update(group=src["id"] if src else "", storage_name=storage["name"],
                       source_name=src["name"] if src else row["label"],
                       preferred=src["target"] if src else "")
            found.append(row)
    with lock:
        fresh = {i["id"]: i for i in sorted(found, key=lambda x: x["modified"], reverse=True)}
        for key in list(catalogs):
            if items.get(key) != fresh.get(key):
                catalogs.pop(key)
        items = fresh
        failed = list(failed_scans.values())
        scan_error = ("Erişilemeyen depolama alanları · " + ", ".join(failed)) if failed else ""


def record(job):
    with history.open("a", encoding="utf8") as stream:
        entry = {key: job[key] for key in ("start", "end", "status")}
        entry["label"] = job["label"].split(" · ")[0]
        stream.write(json.dumps(entry, ensure_ascii=False)+"\n")


def execute(task, key):
    global active
    job = jobs[key]
    try:
        result = task()
        job.update(status="ok", result=result)
    except Exception as exc:
        msg = str(exc) if isinstance(exc, Problem) else "İşlem tamamlanamadı. Erişim, disk, bağlantı ve bağımlılıkları kontrol edin."
        job.update(status="error", error=msg)
    finally:
        with lock:
            active = None
            job["end"] = time.time()
            record(job)
            while len(jobs) > 150:
                jobs.pop(next(iter(jobs)))


def submit(label, task):
    global active
    with lock:
        if active:
            raise HTTPException(409, "Başka bir işlem devam ediyor.")
        key = secrets.token_hex(16)
        jobs[key] = dict(id=key, label=label, start=time.time(), status="busy")
        active = key
        pool.submit(execute, task, key)
        return dict(job=key)


def discard():
    with lock:
        for token in list(plans):
            plans.pop(token)[0].cleanup()


async def maintain():
    while True:
        with lock:
            if any(time.time() >= p[3] for p in plans.values()):
                discard()
            if not active and any(due(p) for p in store.data.values() if p["kind"] == "storage"):
                submit("Dizin taraması", lambda: refresh(automatic=True))
        await asyncio.sleep(5)


@asynccontextmanager
async def lifespan(app):
    global store
    dbfile, keyfile = PRIVATE / "profile_database", PRIVATE / "profile_key"
    store = Store(work, keys=keys, dbfile=dbfile if dbfile.is_file() else None,
                  external=keyfile if keyfile.is_file() else None)
    timer = asyncio.create_task(maintain())
    yield
    timer.cancel()
    pool.shutdown(wait=True)
    discard()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=static))


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST" and request.headers.get("X-KasaPG") != "1":
        return JSONResponse({"detail": "Geçersiz istek."}, status_code=403)
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if not length.isdigit() or len(length) > 6 or int(length) > 65536:
            return JSONResponse({"detail": "İstek boyutu geçersiz veya 64 KB sınırını aşıyor."}, status_code=413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    policy = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    if nonce := getattr(request.state, "style_nonce", None):
        policy += f"; style-src 'self' 'nonce-{nonce}'"
    response.headers["Content-Security-Policy"] = policy
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(Problem)
async def handled(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "İstek alanları geçersiz."}, status_code=422)


@app.get("/")
def index(request: Request):
    request.state.style_nonce = secrets.token_urlsafe(24)
    template = (static / "index.html").read_text(encoding="utf8")
    return HTMLResponse(template.replace("__STYLE_NONCE__", request.state.style_nonce))


class Login(BaseModel):
    password: str = Field(max_length=1024)


COOKIE = "kasapg_session"


def cookie_scope(request):
    prefixed = request.headers.get("x-forwarded-prefix") == "/kasapg"
    return dict(path="/kasapg/" if prefixed else "/", httponly=True, samesite="strict",
                secure=prefixed or request.url.scheme == "https")


@app.get("/session")
def session(request: Request):
    return {"active": sessions.get(request.cookies.get(COOKIE), 0) > time.time(),
            "setup": not verifier.exists()}


@app.post("/setup")
def setup(data: Login, request: Request, response: Response):
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(403, "İlk kurulumu yerel panelden yapın.")
    credentials.enroll(verifier, data.password)
    return start_session(request, response)


@app.post("/login")
async def login(data: Login, request: Request, response: Response):
    if not await asyncio.to_thread(credentials.matches, verifier, data.password):
        await asyncio.sleep(1)
        raise HTTPException(401, "Parola hatalı.")
    return start_session(request, response)


def start_session(request, response):
    token = secrets.token_urlsafe(32)
    sessions.clear()
    sessions[token] = time.time() + 28800
    response.set_cookie(COOKIE, token, max_age=28800, **cookie_scope(request))
    return {"ok": True}


def auth(request: Request):
    if sessions.get(request.cookies.get(COOKIE), 0) < time.time():
        raise HTTPException(401, "Oturum açın.")


protected = [Depends(auth)]


@app.post("/logout", dependencies=protected)
def logout(request: Request, response: Response):
    sessions.clear()
    response.delete_cookie(COOKIE, **cookie_scope(request))
    discard()


@app.get("/api", dependencies=protected)
def state():
    with lock:
        return dict(profiles=store.public(), items=[{k:v for k,v in obj.items() if k not in ("signature","digest")}
                    for obj in items.values()], targets=targets(), error=scan_error, active=active,
                    files={g: available_files(g) for g in ("ca", "ssh", "databasus")})


@app.post("/api/profiles/test", dependencies=protected)
def test_profile(data: dict):
    with lock:
        row = store.candidate(data)
    try:
        if row["kind"] == "target":
            return check_target(row)
        if row["kind"] == "storage":
            rows = source.scan(store.config(row["id"], row))
            return {"labels": sorted({r["label"] for r in rows}), "count": len(rows)}
        raise Problem("Bağlantı için bir depolama veya hedef profili seçin.")
    except Problem:
        raise
    except Exception:
        raise Problem("Bağlantı kurulamadı. Sunucu, yetki ve güven ayarlarını kontrol edin.") from None


@app.post("/api/profiles", dependencies=protected)
def save_profile(data: dict):
    if data.get("kind") != "target":
        return change_profile(data=data)
    raw = data.copy()
    with lock:
        snapshot = store.data
        row = store.candidate(raw)
        previous = snapshot.get(row["id"])
        # Disabling an unreachable target must not depend on a successful connection.
        if previous and row == dict(previous, enabled=False):
            return change_profile(data=raw)
    # A direct save must enforce the same role check as the connection test.
    check_target(row)
    with lock:
        if store.data is not snapshot:
            raise Problem("Profiller değişti. Hedefi yeniden açın.")
        return change_profile(data=raw)


@app.post("/api/profiles/{key}/delete", dependencies=protected)
def delete_profile(key: str):
    return change_profile(key=key)


def change_profile(data=None, key=None):
    with lock:
        if active:
            raise HTTPException(409, "Devam eden işlemi bekleyin.")
        try:
            if key is not None:
                kind = store.data.get(key, {}).get("kind")
                store.delete(key)
            else:
                key = store.save(data)
                kind = store.data[key]["kind"]
        except Problem:
            raise
        except Exception:
            raise Problem("Profil deposuna yazılamadı.") from None
        discard()
        if kind == "target":
            return {"id": key}
        last_scans.clear()
        failed_scans.clear()
        items.clear()
        catalogs.clear()
        return {"id": key, **submit("Dizin taraması", refresh)}


@app.post("/api/scan", dependencies=protected)
def scan():
    return submit("Dizin taraması", refresh)


@app.get("/api/jobs/{key}", dependencies=protected)
def job(key: str):
    with lock:
        if key not in jobs:
            raise HTTPException(404,"İş bulunamadı.")
        return jobs[key].copy()


@app.get("/api/history", dependencies=protected)
def log():
    with lock:
        if not history.exists():
            return []
        from collections import deque
        with history.open(encoding="utf8") as stream:
            return [json.loads(line) for line in reversed(deque(stream, maxlen=100))]


def item_by_id(key):
    if key not in items:
        raise Problem("Kaynak değişti. Yeniden tarayın.")
    return items[key]


@app.get("/api/catalog/{key}", dependencies=protected)
def catalog(key: str):
    item_by_id(key)
    return catalogs.get(key)


@app.post("/api/catalog/{key}", dependencies=protected)
def inspect(key: str):
    item = item_by_id(key)
    def read():
        config = store.config(item["storage"])
        with tempfile.TemporaryDirectory(dir=work, prefix="kasapg-job-") as tmp, source.archive(item, Path(tmp), config) as path:
            result = postgres.inspect(path)
        catalogs[key] = result
    return submit("Katalog · " + item["label"], read)


class Selection(BaseModel):
    backup: str
    schema_id: str
    table_id: str = ""
    table_ids: list[str] = Field(default_factory=list, min_length=1)
    table_names: dict[str, str] = Field(default_factory=dict, min_length=1)
    target_schema: str = Field(alias="schema", max_length=63)
    table: str = Field(default="", max_length=63)
    profile: str
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_tables(self):
        if self.table_ids:
            if "table_id" in self.model_fields_set or not all(self.table_ids):
                raise ValueError("Tablo seçimi belirsiz.")
            if len(set(self.table_ids)) != len(self.table_ids) or (len(self.table_ids) > 1 and self.table):
                raise ValueError("Tablo seçimi veya hedef adı geçersiz.")
        if self.table_names:
            try:
                postgres.validate_table_names(self.table_ids, self.table_names, self.table)
            except Problem as exc:
                raise ValueError(str(exc)) from None
        return self


@app.post("/api/plans", dependencies=protected)
def plan(data: Selection):
    item = item_by_id(data.backup)
    cat = catalogs.get(data.backup)
    target = resolve_target(data.profile)
    if not cat or not target:
        raise Problem("Katalog veya hedef profili eksik.")

    def build():
        discard()
        tmp = tempfile.TemporaryDirectory(dir=work, prefix="kasapg-job-")
        folder = Path(tmp.name)
        try:
            with source.archive(item, folder, store.config(item["storage"]), snapshot=True) as path:
                if postgres.inspect(path)["fingerprint"] != cat["fingerprint"]:
                    raise Problem("Katalog değişti.")
                selection = data.model_dump(by_alias=True, exclude_unset=True)
                result = postgres.prepare(path, cat, selection, folder, stage, target)
            token = secrets.token_hex(24)
            expires = time.time()+900
            with lock:
                plans[token] = tmp, result, target, expires, data.profile
            return dict(token=token, expires=expires, **result)
        except Exception:
            tmp.cleanup()
            raise
    scope = data.table or (f"{len(data.table_ids)} tablo" if data.table_ids else "Tüm tablolar")
    return submit(f"Prova · {item['label']} → {data.profile} / {data.target_schema} · {scope}", build)


@app.post("/api/plans/{token}/approve", dependencies=protected)
def approve(token: str):
    with lock:
        if active:
            raise HTTPException(409, "Başka bir işlem devam ediyor.")
        if token not in plans:
            raise Problem("Plan geçersiz veya kullanılmış.")
        tmp, result, target, expires, name = plans[token]
        del plans[token]
        def publish():
            with tmp:
                if time.time() >= expires or resolve_target(name) != target:
                    raise Problem("Planın süresi geçti veya hedef değişti.")
                postgres.apply(result, Path(tmp.name), target)
                return {"rows": result["rows"]}
        scope = result["table"] or f"{len(result['rows'])} tablo"
        return submit(f"Aktarım · {name} / {result['schema']} · {scope}", publish)
