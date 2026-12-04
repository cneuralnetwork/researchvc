"""Synchronization protocol server (docs/protocol/sync.md)."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from rvc_core.canonical import is_hash
from rvc_core.errors import CorruptObject, ObjectNotFound
from rvc_core.maintenance import object_closure, reachable
from rvc_core.sync import PROTOCOL_VERSION, decode_pack, encode_pack, validate_object_bytes

from .. import models as m
from ..config import get_settings
from ..db import get_db, utcnow
from ..deps import Ctx, load_project, read_ctx, write_ctx
from ..errors import ApiError
from ..jobs import enqueue
from ..security import ROLE_RANK, Principal, authorize, current_principal, log_security
from ..storage import open_repo, sync_ref_files

router = APIRouter(prefix="/sync/{org}/{project}", tags=["sync"])
MAX_IDS = 10_000


class IdsIn(BaseModel):
    ids: list[str] = Field(max_length=MAX_IDS)


class ClosureIn(BaseModel):
    wants: list[str] = Field(max_length=1000)
    haves: list[str] = Field(default_factory=list, max_length=MAX_IDS)


class RefUpdate(BaseModel):
    ref: str
    old: str | None
    new: str | None
    force: bool = False


class RefUpdatesIn(BaseModel):
    updates: list[RefUpdate] = Field(min_length=1, max_length=500)


class UploadIn(BaseModel):
    object_id: str
    size: int = Field(ge=0)


def _check_ids(ids: list[str]) -> None:
    for i in ids:
        if not is_hash(i):
            raise ApiError(422, "invalid_object_id", f"invalid object id {i!r}")


def _record_object(db: Session, ctx: Ctx, oid: str, data_type: str | None, size: int) -> bool:
    if db.scalar(select(m.StoredObject.id).where(m.StoredObject.repo_id == ctx.repo.id, m.StoredObject.oid == oid)):
        return False
    db.add(m.StoredObject(repo_id=ctx.repo.id, oid=oid, obj_type=data_type or "blob", size=size))
    ctx.repo.bytes_stored += size
    ctx.repo.objects_stored += 1
    return True


@router.get("/info")
def info(ctx: Ctx = Depends(read_ctx)):
    s = get_settings()
    return {"protocol": PROTOCOL_VERSION, "project": f"{ctx.project.org.slug}/{ctx.project.slug}",
            "capabilities": ["pack", "resumable-upload", "closure", "cas-refs", "signed-urls"],
            "max_pack_bytes": s.max_pack_bytes, "role": ctx.role}


@router.get("/refs")
def get_refs(ctx: Ctx = Depends(read_ctx)):
    return {"refs": ctx.refs(), "head": ctx.repo.head_ref}


@router.post("/objects/missing")
def missing(body: IdsIn, ctx: Ctx = Depends(write_ctx)):
    _check_ids(body.ids)
    lr = ctx.local
    return {"missing": [i for i in body.ids if not lr.store.has(i)]}


@router.post("/objects/pack")
async def receive_pack(request: Request, ctx: Ctx = Depends(write_ctx)):
    s = get_settings()
    body = b""
    async for chunk in request.stream():
        body += chunk
        if len(body) > s.max_pack_bytes:
            raise ApiError(413, "pack_too_large", f"pack exceeds {s.max_pack_bytes} bytes")
    lr = ctx.local
    stored = existing = 0
    try:
        items = list(decode_pack(body))
    except CorruptObject as e:
        raise ApiError(422, "corrupt_pack", str(e)) from e
    for oid, data in items:
        try:
            t = validate_object_bytes(data)
        except Exception as e:  # noqa: BLE001
            raise ApiError(422, "invalid_object", f"object {oid}: {e}") from e
        if lr.store.has(oid):
            existing += 1
        else:
            lr.store.put_bytes(data)
            stored += 1
        _record_object(ctx.db, ctx, oid, t, len(data))
    ctx.db.commit()
    return {"stored": stored, "existing": existing}


@router.post("/uploads")
def start_upload(body: UploadIn, ctx: Ctx = Depends(write_ctx)):
    if not is_hash(body.object_id):
        raise ApiError(422, "invalid_object_id", "invalid object id")
    if body.size > get_settings().max_object_bytes:
        raise ApiError(413, "object_too_large", "object exceeds server limit")
    if ctx.local.store.has(body.object_id):
        return {"stored": True}
    up = ctx.db.scalar(select(m.UploadSession).where(m.UploadSession.repo_id == ctx.repo.id,
                                                     m.UploadSession.oid == body.object_id,
                                                     m.UploadSession.completed.is_(False)))
    if up is None:
        up = m.UploadSession(repo_id=ctx.repo.id, oid=body.object_id, size=body.size, user_id=ctx.principal.user.id)
        ctx.db.add(up)
        ctx.db.commit()
    part = _part_path(ctx, up.id)
    actual = part.stat().st_size if part.exists() else 0
    if actual != up.offset:  # trust the bytes on disk (crash between write and commit)
        up.offset = actual
        ctx.db.commit()
    return {"upload_id": up.id, "offset": up.offset}


def _part_path(ctx: Ctx, upload_id: str) -> Path:
    d = ctx.local.dir / "uploads"
    d.mkdir(exist_ok=True)
    return d / f"{upload_id}.part"


@router.put("/uploads/{upload_id}")
async def upload_chunk(upload_id: str, request: Request, offset: int = Query(..., ge=0),
                       x_chunk_sha256: str | None = Header(None), ctx: Ctx = Depends(write_ctx)):
    up = ctx.db.get(m.UploadSession, upload_id)
    if not up or up.repo_id != ctx.repo.id or up.completed:
        raise ApiError(404, "not_found", "upload session not found")
    if offset != up.offset:
        raise ApiError(409, "offset_mismatch", "offset does not match server state", {"offset": up.offset})
    data = await request.body()
    if len(data) > 64 * 1024 * 1024:
        raise ApiError(413, "chunk_too_large", "chunks must be ≤ 64 MiB")
    if x_chunk_sha256 and hashlib.sha256(data).hexdigest() != x_chunk_sha256:
        raise ApiError(422, "chunk_corrupt", "chunk checksum mismatch")
    if up.offset + len(data) > up.size:
        raise ApiError(422, "size_exceeded", "upload exceeds declared size")
    with open(_part_path(ctx, up.id), "ab") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    up.offset += len(data)
    ctx.db.commit()
    return {"offset": up.offset}


@router.post("/uploads/{upload_id}/complete")
def complete_upload(upload_id: str, ctx: Ctx = Depends(write_ctx)):
    up = ctx.db.get(m.UploadSession, upload_id)
    if not up or up.repo_id != ctx.repo.id:
        raise ApiError(404, "not_found", "upload session not found")
    part = _part_path(ctx, up.id)
    if up.offset != up.size or not part.exists():
        raise ApiError(409, "incomplete", f"received {up.offset} of {up.size} bytes", {"offset": up.offset})
    with open(part, "rb") as f:
        oid, size = ctx.local.store.put_stream(f, size_hint=size if (size := up.size) <= 64 * 2**20 else None)
    part.unlink(missing_ok=True)
    if oid != up.oid:
        ctx.local.store.delete(oid)
        ctx.db.delete(up)
        ctx.db.commit()
        raise ApiError(422, "checksum_mismatch", "uploaded bytes do not match the object id")
    up.completed = True
    _record_object(ctx.db, ctx, oid, None, size)
    ctx.db.commit()
    return {"stored": True, "object_id": oid}


@router.post("/closure")
def closure(body: ClosureIn, ctx: Ctx = Depends(read_ctx)):
    _check_ids(body.wants)
    _check_ids(body.haves)
    lr = ctx.local
    haves = [h for h in body.haves if lr.store.has(h)]
    try:
        ids = object_closure(lr, body.wants, stop=set(haves))
    except ObjectNotFound as e:
        raise ApiError(404, "object_not_found", str(e)) from e
    return {"ids": ids}


@router.post("/objects/fetch")
def fetch_pack(body: IdsIn, ctx: Ctx = Depends(read_ctx)):
    _check_ids(body.ids)
    lr = ctx.local
    items = []
    total = 0
    for oid in body.ids:
        if not lr.store.has(oid):
            raise ApiError(404, "object_not_found", f"object {oid} not found")
        if lr.store.path_for(oid).stat().st_size > 8 * 1024 * 1024:
            continue  # large: client downloads via GET /objects/{oid}
        data = lr.store.get_bytes(oid)
        total += len(data)
        items.append((oid, data))
        if total > get_settings().max_pack_bytes:
            break
    return Response(encode_pack(items), media_type="application/x-rvc-pack")


@router.get("/objects/{oid}")
def get_object(oid: str, ctx: Ctx = Depends(read_ctx)):
    if not is_hash(oid) or not ctx.local.store.has(oid):
        raise ApiError(404, "object_not_found", "object not found")
    return StreamingResponse(ctx.local.store.iter_chunks(oid, verify=True), media_type="application/octet-stream",
                             headers={"X-RVC-Object": oid})


def _protection(db: Session, repo_id: str, ref: str) -> m.BranchProtection | None:
    if not ref.startswith("refs/heads/"):
        return None
    name = ref[len("refs/heads/"):]
    for bp in db.scalars(select(m.BranchProtection).where(m.BranchProtection.repo_id == repo_id)):
        if fnmatch.fnmatch(name, bp.pattern):
            return bp
    return None


@router.post("/refs/update")
def update_refs(body: RefUpdatesIn, ctx: Ctx = Depends(write_ctx)):
    """Atomic multi-ref compare-and-swap. All updates apply or none do."""
    lr = ctx.local
    db = ctx.db
    current = {r.name: r for r in db.scalars(select(m.Ref).where(m.Ref.repo_id == ctx.repo.id).with_for_update())}
    plan, rejected = [], []
    for u in body.updates:
        if not u.ref.startswith(("refs/heads/", "refs/tags/", "refs/releases/")):
            raise ApiError(422, "invalid_ref", f"cannot update {u.ref}")
        from rvc_core.refs import validate_ref_name

        try:
            validate_ref_name(u.ref[5:])
        except Exception as e:  # noqa: BLE001
            raise ApiError(422, "invalid_ref", str(e)) from e
        cur = current.get(u.ref)
        cur_val = cur.target if cur else None
        if cur_val != u.old:
            rejected.append({"ref": u.ref, "reason": "stale old value (fetch first)", "actual": cur_val})
            continue
        bp = _protection(db, ctx.repo.id, u.ref)
        if bp and ROLE_RANK[ctx.role] < ROLE_RANK[bp.min_role]:
            rejected.append({"ref": u.ref, "reason": f"protected branch requires role {bp.min_role}"})
            continue
        if u.new is None:
            if bp and not bp.allow_delete:
                rejected.append({"ref": u.ref, "reason": "protected branch cannot be deleted"})
                continue
            if u.ref.startswith(("refs/tags/", "refs/releases/")):
                rejected.append({"ref": u.ref, "reason": "tags and releases are immutable"})
                continue
            plan.append((u, None))
            continue
        if not is_hash(u.new) or not lr.store.has(u.new):
            rejected.append({"ref": u.ref, "reason": "new value is not a stored object"})
            continue
        try:
            commit = lr.peel_to_commit(u.new)
            rep_missing = _missing_closure(lr, u.new)
        except Exception as e:  # noqa: BLE001
            rejected.append({"ref": u.ref, "reason": f"invalid target: {e}"})
            continue
        if rep_missing:
            rejected.append({"ref": u.ref, "reason": f"incomplete history: {len(rep_missing)} object(s) missing",
                             "missing": rep_missing[:20]})
            continue
        if u.ref.startswith(("refs/tags/", "refs/releases/")) and cur_val is not None:
            rejected.append({"ref": u.ref, "reason": "tags and releases are immutable"})
            continue
        if cur_val and u.ref.startswith("refs/heads/") and not lr.is_ancestor(lr.peel_to_commit(cur_val), commit):
            if not u.force:
                rejected.append({"ref": u.ref, "reason": "non-fast-forward"})
                continue
            if (bp and not bp.allow_force_push) or ROLE_RANK[ctx.role] < ROLE_RANK["admin"] and bp is not None:
                rejected.append({"ref": u.ref, "reason": "force-push not allowed on protected branch"})
                continue
        plan.append((u, commit))
    if rejected:
        db.rollback()
        return {"updated": [], "rejected": rejected}
    uid = ctx.principal.user.id
    for u, _ in plan:
        cur = current.get(u.ref)
        if u.new is None:
            db.delete(cur)
        elif cur:
            cur.target, cur.updated_at, cur.updated_by = u.new, utcnow(), uid
        else:
            db.add(m.Ref(repo_id=ctx.repo.id, name=u.ref, target=u.new, updated_by=uid))
        db.add(m.RefLog(repo_id=ctx.repo.id, name=u.ref, old=u.old, new=u.new, forced=u.force, user_id=uid))
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError(409, "ref_conflict", "concurrent ref update; retry") from None
    tips = [c for _, c in plan if c]
    db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=uid, kind="push",
                           summary=f"{ctx.principal.user.name} pushed {', '.join(u.ref.split('/', 2)[-1] for u, _ in plan)}",
                           details={"updates": [u.model_dump() for u, _ in plan]}))
    db.add(m.UsageRecord(org_id=ctx.project.org_id, project_id=ctx.project.id, metric="push", quantity=1))
    log_security(db, ctx.request, "repo.push", actor=uid, project_id=ctx.project.id,
                 details={"refs": [u.ref for u, _ in plan], "forced": any(u.force for u, _ in plan)})
    enqueue(db, "ingest", {"repo_id": ctx.repo.id, "tips": tips,
                           "releases": {u.ref[len("refs/releases/"):]: u.new for u, _ in plan
                                        if u.ref.startswith("refs/releases/") and u.new}},
            project_id=ctx.project.id)
    db.commit()
    sync_ref_files(lr, ctx.refs(), ctx.repo.head_ref)
    return {"updated": [{"ref": u.ref, "old": u.old, "new": u.new} for u, _ in plan], "rejected": []}


def _missing_closure(lr, oid: str) -> list[str]:
    from rvc_core.maintenance import FsckReport

    rep = FsckReport()
    reachable(lr, {oid}, rep)
    return [x["id"] for x in rep.missing] + rep.corrupt + [x["id"] for x in rep.invalid]


# ----------------------------------------------------------------------------- signed download (no auth header)

blob_router = APIRouter(tags=["objects"])


@blob_router.get("/blobs/{repo_id}/{oid}")
def signed_blob(repo_id: str, oid: str, exp: int, sig: str):
    from ..storage import verify_signature

    if not is_hash(oid) or not verify_signature(repo_id, oid, exp, sig):
        raise ApiError(403, "invalid_signature", "invalid or expired signature")
    lr = open_repo(repo_id)
    if not lr.store.has(oid):
        raise ApiError(404, "object_not_found", "object not found")
    return StreamingResponse(lr.store.iter_chunks(oid), media_type="application/octet-stream",
                             headers={"Content-Disposition": f'attachment; filename="{oid[:16]}"',
                                      "X-Content-Type-Options": "nosniff"})


def _unused(*_):  # keep imports referenced for type checkers
    return tempfile, Principal, authorize, current_principal, load_project, get_db
