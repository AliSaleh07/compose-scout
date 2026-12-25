import json
import os
import secrets
import shutil
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..config import settings
from ..content import ENTITIES, ContentError, dump, export_bundle, import_bundle, upsert
from ..db import get_db
from ..models import Asset, now
from ..security import admin_user

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])
MAGIC = {b"\x89PNG\r\n\x1a\n": ("png", "image/png"), b"\xff\xd8\xff": ("jpg", "image/jpeg"), b"GIF8": ("gif", "image/gif")}


def spec(entity: str):
    if entity not in ENTITIES:
        raise HTTPException(404, "نوع المحتوى ده مش موجود.")
    return ENTITIES[entity]


@router.get("/content/{entity}")
def list_rows(entity: str, db: Session = Depends(get_db)):
    _, model, _ = spec(entity)
    rows = db.scalars(select(model).order_by(model.order, model.id))
    return [{"slug": r.slug, "label": getattr(r, "title", None) or getattr(r, "prompt", None) or getattr(r, "front", ""),
             "status": getattr(r, "status", None), "edited": r.edited_at} for r in rows]


@router.get("/content/{entity}/{slug}")
def get_row(entity: str, slug: str, db: Session = Depends(get_db)):
    _, model, _ = spec(entity)
    row = db.scalar(select(model).where(model.slug == slug))
    if not row:
        raise HTTPException(404, "العنصر ده مش موجود.")
    return dump(row, entity)


@router.put("/content/{entity}/{slug}")
def put_row(entity: str, slug: str, body: dict, create: bool = False, db: Session = Depends(get_db)):
    _, model, _ = spec(entity)
    if body.get("slug") != slug:
        raise HTTPException(422, "الـ slug ثابت: سجلات التقدم مربوطة بيه.")
    exists = db.scalar(select(model.id).where(model.slug == slug))
    if create and exists:
        raise HTTPException(409, "فيه عنصر بنفس الـ slug.")
    if not create and not exists:
        raise HTTPException(404, "العنصر ده مش موجود.")
    try:
        row, _ = upsert(db, entity, body, edited=True)
    except ContentError as e:
        db.rollback()
        raise HTTPException(422, str(e))
    db.commit()
    db.refresh(row)
    return dump(row, entity)


@router.delete("/content/{entity}/{slug}", status_code=204)
def delete_row(entity: str, slug: str, db: Session = Depends(get_db)):
    _, model, _ = spec(entity)
    row = db.scalar(select(model).where(model.slug == slug))
    if not row:
        raise HTTPException(404, "العنصر ده مش موجود.")
    db.delete(row)
    db.commit()


@router.get("/export")
def export(db: Session = Depends(get_db)):
    body = json.dumps(export_bundle(db), ensure_ascii=False, indent=1)
    return Response(body, media_type="application/json", headers={"Content-Disposition": f'attachment; filename="academy-content-{now():%Y%m%d}.json"'})


@router.post("/import")
async def import_content(file: UploadFile = File(...), db: Session = Depends(get_db)):
    raw = await file.read(20 * 1024 * 1024 + 1)
    if len(raw) > 20 * 1024 * 1024:
        raise HTTPException(413, "الملف أكبر من 20MB.")
    try:
        bundle = json.loads(raw)
        if not isinstance(bundle, dict):
            raise ContentError("الملف لازم يكون JSON object فيه أقسام زي tracks وlessons.")
        stats = import_bundle(db, bundle, edited=True)
    except (ValueError, TypeError, AttributeError) as e:
        db.rollback()
        raise HTTPException(422, f"الملف متسجلش ومفيش حاجة اتغيرت. {e}")
    db.commit()
    return stats


@router.get("/assets")
def assets(db: Session = Depends(get_db)):
    return [{"filename": a.filename, "label": a.label, "size": a.size, "url": f"/api/assets/{a.filename}"} for a in db.scalars(select(Asset).order_by(Asset.id.desc()))]


@router.post("/assets", status_code=201)
async def upload(file: UploadFile = File(...), label: str = Form("", max_length=200), db: Session = Depends(get_db)):
    raw = await file.read(settings().max_asset_bytes + 1)
    if len(raw) > settings().max_asset_bytes:
        raise HTTPException(413, "الصورة أكبر من 5MB.")
    kind = next((v for m, v in MAGIC.items() if raw.startswith(m)), None)
    if not kind and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        kind = ("webp", "image/webp")
    if not kind:  # decided by content, not by name; SVG is refused because it can carry script
        raise HTTPException(415, "المسموح PNG وJPEG وWebP وGIF بس.")
    name = f"{secrets.token_hex(12)}.{kind[0]}"
    Path(settings().assets_dir).mkdir(parents=True, exist_ok=True)
    (Path(settings().assets_dir) / name).write_bytes(raw)
    db.add(Asset(filename=name, label=label or (file.filename or "")[:200], mime=kind[1], size=len(raw)))
    db.commit()
    return {"filename": name, "url": f"/api/assets/{name}"}


@router.get("/health")
def health(db: Session = Depends(get_db)):
    from .labs import runner
    disk = shutil.disk_usage(settings().assets_dir if os.path.isdir(settings().assets_dir) else "/")
    labs: dict = {"enabled": settings().labs_enabled}
    if settings().labs_enabled:
        try:
            labs |= {"ok": True, **runner("GET", "/health", timeout=5)}
        except HTTPException as e:
            labs |= {"ok": False, "error": e.detail}
    return {"database": {"ok": True, "version": db.scalar(text("show server_version")), "size_bytes": db.scalar(text("select pg_database_size(current_database())")),
                         "migration": db.scalar(text("select version_num from alembic_version"))},
            "disk": {"free_bytes": disk.free, "total_bytes": disk.total}, "labs": labs,
            "content": {e: db.scalar(select(func.count()).select_from(m)) for e, (_, m, _) in ENTITIES.items()}, "time": now()}
