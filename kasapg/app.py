"""Single-operator pilot. One process owns the queue and short-lived plans."""
import asyncio
import json
import os
import secrets
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import postgres, source
from .profiles import Store, check_target, local_root, target_dsn
from .source import Problem

load_dotenv(interpolate=False)
static = Path(__file__).parent / "static"
work = Path(os.environ["WORK_DIR"]).resolve()
work.mkdir(mode=0o700, parents=True, exist_ok=True)
password_file = os.getenv("APP_PASSWORD_FILE")
password = Path(password_file).read_text().strip() if password_file else os.getenv("APP_PASSWORD", "")
pool = ThreadPoolExecutor(max_workers=1)
lock = threading.RLock()
sessions, jobs, plans, items, catalogs = {}, {}, {}, {}, {}
history = work / "history.jsonl"
scan_time = 0
scan_error = ""
active = None
store: Store


def legacy_targets():
    path = os.getenv("TARGETS_FILE")
    return json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else {}


def targets():
    choices = {p["id"]: p for p in store.data.values() if p["kind"] == "target" and p["enabled"]}
    return [dict(id=k, name=p["name"], database=p["database"], schema=p["schema"]) for k,p in choices.items()] + [
        dict(id="legacy:"+name, name=name, database="", schema="") for name in legacy_targets()]


def resolve_target(key):
    if key.startswith("legacy:"):
        return legacy_targets().get(key[7:])
    row = store.data.get(key)
    if row and row["kind"] == "target" and row["enabled"]:
        return target_dsn(row)


def storage_config(key):
    if key == "legacy":
        return source.info()
    return store.config(key)


def stage_dsn():
    path = os.getenv("STAGE_DSN_FILE")
    return Path(path).read_text().strip() if path else ""


def refresh():
    global items, scan_time, scan_error
    storages = [p for p in store.data.values() if p["kind"] == "storage"]
    if not storages and os.getenv("BACKUP_DIR"):
        storages = [dict(id="legacy", enabled=True, name="Varsayılan")]
    found, failed = [], []
    for storage in storages:
        if not storage["enabled"]:
            continue
        try:
            records = source.scan(storage_config(storage["id"]))
        except Exception:
            failed.append(storage["name"])
            continue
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
        items, scan_time = fresh, time.time()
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
            if not active and time.time() - scan_time >= max(30, int(os.getenv("SCAN_INTERVAL_SECONDS","300"))):
                submit("Dizin taraması", refresh)
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app):
    global store
    if len(password) < 16:
        raise RuntimeError("Uygulama parolası en az 16 karakter olmalı.")
    if local_root():
        root = Path(local_root()).resolve()
        if work.is_relative_to(root) or root.is_relative_to(work):
            raise RuntimeError("WORK_DIR ve BACKUP_DIR ayrı dizinler olmalı.")
    store = Store(work)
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
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(Problem)
async def handled(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=400)


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"detail": "İstek alanları geçersiz."}, status_code=422)


@app.get("/")
def index():
    return FileResponse(static / "index.html")


class Login(BaseModel):
    password: str


@app.get("/session")
def session(request: Request):
    return {"active": sessions.get(request.cookies.get("session"), 0) > time.time()}


@app.post("/login")
async def login(data: Login, response: Response):
    if not secrets.compare_digest(data.password.encode(), password.encode()):
        await asyncio.sleep(1)
        raise HTTPException(401, "Parola hatalı.")
    token = secrets.token_urlsafe(32)
    sessions.clear()
    sessions[token] = time.time() + 28800
    response.set_cookie("session", token, httponly=True, samesite="strict", max_age=28800,
                        secure=os.getenv("COOKIE_SECURE","false").lower()=="true")
    return {"ok": True}


def auth(request: Request):
    if sessions.get(request.cookies.get("session"), 0) < time.time():
        raise HTTPException(401, "Oturum açın.")


protected = [Depends(auth)]


@app.post("/logout", dependencies=protected)
def logout(response: Response):
    sessions.clear()
    response.delete_cookie("session")
    discard()


@app.get("/api", dependencies=protected)
def state():
    with lock:
        return dict(profiles=store.public(), items=[{k:v for k,v in obj.items() if k not in ("signature","digest")}
                    for obj in items.values()], targets=targets(), stage=bool(stage_dsn()),
                    scan_time=scan_time, error=scan_error, active=active)


@app.post("/api/profiles/test", dependencies=protected)
def test_profile(data: dict):
    with lock:
        row = store.candidate(data)
    try:
        if row["kind"] == "target":
            return {"schemas": check_target(row)}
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
    return change_profile(data=data)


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
        config = storage_config(item["storage"])
        with tempfile.TemporaryDirectory(dir=work, prefix="kasapg-job-") as tmp, source.archive(item, Path(tmp), config=config) as path:
            result = postgres.inspect(path)
        catalogs[key] = result
    return submit("Katalog · " + item["label"], read)


class Selection(BaseModel):
    backup: str
    schema_id: str
    table_id: str = ""
    schema: str = Field(max_length=63)
    table: str = Field(default="", max_length=63)
    profile: str
    structure: bool = False


@app.post("/api/plans", dependencies=protected)
def plan(data: Selection):
    item = item_by_id(data.backup)
    cat = catalogs.get(data.backup)
    target = resolve_target(data.profile)
    if not cat or not target or not stage_dsn():
        raise Problem("Katalog, hazırlık sunucusu veya hedef profili eksik.")

    def build():
        discard()
        tmp = tempfile.TemporaryDirectory(dir=work, prefix="kasapg-job-")
        folder = Path(tmp.name)
        try:
            with source.archive(item, folder, snapshot=True, config=storage_config(item["storage"])) as path:
                if postgres.inspect(path)["fingerprint"] != cat["fingerprint"]:
                    raise Problem("Katalog değişti.")
                result = postgres.prepare(path, cat, data.model_dump(), folder, stage_dsn(), target)
            token = secrets.token_hex(24)
            expires = time.time()+900
            with lock:
                plans[token] = tmp, result, target, expires, data.profile
            return dict(token=token, expires=expires, **result)
        except Exception:
            tmp.cleanup()
            raise
    return submit(f"Prova · {item['label']} → {data.profile} / {data.schema}.{data.table}", build)


@app.post("/api/plans/{token}/approve", dependencies=protected)
def approve(token: str):
    with lock:
        if active:
            raise HTTPException(409, "Başka bir işlem devam ediyor.")
        if token not in plans:
            raise Problem("Plan geçersiz veya kullanılmış.")
        tmp, result, target, expires, name = plans.pop(token)
        def publish():
            with tmp:
                if time.time() >= expires or resolve_target(name) != target:
                    raise Problem("Planın süresi geçti veya hedef değişti.")
                postgres.apply(result, Path(tmp.name), target)
                return {"rows": result["rows"]}
        return submit(f"Aktarım · {name} / {result['schema']}.{result['table'] or '*'}", publish)
