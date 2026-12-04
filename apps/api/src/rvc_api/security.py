"""Authentication, authorization, secrets and rate limiting."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db, utcnow
from .errors import ApiError
from .models import (
    ROLES,
    ApiToken,
    OrgMembership,
    Project,
    ProjectMembership,
    SecurityLog,
    SessionToken,
    User,
)

_ph = PasswordHasher()
SESSION_COOKIE = "rvc_session"
CSRF_COOKIE = "rvc_csrf"


def hash_password(pw: str) -> str:
    if len(pw) < 10:
        raise ApiError(422, "weak_password", "password must be at least 10 characters")
    return _ph.hash(pw)


def verify_password(pw: str, h: str | None) -> bool:
    if not h:
        return False
    try:
        return _ph.verify(h, pw)
    except (VerifyMismatchError, InvalidHashError):
        return False


def token_hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def new_session(db: Session, user: User, user_agent: str | None = None) -> str:
    tok = "rvc_sess_" + secrets.token_urlsafe(32)
    db.add(SessionToken(user_id=user.id, token_hash=token_hash(tok), user_agent=(user_agent or "")[:300],
                        expires_at=utcnow() + timedelta(days=get_settings().session_days)))
    return tok


def new_api_token(db: Session, user: User, name: str, scopes: list[str], project_id: str | None,
                  expires_days: int | None) -> tuple[ApiToken, str]:
    bad = set(scopes) - {"read", "write", "admin"}
    if bad or not scopes:
        raise ApiError(422, "invalid_scope", "scopes must be a non-empty subset of read, write, admin")
    raw = "rvc_pat_" + secrets.token_urlsafe(32).replace("-", "a").replace("_", "b")
    t = ApiToken(user_id=user.id, name=name, prefix=raw[:12], token_hash=token_hash(raw), scopes=sorted(scopes),
                 project_id=project_id, expires_at=utcnow() + timedelta(days=expires_days) if expires_days else None)
    db.add(t)
    return t, raw


# ----------------------------------------------------------------------------- JWT (HS256, Supabase-compatible)


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_jwt(token: str) -> dict:
    s = get_settings()
    if not s.jwt_secret:
        raise ApiError(401, "unauthenticated", "JWT auth not configured")
    try:
        h, p, sig = token.split(".")
        header = json.loads(_b64d(h))
        payload = json.loads(_b64d(p))
    except (ValueError, json.JSONDecodeError):
        raise ApiError(401, "unauthenticated", "malformed token") from None
    if header.get("alg") != "HS256":
        raise ApiError(401, "unauthenticated", "unsupported JWT algorithm")
    good = hmac.new(s.jwt_secret.encode(), f"{h}.{p}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(good, _b64d(sig)):
        raise ApiError(401, "unauthenticated", "invalid token signature")
    now = time.time()
    if payload.get("exp") is None or payload["exp"] < now:
        raise ApiError(401, "unauthenticated", "token expired")
    if payload.get("nbf") and payload["nbf"] > now + 30:
        raise ApiError(401, "unauthenticated", "token not yet valid")
    if s.jwt_audience:
        aud = payload.get("aud")
        if aud != s.jwt_audience and not (isinstance(aud, list) and s.jwt_audience in aud):
            raise ApiError(401, "unauthenticated", "wrong token audience")
    if s.jwt_issuer and payload.get("iss") != s.jwt_issuer:
        raise ApiError(401, "unauthenticated", "wrong token issuer")
    return payload


# ----------------------------------------------------------------------------- principal


@dataclass
class Principal:
    user: User
    via: str  # session | cookie | token | jwt
    scopes: set[str] = field(default_factory=lambda: {"read", "write", "admin"})
    token_project: str | None = None

    def require_scope(self, scope: str) -> None:
        if scope not in self.scopes:
            raise ApiError(403, "insufficient_scope", f"token lacks the '{scope}' scope")


def _bearer(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    if h.lower().startswith("bearer "):
        return h[7:].strip()
    return None


def authenticate(request: Request, db: Session) -> Principal | None:
    s = get_settings()
    tok = _bearer(request)
    via = "bearer"
    if tok is None:
        tok = request.cookies.get(SESSION_COOKIE)
        via = "cookie"
        if tok and request.method not in ("GET", "HEAD", "OPTIONS"):
            # CSRF: double-submit token required for cookie-authenticated unsafe requests
            c = request.cookies.get(CSRF_COOKIE)
            hdr = request.headers.get("x-rvc-csrf")
            if not c or not hdr or not hmac.compare_digest(c, hdr):
                raise ApiError(403, "csrf_failed", "missing or invalid CSRF token")
    if not tok:
        return None
    if tok.startswith("rvc_sess_"):
        st = db.scalar(select(SessionToken).where(SessionToken.token_hash == token_hash(tok)))
        if not st or st.revoked or _aware(st.expires_at) < utcnow():
            raise ApiError(401, "unauthenticated", "session expired or revoked")
        user = db.get(User, st.user_id)
        if not user or not user.is_active:
            raise ApiError(401, "unauthenticated", "user disabled")
        return Principal(user, "cookie" if via == "cookie" else "session")
    if tok.startswith("rvc_pat_"):
        t = db.scalar(select(ApiToken).where(ApiToken.token_hash == token_hash(tok)))
        if not t or t.revoked_at or (t.expires_at and _aware(t.expires_at) < utcnow()):
            raise ApiError(401, "unauthenticated", "API token invalid, expired or revoked")
        user = db.get(User, t.user_id)
        if not user or not user.is_active:
            raise ApiError(401, "unauthenticated", "user disabled")
        t.last_used_at = utcnow()
        db.commit()
        return Principal(user, "token", set(t.scopes), t.project_id)
    if s.auth_mode in ("jwt", "both") and tok.count(".") == 2:
        claims = verify_jwt(tok)
        sub = claims.get("sub")
        if not sub:
            raise ApiError(401, "unauthenticated", "token has no subject")
        user = db.scalar(select(User).where(User.external_id == sub))
        if user is None:
            email = (claims.get("email") or f"{sub}@external.invalid").lower()
            if db.scalar(select(User).where(User.email == email)):
                raise ApiError(409, "account_conflict", "an account with this email already exists locally")
            user = User(email=email, name=claims.get("user_metadata", {}).get("full_name") or email.split("@")[0],
                        external_id=sub)
            db.add(user)
            db.commit()
        return Principal(user, "jwt")
    raise ApiError(401, "unauthenticated", "unrecognized credentials")


def _aware(dt):
    from datetime import UTC

    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def current_principal(request: Request, db: Session = Depends(get_db)) -> Principal:
    p = authenticate(request, db)
    if p is None:
        raise ApiError(401, "unauthenticated", "authentication required")
    request.state.user_id = p.user.id
    return p


def optional_principal(request: Request, db: Session = Depends(get_db)) -> Principal | None:
    return authenticate(request, db)


# ----------------------------------------------------------------------------- authorization

ROLE_RANK = {r: i for i, r in enumerate(ROLES)}
ACTION_MIN_ROLE = {"read": "viewer", "comment": "reviewer", "review": "reviewer", "write": "researcher",
                   "admin": "admin", "delete": "owner"}
ACTION_SCOPE = {"read": "read", "comment": "write", "review": "write", "write": "write", "admin": "admin",
                "delete": "admin"}


def project_role(db: Session, user: User, project: Project) -> str | None:
    """Effective role: max(project membership, org membership); org-visible projects grant viewer to org members."""
    if user.is_superuser:
        return "owner"
    roles = []
    pm = db.scalar(select(ProjectMembership).where(ProjectMembership.project_id == project.id,
                                                   ProjectMembership.user_id == user.id))
    if pm:
        roles.append(pm.role)
    om = db.scalar(select(OrgMembership).where(OrgMembership.org_id == project.org_id, OrgMembership.user_id == user.id))
    if om:
        if om.role in ("owner", "admin"):
            roles.append(om.role)
        elif project.visibility == "org":
            roles.append("viewer" if om.role == "viewer" else om.role)
    if not roles:
        return None
    return max(roles, key=lambda r: ROLE_RANK[r])


def authorize(db: Session, p: Principal, project: Project, action: str) -> str:
    """Raise 404 for projects the user cannot see (no existence leak), 403 for insufficient role."""
    if p.token_project and p.token_project != project.id:
        raise ApiError(404, "not_found", "project not found")
    role = project_role(db, p.user, project)
    if role is None:
        raise ApiError(404, "not_found", "project not found")
    p.require_scope(ACTION_SCOPE[action])
    if ROLE_RANK[role] < ROLE_RANK[ACTION_MIN_ROLE[action]]:
        raise ApiError(403, "forbidden", f"requires role {ACTION_MIN_ROLE[action]} (you are {role})")
    return role


def org_role(db: Session, user: User, org_id: str) -> str | None:
    if user.is_superuser:
        return "owner"
    om = db.scalar(select(OrgMembership).where(OrgMembership.org_id == org_id, OrgMembership.user_id == user.id))
    return om.role if om else None


def log_security(db: Session, request: Request | None, action: str, *, actor: str | None = None,
                 project_id: str | None = None, org_id: str | None = None, target: str | None = None,
                 details: dict | None = None) -> None:
    db.add(SecurityLog(actor_id=actor, project_id=project_id, org_id=org_id, action=action, target=target,
                       ip=(request.client.host if request and request.client else None),
                       request_id=getattr(request.state, "request_id", None) if request else None,
                       details=details or {}))


# ----------------------------------------------------------------------------- secrets at rest


def _key() -> bytes:
    return hashlib.sha256(("rvc-secrets:" + get_settings().secret_key).encode()).digest()


def encrypt_secret(plain: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    nonce = os.urandom(12)
    ct = AESGCM(_key()).encrypt(nonce, plain.encode(), b"rvc")
    return base64.b64encode(nonce + ct).decode()


def decrypt_secret(enc: str) -> str:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    raw = base64.b64decode(enc)
    return AESGCM(_key()).decrypt(raw[:12], raw[12:], b"rvc").decode()


# ----------------------------------------------------------------------------- rate limiting


class RateLimiter:
    """Fixed-window limiter. Uses Redis when configured, otherwise process-local memory."""

    def __init__(self):
        self._mem: dict[str, tuple[int, int]] = {}
        self._lock = threading.Lock()
        self._redis = None
        url = get_settings().redis_url
        if url:
            try:
                import redis

                self._redis = redis.Redis.from_url(url, socket_timeout=0.5)
                self._redis.ping()
            except Exception:  # noqa: BLE001 — degrade to memory if Redis is unreachable
                self._redis = None

    def hit(self, key: str, limit: int, window: int = 60) -> bool:
        bucket = int(time.time() // window)
        k = f"rl:{key}:{bucket}"
        if self._redis is not None:
            try:
                n = self._redis.incr(k)
                if n == 1:
                    self._redis.expire(k, window + 1)
                return n <= limit
            except Exception:  # noqa: BLE001,S110 — Redis outage degrades to the in-memory limiter
                pass
        with self._lock:
            b, n = self._mem.get(key, (bucket, 0))
            if b != bucket:
                b, n = bucket, 0
            n += 1
            self._mem[key] = (b, n)
            if len(self._mem) > 100_000:
                self._mem.clear()
            return n <= limit


_limiter: RateLimiter | None = None


def limiter() -> RateLimiter:
    global _limiter
    if _limiter is None:
        _limiter = RateLimiter()
    return _limiter


SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
