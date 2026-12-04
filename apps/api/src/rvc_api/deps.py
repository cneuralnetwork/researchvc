"""Shared request dependencies: project lookup + authorization, revision resolution."""

from __future__ import annotations

import re
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from rvc_core.canonical import is_hash
from rvc_core.repo import Repository as LocalRepo

from . import models as m
from .db import get_db
from .errors import ApiError
from .security import Principal, authorize, current_principal
from .storage import open_repo


@dataclass
class Ctx:
    db: Session
    principal: Principal
    project: m.Project
    repo: m.Repository
    role: str
    request: Request

    _local: LocalRepo | None = None

    @property
    def local(self) -> LocalRepo:
        if self._local is None:
            self._local = open_repo(self.repo.id)
        return self._local

    def refs(self) -> dict[str, str]:
        return {r.name: r.target for r in self.db.scalars(select(m.Ref).where(m.Ref.repo_id == self.repo.id))}

    def resolve(self, rev: str | None) -> str | None:
        """Resolve a branch/tag/release name, ``name~N``, or commit id (prefix ≥ 7) to a commit id."""
        refs = self.refs()
        if not rev:
            rev = self.repo.head_ref
        mt = re.match(r"^(.+?)((?:~\d*)*)$", rev)
        base, suffix = (mt.group(1), mt.group(2)) if mt else (rev, "")
        target = None
        for cand in (base, f"refs/heads/{base}", f"refs/tags/{base}", f"refs/releases/{base}"):
            if cand in refs:
                target = refs[cand]
                break
        if target is None:
            if is_hash(base):
                target = base
            elif re.fullmatch(r"[0-9a-f]{7,63}", base):
                hits = list(self.db.scalars(select(m.Commit.oid).where(m.Commit.repo_id == self.repo.id,
                                                                        m.Commit.oid.like(base + "%")).limit(2)))
                if len(hits) == 1:
                    target = hits[0]
        if target is None:
            if base == self.repo.head_ref or base.endswith(self.project.default_branch):
                return None  # empty repository
            raise ApiError(404, "invalid_revision", f"unknown revision {rev!r}")
        if not self.local.store.has(target):
            raise ApiError(404, "invalid_revision", f"revision {rev!r} not present on server")
        cid = self.local.peel_to_commit(target)
        for n in re.findall(r"~(\d*)", suffix):
            for _ in range(int(n) if n else 1):
                ps = self.local.read_commit(cid).parents
                if not ps:
                    raise ApiError(404, "invalid_revision", f"{rev}: no parent")
                cid = ps[0]
        return cid

    def require_commit(self, rev: str | None) -> str:
        c = self.resolve(rev)
        if c is None:
            raise ApiError(404, "empty_repository", "this project has no commits yet; push one with `rvc push`")
        return c


def load_project(db: Session, org: str, project: str) -> tuple[m.Project, m.Repository]:
    o = db.scalar(select(m.Organization).where(m.Organization.slug == org))
    p = db.scalar(select(m.Project).where(m.Project.org_id == o.id, m.Project.slug == project)) if o else None
    if p is None:
        raise ApiError(404, "not_found", "project not found")
    r = db.scalar(select(m.Repository).where(m.Repository.project_id == p.id))
    if r is None:
        raise ApiError(500, "internal", "project has no repository")
    return p, r


def project_ctx(action: str):
    def dep(org: str, project: str, request: Request, db: Session = Depends(get_db),
            principal: Principal = Depends(current_principal)) -> Ctx:
        p, r = load_project(db, org, project)
        role = authorize(db, principal, p, action)
        return Ctx(db, principal, p, r, role, request)

    return dep


read_ctx = project_ctx("read")
write_ctx = project_ctx("write")
comment_ctx = project_ctx("comment")
admin_ctx = project_ctx("admin")
owner_ctx = project_ctx("delete")


def page(items: list, limit: int, key) -> dict:
    """Return a cursor page. ``items`` must already be fetched with limit+1."""
    more = len(items) > limit
    items = items[:limit]
    return {"items": items, "next_cursor": key(items[-1]) if more and items else None}
