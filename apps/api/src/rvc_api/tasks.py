"""Background job handlers: ingestion, audit, embeddings."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import models as m
from .db import utcnow
from .indexer import index_commits, index_release
from .jobs import enqueue, handler
from .storage import open_repo


@handler("ingest")
def ingest(db: Session, job: m.Job) -> dict:
    repo_id = job.payload["repo_id"]
    lr = open_repo(repo_id)
    n = index_commits(db, repo_id, lr, job.payload.get("tips", []))
    for name, oid in (job.payload.get("releases") or {}).items():
        index_release(db, repo_id, lr, name, oid)
        repo = db.get(m.Repository, repo_id)
        db.add(m.ActivityEvent(project_id=repo.project_id, kind="release", summary=f"Release {name} published"))
    db.commit()
    repo = db.get(m.Repository, repo_id)
    if job.payload.get("tips"):
        proj = db.get(m.Project, repo.project_id)
        head = db.scalar(select(m.Ref).where(m.Ref.repo_id == repo_id, m.Ref.name == repo.head_ref))
        if head:
            enqueue(db, "audit", {"project_id": proj.id, "commit": head.target, "use_ai": False},
                    project_id=proj.id, dedup_key=f"audit:{proj.id}")
            db.commit()
    return {"indexed_commits": n}


@handler("audit")
def audit(db: Session, job: m.Job) -> dict:
    from rvc_intel.audit import Auditor

    proj = db.get(m.Project, job.payload["project_id"])
    repo = db.scalar(select(m.Repository).where(m.Repository.project_id == proj.id))
    lr = open_repo(repo.id)
    commit = job.payload["commit"]
    gw = None
    if job.payload.get("use_ai"):
        from .routers.research import _gateway

        class _C:  # minimal shim for _gateway
            project, repo = proj, repo
        gw = _gateway(_C)  # type: ignore[arg-type]
    findings = Auditor(lr, commit).run(gw, use_ai=bool(job.payload.get("use_ai") and gw and gw.available()))
    existing = {f.finding_id: f for f in db.scalars(select(m.AuditFinding).where(m.AuditFinding.project_id == proj.id))}
    seen = set()
    now = utcnow()
    for f in findings:
        seen.add(f.id)
        row = existing.get(f.id)
        if row is None:
            db.add(m.AuditFinding(project_id=proj.id, finding_id=f.id, commit=commit, code=f.code, severity=f.severity,
                                  tier=f.tier, title=f.title, explanation=f.explanation, evidence=f.evidence,
                                  entities=f.entities, suggestion=f.suggestion, model=f.model, first_seen=now,
                                  last_seen=now))
            if f.severity == "error":
                db.add(m.ActivityEvent(project_id=proj.id, kind="finding", summary=f"Audit: {f.title}",
                                       details={"finding": f.id}))
        else:
            row.commit, row.explanation, row.evidence, row.entities = commit, f.explanation, f.evidence, f.entities
            row.severity, row.last_seen, row.active = f.severity, now, True
            row.suggestion = f.suggestion
    for fid, row in existing.items():
        if fid not in seen and row.active:
            row.active = False  # no longer reproduced on the latest state; status history is kept
    db.commit()
    return {"findings": len(findings), "commit": commit}
