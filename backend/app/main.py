import json
import logging
import re
import sys
import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from .api import admin, analytics, auth, exams, labs, learn
from .config import settings
from .db import get_db


class JsonFormatter(logging.Formatter):
    def format(self, r: logging.LogRecord) -> str:
        out = {"ts": self.formatTime(r, "%Y-%m-%dT%H:%M:%S%z"), "level": r.levelname, "logger": r.name, "msg": r.getMessage(), **getattr(r, "fields", {})}
        if r.exc_info:
            out["exc"] = self.formatException(r.exc_info)
        return json.dumps(out, ensure_ascii=False)


handler = logging.StreamHandler(sys.stdout)
handler.setFormatter(JsonFormatter())
logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)
logging.getLogger("uvicorn.access").disabled = True
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("academy")

app = FastAPI(title="Cyber Academy API", version="1.0.0", docs_url="/api/docs", redoc_url=None, openapi_url="/api/openapi.json")
for module in (auth, learn, exams, labs, analytics, admin):
    app.include_router(module.router)


@app.middleware("http")
async def request_log(request: Request, call_next):
    rid, start = uuid.uuid4().hex[:12], time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        log.exception("unhandled error", extra={"fields": {"request_id": rid, "path": request.url.path}})
        response = JSONResponse({"detail": f"حصل خطأ في السيرفر. رقم الطلب: {rid}"}, 500)
    response.headers["X-Request-ID"] = rid
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.url.path.startswith("/api/") and "Cache-Control" not in response.headers:
        response.headers["Cache-Control"] = "no-store"
    if request.url.path not in ("/healthz", "/readyz"):
        # Path only: query strings may carry private values.
        log.info("request", extra={"fields": {"request_id": rid, "method": request.method, "path": request.url.path,
                                              "status": response.status_code, "ms": round((time.perf_counter() - start) * 1000, 1)}})
    return response


@app.get("/healthz", include_in_schema=False)
def healthz():
    return {"status": "ok"}


@app.get("/readyz", include_in_schema=False)
def readyz(db: Session = Depends(get_db)):
    db.execute(text("select 1"))
    return {"status": "ready"}


@app.get("/api/assets/{name}", tags=["assets"])
def asset(name: str):
    path = Path(settings().assets_dir) / name
    if not re.fullmatch(r"[0-9a-f]{24}\.(png|jpg|gif|webp)", name) or not path.is_file():
        raise HTTPException(404, "الصورة دي مش موجودة.")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=31536000, immutable"})
