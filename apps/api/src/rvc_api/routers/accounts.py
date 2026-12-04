"""Auth, organizations, projects, memberships, invitations, tokens."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models as m
from ..config import get_settings
from ..db import get_db, utcnow
from ..deps import Ctx, admin_ctx, owner_ctx, read_ctx
from ..errors import ApiError
from ..security import (
    CSRF_COOKIE,
    ROLE_RANK,
    SESSION_COOKIE,
    SLUG,
    Principal,
    current_principal,
    hash_password,
    limiter,
    log_security,
    new_api_token,
    new_session,
    org_role,
    project_role,
    token_hash,
    verify_password,
)

router = APIRouter()


# ----------------------------------------------------------------------------- schemas


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=10, max_length=200)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    scopes: list[str] = ["read", "write"]
    project_id: str | None = None
    expires_days: int | None = Field(90, ge=1, le=3650)


class OrgIn(BaseModel):
    slug: str
    name: str = Field(min_length=1, max_length=200)


class ProjectIn(BaseModel):
    slug: str
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    visibility: str = "private"
    default_branch: str = "main"


class ProjectPatch(BaseModel):
    name: str | None = None
    description: str | None = None
    visibility: str | None = None
    default_branch: str | None = None
    settings: dict | None = None
    version: int


class MemberIn(BaseModel):
    email: EmailStr
    role: str


def user_out(u: m.User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "created_at": u.created_at}


def project_out(p: m.Project, org: m.Organization, role: str | None = None, repo: m.Repository | None = None) -> dict:
    return {"id": p.id, "org": org.slug, "slug": p.slug, "name": p.name, "description": p.description,
            "visibility": p.visibility, "default_branch": p.default_branch, "settings": _public_settings(p.settings),
            "created_at": p.created_at, "role": role, "version": p.version,
            "sync_url": f"{get_settings().public_url}/api/v1/sync/{org.slug}/{p.slug}",
            "storage_bytes": repo.bytes_stored if repo else None}


def _public_settings(s: dict) -> dict:
    s = dict(s or {})
    ai = dict(s.get("ai") or {})
    if ai.get("api_key_encrypted"):
        ai["api_key_encrypted"] = None
        ai["has_api_key"] = True
    s["ai"] = ai
    return s


def _set_session_cookies(resp: Response, tok: str) -> None:
    secure = get_settings().public_url.startswith("https")
    max_age = get_settings().session_days * 86400
    resp.set_cookie(SESSION_COOKIE, tok, httponly=True, samesite="lax", secure=secure, max_age=max_age, path="/")
    resp.set_cookie(CSRF_COOKIE, secrets.token_urlsafe(24), httponly=False, samesite="lax", secure=secure,
                    max_age=max_age, path="/")


# ----------------------------------------------------------------------------- auth


@router.post("/auth/register", status_code=201, tags=["auth"])
def register(body: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    if s.auth_mode == "jwt" or not s.allow_registration:
        raise ApiError(403, "registration_disabled", "self-registration is disabled on this server")
    if not limiter().hit(f"register:{request.client.host if request.client else '?'}", s.auth_rate_limit_per_minute):
        raise ApiError(429, "rate_limited", "too many attempts")
    email = body.email.lower()
    if db.scalar(select(m.User).where(m.User.email == email)):
        raise ApiError(409, "email_taken", "an account with this email already exists")
    u = m.User(email=email, name=body.name, password_hash=hash_password(body.password))
    first = db.scalar(select(func.count(m.User.id))) == 0
    u.is_superuser = bool(first and s.env != "production")
    db.add(u)
    db.flush()
    # personal organization
    base = "".join(c if c.isalnum() else "-" for c in email.split("@")[0].lower()).strip("-")[:40] or "user"
    slug = base
    while db.scalar(select(m.Organization).where(m.Organization.slug == slug)):
        slug = f"{base}-{secrets.token_hex(2)}"
    org = m.Organization(slug=slug, name=f"{body.name}'s workspace")
    db.add(org)
    db.flush()
    db.add(m.OrgMembership(org_id=org.id, user_id=u.id, role="owner"))
    tok = new_session(db, u, request.headers.get("user-agent"))
    log_security(db, request, "user.register", actor=u.id)
    db.commit()
    _set_session_cookies(response, tok)
    return {"user": user_out(u), "token": tok, "organization": org.slug}


@router.post("/auth/login", tags=["auth"])
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    s = get_settings()
    ip = request.client.host if request.client else "?"
    if not limiter().hit(f"login:{ip}", s.auth_rate_limit_per_minute) or \
            not limiter().hit(f"login:{body.email.lower()}", s.auth_rate_limit_per_minute):
        raise ApiError(429, "rate_limited", "too many login attempts")
    u = db.scalar(select(m.User).where(m.User.email == body.email.lower()))
    if not u or not verify_password(body.password, u.password_hash) or not u.is_active:
        log_security(db, request, "user.login_failed", target=body.email.lower())
        db.commit()
        raise ApiError(401, "invalid_credentials", "invalid email or password")
    tok = new_session(db, u, request.headers.get("user-agent"))
    log_security(db, request, "user.login", actor=u.id)
    db.commit()
    _set_session_cookies(response, tok)
    return {"user": user_out(u), "token": tok}


@router.post("/auth/logout", tags=["auth"])
def logout(request: Request, response: Response, db: Session = Depends(get_db),
           p: Principal = Depends(current_principal)):
    tok = request.cookies.get(SESSION_COOKIE) or (request.headers.get("authorization", "")[7:])
    st = db.scalar(select(m.SessionToken).where(m.SessionToken.token_hash == token_hash(tok)))
    if st:
        st.revoked = True
    db.commit()
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me", tags=["auth"])
def me(db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    orgs = db.execute(select(m.Organization, m.OrgMembership.role).join(m.OrgMembership,
                      m.OrgMembership.org_id == m.Organization.id).where(m.OrgMembership.user_id == p.user.id)).all()
    return {"user": user_out(p.user), "via": p.via, "scopes": sorted(p.scopes),
            "organizations": [{"slug": o.slug, "name": o.name, "role": r} for o, r in orgs]}


@router.get("/auth/tokens", tags=["auth"])
def list_tokens(db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    ts = db.scalars(select(m.ApiToken).where(m.ApiToken.user_id == p.user.id).order_by(m.ApiToken.created_at.desc()))
    return [{"id": t.id, "name": t.name, "prefix": t.prefix, "scopes": t.scopes, "project_id": t.project_id,
             "created_at": t.created_at, "expires_at": t.expires_at, "last_used_at": t.last_used_at,
             "revoked": t.revoked_at is not None} for t in ts]


@router.post("/auth/tokens", status_code=201, tags=["auth"])
def create_token(body: TokenIn, request: Request, db: Session = Depends(get_db),
                 p: Principal = Depends(current_principal)):
    if p.via == "token":
        raise ApiError(403, "forbidden", "API tokens cannot mint other tokens")
    if body.project_id:
        proj = db.get(m.Project, body.project_id)
        if not proj or project_role(db, p.user, proj) is None:
            raise ApiError(404, "not_found", "project not found")
    t, raw = new_api_token(db, p.user, body.name, body.scopes, body.project_id, body.expires_days)
    log_security(db, request, "token.create", actor=p.user.id, target=t.prefix, details={"scopes": body.scopes})
    db.commit()
    return {"id": t.id, "token": raw, "prefix": t.prefix, "scopes": t.scopes,
            "note": "Store this token now; it cannot be shown again."}


@router.delete("/auth/tokens/{token_id}", tags=["auth"])
def revoke_token(token_id: str, request: Request, db: Session = Depends(get_db),
                 p: Principal = Depends(current_principal)):
    t = db.get(m.ApiToken, token_id)
    if not t or t.user_id != p.user.id:
        raise ApiError(404, "not_found", "token not found")
    t.revoked_at = utcnow()
    log_security(db, request, "token.revoke", actor=p.user.id, target=t.prefix)
    db.commit()
    return {"revoked": token_id}


# ----------------------------------------------------------------------------- organizations


@router.get("/organizations", tags=["organizations"])
def list_orgs(db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    rows = db.execute(select(m.Organization, m.OrgMembership.role).join(
        m.OrgMembership, m.OrgMembership.org_id == m.Organization.id).where(m.OrgMembership.user_id == p.user.id)).all()
    return [{"id": o.id, "slug": o.slug, "name": o.name, "role": r, "plan": o.plan} for o, r in rows]


@router.post("/organizations", status_code=201, tags=["organizations"])
def create_org(body: OrgIn, request: Request, db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    p.require_scope("admin")
    if not SLUG.match(body.slug):
        raise ApiError(422, "invalid_slug", "slug must be lowercase letters, digits and dashes")
    if db.scalar(select(m.Organization).where(m.Organization.slug == body.slug)):
        raise ApiError(409, "slug_taken", "organization slug already in use")
    o = m.Organization(slug=body.slug, name=body.name)
    db.add(o)
    db.flush()
    db.add(m.OrgMembership(org_id=o.id, user_id=p.user.id, role="owner"))
    log_security(db, request, "org.create", actor=p.user.id, org_id=o.id)
    db.commit()
    return {"id": o.id, "slug": o.slug, "name": o.name, "role": "owner"}


def _org_for(db: Session, slug: str, p: Principal, min_role: str = "viewer") -> tuple[m.Organization, str]:
    o = db.scalar(select(m.Organization).where(m.Organization.slug == slug))
    role = org_role(db, p.user, o.id) if o else None
    if not o or role is None:
        raise ApiError(404, "not_found", "organization not found")
    if ROLE_RANK[role] < ROLE_RANK[min_role]:
        raise ApiError(403, "forbidden", f"requires organization role {min_role}")
    return o, role


@router.get("/organizations/{org}/members", tags=["organizations"])
def org_members(org: str, db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    o, _ = _org_for(db, org, p)
    rows = db.execute(select(m.User, m.OrgMembership.role).join(m.OrgMembership, m.OrgMembership.user_id == m.User.id)
                      .where(m.OrgMembership.org_id == o.id)).all()
    return [{**user_out(u), "role": r} for u, r in rows]


@router.post("/organizations/{org}/members", status_code=201, tags=["organizations"])
def org_add_member(org: str, body: MemberIn, request: Request, db: Session = Depends(get_db),
                   p: Principal = Depends(current_principal)):
    o, my = _org_for(db, org, p, "admin")
    p.require_scope("admin")
    if body.role not in ROLE_RANK or (body.role == "owner" and my != "owner"):
        raise ApiError(422, "invalid_role", "invalid role")
    u = db.scalar(select(m.User).where(m.User.email == body.email.lower()))
    if u is None:
        return _invite(db, request, p, o, None, body)
    mem = db.scalar(select(m.OrgMembership).where(m.OrgMembership.org_id == o.id, m.OrgMembership.user_id == u.id))
    if mem:
        mem.role = body.role
    else:
        db.add(m.OrgMembership(org_id=o.id, user_id=u.id, role=body.role))
    log_security(db, request, "org.member_set", actor=p.user.id, org_id=o.id, target=u.id, details={"role": body.role})
    db.commit()
    return {"user": user_out(u), "role": body.role}


def _invite(db, request, p, o, project_id, body) -> dict:
    raw = secrets.token_urlsafe(24)
    db.add(m.Invitation(org_id=o.id, project_id=project_id, email=body.email.lower(), role=body.role,
                        token_hash=token_hash(raw), invited_by=p.user.id, expires_at=utcnow() + timedelta(days=14)))
    log_security(db, request, "invitation.create", actor=p.user.id, org_id=o.id, target=body.email.lower())
    db.commit()
    return {"invited": body.email.lower(), "role": body.role, "invitation_token": raw,
            "note": "Send this token to the invitee; they accept with POST /api/v1/invitations/accept"}


@router.post("/invitations/accept", tags=["organizations"])
def accept_invitation(token: str, request: Request, db: Session = Depends(get_db),
                      p: Principal = Depends(current_principal)):
    inv = db.scalar(select(m.Invitation).where(m.Invitation.token_hash == token_hash(token)))
    if not inv or inv.accepted_at or inv.expires_at.replace(tzinfo=None) < utcnow().replace(tzinfo=None):
        raise ApiError(404, "not_found", "invitation invalid or expired")
    if inv.email != p.user.email:
        raise ApiError(403, "forbidden", "invitation was issued to a different email")
    if inv.project_id:
        db.add(m.ProjectMembership(project_id=inv.project_id, user_id=p.user.id, role=inv.role))
        if not db.scalar(select(m.OrgMembership).where(m.OrgMembership.org_id == inv.org_id,
                                                       m.OrgMembership.user_id == p.user.id)):
            db.add(m.OrgMembership(org_id=inv.org_id, user_id=p.user.id, role="viewer"))
    else:
        db.add(m.OrgMembership(org_id=inv.org_id, user_id=p.user.id, role=inv.role))
    inv.accepted_at = utcnow()
    log_security(db, request, "invitation.accept", actor=p.user.id, org_id=inv.org_id)
    db.commit()
    return {"accepted": True}


# ----------------------------------------------------------------------------- projects


@router.get("/projects", tags=["projects"])
def list_projects(db: Session = Depends(get_db), p: Principal = Depends(current_principal)):
    out = []
    org_ids = set(db.scalars(select(m.OrgMembership.org_id).where(m.OrgMembership.user_id == p.user.id)))
    proj_ids = set(db.scalars(select(m.ProjectMembership.project_id).where(m.ProjectMembership.user_id == p.user.id)))
    q = select(m.Project).where((m.Project.org_id.in_(org_ids)) | (m.Project.id.in_(proj_ids)))
    for proj in db.scalars(q.order_by(m.Project.created_at)):
        role = project_role(db, p.user, proj)
        if role is None or (p.token_project and p.token_project != proj.id):
            continue
        out.append(project_out(proj, proj.org, role))
    return out


@router.post("/organizations/{org}/projects", status_code=201, tags=["projects"])
def create_project(org: str, body: ProjectIn, request: Request, db: Session = Depends(get_db),
                   p: Principal = Depends(current_principal), idempotency_key: str | None = Header(None)):
    o, role = _org_for(db, org, p, "researcher")
    p.require_scope("write")
    reqhash = hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()
    if idempotency_key:
        prev = db.scalar(select(m.IdempotencyKey).where(m.IdempotencyKey.user_id == p.user.id,
                                                        m.IdempotencyKey.key == idempotency_key))
        if prev:
            if prev.request_hash != reqhash:
                raise ApiError(422, "idempotency_mismatch", "Idempotency-Key reused with a different request")
            return prev.response
    if not SLUG.match(body.slug):
        raise ApiError(422, "invalid_slug", "slug must be lowercase letters, digits and dashes")
    if body.visibility not in ("private", "org"):
        raise ApiError(422, "invalid_visibility", "visibility must be private or org")
    if db.scalar(select(m.Project).where(m.Project.org_id == o.id, m.Project.slug == body.slug)):
        raise ApiError(409, "slug_taken", "a project with this slug already exists")
    proj = m.Project(org_id=o.id, slug=body.slug, name=body.name, description=body.description,
                     visibility=body.visibility, default_branch=body.default_branch,
                     settings={"ai": {"enabled": False, "allow_external": False, "provider": "none"}})
    db.add(proj)
    db.flush()
    db.add(m.ProjectMembership(project_id=proj.id, user_id=p.user.id, role="owner"))
    repo = m.Repository(project_id=proj.id, head_ref=f"refs/heads/{body.default_branch}")
    db.add(repo)
    log_security(db, request, "project.create", actor=p.user.id, project_id=proj.id, org_id=o.id)
    db.flush()
    out = json.loads(json.dumps(project_out(proj, o, "owner", repo), default=str))
    if idempotency_key:
        db.add(m.IdempotencyKey(user_id=p.user.id, key=idempotency_key, request_hash=reqhash, status_code=201,
                                response=out))
    db.commit()
    return out


@router.get("/projects/{org}/{project}", tags=["projects"])
def get_project(ctx: Ctx = Depends(read_ctx)):
    from sqlalchemy import func as f

    commits = ctx.db.scalar(select(f.count(m.Commit.id)).where(m.Commit.repo_id == ctx.repo.id))
    return {**project_out(ctx.project, ctx.project.org, ctx.role, ctx.repo), "commits": commits,
            "refs": ctx.refs(), "head_ref": ctx.repo.head_ref}


@router.patch("/projects/{org}/{project}", tags=["projects"])
def patch_project(body: ProjectPatch, ctx: Ctx = Depends(admin_ctx)):
    pr = ctx.project
    if body.version != pr.version:
        raise ApiError(409, "version_conflict", "project was modified concurrently; reload and retry",
                       {"current_version": pr.version})
    if body.name is not None:
        pr.name = body.name
    if body.description is not None:
        pr.description = body.description
    if body.visibility is not None:
        if body.visibility not in ("private", "org"):
            raise ApiError(422, "invalid_visibility", "visibility must be private or org")
        pr.visibility = body.visibility
    if body.default_branch is not None:
        pr.default_branch = body.default_branch
        ctx.repo.head_ref = f"refs/heads/{body.default_branch}"
    if body.settings is not None:
        new = dict(pr.settings or {})
        for k, v in body.settings.items():
            if k == "ai":
                ai = dict(new.get("ai") or {})
                v = dict(v)
                key = v.pop("api_key", None)
                if key:
                    from ..security import encrypt_secret

                    ai["api_key_encrypted"] = encrypt_secret(key)
                v.pop("api_key_encrypted", None)
                v.pop("has_api_key", None)
                ai.update(v)
                new["ai"] = ai
            else:
                new[k] = v
        pr.settings = new
    log_security(ctx.db, ctx.request, "project.update", actor=ctx.principal.user.id, project_id=pr.id,
                 details={"fields": [k for k, v in body.model_dump().items() if v is not None and k != "version"]})
    ctx.db.commit()
    return project_out(pr, pr.org, ctx.role, ctx.repo)


@router.delete("/projects/{org}/{project}", tags=["projects"])
def delete_project(confirm: str, ctx: Ctx = Depends(owner_ctx)):
    if confirm != f"{ctx.project.org.slug}/{ctx.project.slug}":
        raise ApiError(422, "confirmation_required", "pass ?confirm=<org>/<project> to delete permanently")
    import shutil

    from ..storage import repo_dir

    pid, rid = ctx.project.id, ctx.repo.id
    log_security(ctx.db, ctx.request, "project.delete", actor=ctx.principal.user.id, project_id=pid)
    ctx.db.delete(ctx.project)
    ctx.db.commit()
    shutil.rmtree(repo_dir(rid), ignore_errors=True)
    return {"deleted": pid}


@router.get("/projects/{org}/{project}/members", tags=["projects"])
def project_members(ctx: Ctx = Depends(read_ctx)):
    rows = ctx.db.execute(select(m.User, m.ProjectMembership.role).join(
        m.ProjectMembership, m.ProjectMembership.user_id == m.User.id).where(
        m.ProjectMembership.project_id == ctx.project.id)).all()
    return [{**user_out(u), "role": r} for u, r in rows]


@router.post("/projects/{org}/{project}/members", status_code=201, tags=["projects"])
def project_add_member(body: MemberIn, ctx: Ctx = Depends(admin_ctx)):
    if body.role not in ROLE_RANK or (body.role == "owner" and ctx.role != "owner"):
        raise ApiError(422, "invalid_role", "invalid role")
    u = ctx.db.scalar(select(m.User).where(m.User.email == body.email.lower()))
    if u is None:
        return _invite(ctx.db, ctx.request, ctx.principal, ctx.project.org, ctx.project.id, body)
    mem = ctx.db.scalar(select(m.ProjectMembership).where(m.ProjectMembership.project_id == ctx.project.id,
                                                          m.ProjectMembership.user_id == u.id))
    if mem:
        mem.role = body.role
    else:
        ctx.db.add(m.ProjectMembership(project_id=ctx.project.id, user_id=u.id, role=body.role))
    ctx.db.add(m.ActivityEvent(project_id=ctx.project.id, actor_id=ctx.principal.user.id, kind="member",
                               summary=f"{u.name} is now {body.role}"))
    log_security(ctx.db, ctx.request, "project.member_set", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=u.id, details={"role": body.role})
    ctx.db.commit()
    return {"user": user_out(u), "role": body.role}


@router.delete("/projects/{org}/{project}/members/{user_id}", tags=["projects"])
def project_remove_member(user_id: str, ctx: Ctx = Depends(admin_ctx)):
    mem = ctx.db.scalar(select(m.ProjectMembership).where(m.ProjectMembership.project_id == ctx.project.id,
                                                          m.ProjectMembership.user_id == user_id))
    if not mem:
        raise ApiError(404, "not_found", "member not found")
    if mem.role == "owner":
        owners = ctx.db.scalar(select(func.count(m.ProjectMembership.id)).where(
            m.ProjectMembership.project_id == ctx.project.id, m.ProjectMembership.role == "owner"))
        if owners <= 1:
            raise ApiError(409, "last_owner", "cannot remove the last owner")
    ctx.db.delete(mem)
    log_security(ctx.db, ctx.request, "project.member_remove", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=user_id)
    ctx.db.commit()
    return {"removed": user_id}


class ProtectionIn(BaseModel):
    pattern: str
    allow_force_push: bool = False
    allow_delete: bool = False
    min_role: str = "researcher"


@router.get("/projects/{org}/{project}/branch-protections", tags=["projects"])
def list_protections(ctx: Ctx = Depends(read_ctx)):
    return [{"id": b.id, "pattern": b.pattern, "allow_force_push": b.allow_force_push, "allow_delete": b.allow_delete,
             "min_role": b.min_role} for b in ctx.db.scalars(select(m.BranchProtection).where(
                 m.BranchProtection.repo_id == ctx.repo.id))]


@router.post("/projects/{org}/{project}/branch-protections", status_code=201, tags=["projects"])
def add_protection(body: ProtectionIn, ctx: Ctx = Depends(admin_ctx)):
    if body.min_role not in ROLE_RANK:
        raise ApiError(422, "invalid_role", "invalid role")
    bp = m.BranchProtection(repo_id=ctx.repo.id, **body.model_dump())
    ctx.db.add(bp)
    log_security(ctx.db, ctx.request, "branch.protect", actor=ctx.principal.user.id, project_id=ctx.project.id,
                 target=body.pattern)
    ctx.db.commit()
    return {"id": bp.id, **body.model_dump()}


@router.delete("/projects/{org}/{project}/branch-protections/{pid}", tags=["projects"])
def del_protection(pid: str, ctx: Ctx = Depends(admin_ctx)):
    bp = ctx.db.get(m.BranchProtection, pid)
    if not bp or bp.repo_id != ctx.repo.id:
        raise ApiError(404, "not_found", "protection not found")
    ctx.db.delete(bp)
    ctx.db.commit()
    return {"deleted": pid}


@router.get("/projects/{org}/{project}/activity", tags=["projects"])
def activity(limit: int = 50, before: int | None = None, ctx: Ctx = Depends(read_ctx)):
    q = select(m.ActivityEvent).where(m.ActivityEvent.project_id == ctx.project.id)
    if before:
        q = q.where(m.ActivityEvent.id < before)
    rows = list(ctx.db.scalars(q.order_by(m.ActivityEvent.id.desc()).limit(min(limit, 200) + 1)))
    names = {u.id: u.name for u in ctx.db.scalars(select(m.User).where(m.User.id.in_({r.actor_id for r in rows if r.actor_id})))}
    items = [{"id": r.id, "at": r.at, "kind": r.kind, "summary": r.summary, "actor": names.get(r.actor_id),
              "details": r.details} for r in rows]
    more = len(items) > limit
    return {"items": items[:limit], "next_cursor": items[limit - 1]["id"] if more else None}


@router.get("/projects/{org}/{project}/security-log", tags=["projects"])
def security_log(limit: int = 100, ctx: Ctx = Depends(admin_ctx)):
    rows = ctx.db.scalars(select(m.SecurityLog).where(m.SecurityLog.project_id == ctx.project.id)
                          .order_by(m.SecurityLog.id.desc()).limit(min(limit, 500)))
    return [{"at": r.at, "actor": r.actor_id, "action": r.action, "target": r.target, "ip": r.ip,
             "details": r.details} for r in rows]


@router.get("/projects/{org}/{project}/usage", tags=["usage"])
def usage(ctx: Ctx = Depends(read_ctx)):
    rows = ctx.db.execute(select(m.UsageRecord.metric, func.sum(m.UsageRecord.quantity)).where(
        m.UsageRecord.project_id == ctx.project.id).group_by(m.UsageRecord.metric)).all()
    return {"storage_bytes": ctx.repo.bytes_stored, "objects": ctx.repo.objects_stored,
            "totals": {k: v for k, v in rows}, "billing": "not enabled (usage is metered for information only)"}
