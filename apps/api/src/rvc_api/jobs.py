"""Durable background jobs backed by the database.

* enqueue is transactional with the caller's data (same session)
* workers claim with ``FOR UPDATE SKIP LOCKED`` on PostgreSQL (row-level, multi-worker safe);
  on SQLite a single worker claims with an optimistic status flip
* deduplication: a pending job with the same (kind, dedup_key) is reused
* retries with exponential backoff up to ``max_attempts``; failures never touch history
"""

from __future__ import annotations

import logging
import os
import socket
import traceback
from collections.abc import Callable
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from .config import get_settings
from .db import SessionLocal, is_postgres, utcnow
from .models import Job

log = logging.getLogger("rvc.jobs")
HANDLERS: dict[str, Callable[[Session, Job], dict]] = {}
WORKER_ID = f"{socket.gethostname()}:{os.getpid()}"


def handler(kind: str):
    def deco(fn):
        HANDLERS[kind] = fn
        return fn

    return deco


def enqueue(db: Session, kind: str, payload: dict, *, project_id: str | None = None,
            dedup_key: str | None = None, delay: float = 0) -> Job:
    if dedup_key:
        existing = db.scalar(select(Job).where(Job.kind == kind, Job.dedup_key == dedup_key,
                                               Job.status == "pending"))
        if existing:
            existing.payload = payload
            return existing
    j = Job(kind=kind, payload=payload, project_id=project_id, dedup_key=dedup_key,
            run_after=utcnow() + timedelta(seconds=delay))
    db.add(j)
    db.flush()
    if get_settings().inline_jobs:
        db.commit()
        run_job(j.id)
    return j


def claim(db: Session) -> Job | None:
    now = utcnow()
    q = select(Job).where(Job.status == "pending", Job.run_after <= now).order_by(Job.run_after).limit(1)
    if is_postgres():
        j = db.scalar(q.with_for_update(skip_locked=True))
        if j is None:
            return None
        j.status, j.locked_by, j.locked_at = "running", WORKER_ID, now
        j.attempts += 1
        db.commit()
        return j
    j = db.scalar(q)
    if j is None:
        return None
    res = db.execute(update(Job).where(Job.id == j.id, Job.status == "pending")
                     .values(status="running", locked_by=WORKER_ID, locked_at=now, attempts=Job.attempts + 1))
    db.commit()
    if res.rowcount != 1:
        return None
    db.refresh(j)
    return j


def run_job(job_id: str) -> None:
    db = SessionLocal()
    try:
        j = db.get(Job, job_id)
        if j is None:
            return
        if j.status == "pending":
            j.status, j.locked_by, j.locked_at = "running", WORKER_ID, utcnow()
            j.attempts += 1
            db.commit()
        _execute(db, j)
    finally:
        db.close()


def _execute(db: Session, j: Job) -> None:
    fn = HANDLERS.get(j.kind)
    try:
        if fn is None:
            raise RuntimeError(f"no handler for job kind {j.kind}")
        result = fn(db, j)
        j.status, j.result, j.finished_at, j.error = "done", result or {}, utcnow(), None
        db.commit()
    except Exception as e:  # noqa: BLE001 — jobs record failures instead of crashing the worker
        db.rollback()
        j = db.get(Job, j.id)
        j.error = f"{type(e).__name__}: {e}\n{traceback.format_exc()[-4000:]}"
        if j.attempts >= j.max_attempts:
            j.status, j.finished_at = "failed", utcnow()
        else:
            j.status = "pending"
            j.run_after = utcnow() + timedelta(seconds=2 ** j.attempts * 5)
        db.commit()
        log.warning("job %s (%s) failed: %s", j.id, j.kind, e)


def work_once() -> bool:
    db = SessionLocal()
    try:
        j = claim(db)
        if j is None:
            return False
        _execute(db, j)
        return True
    finally:
        db.close()


def recover_stale(minutes: int = 30) -> int:
    db = SessionLocal()
    try:
        cutoff = utcnow() - timedelta(minutes=minutes)
        res = db.execute(update(Job).where(Job.status == "running", Job.locked_at < cutoff)
                         .values(status="pending", locked_by=None))
        db.commit()
        return res.rowcount or 0
    finally:
        db.close()
