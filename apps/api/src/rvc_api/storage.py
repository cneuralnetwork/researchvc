"""Server-side object storage.

Each repository has its own namespace (``repos/<repo_id>``). Objects are deliberately *not*
deduplicated across repositories: a global store would let any user probe whether some
other tenant holds a given file by asking "do you have object X?" (a cross-tenant
existence side channel).

The local namespace is a bare ResearchVC repository so the exact same engine code
(rvc_core / rvc_intel) can read history server-side. With the S3 backend the local copy is
a write-through cache; S3 is authoritative for bytes.
"""

from __future__ import annotations

import hashlib
import hmac
import io
import threading
import time
from pathlib import Path

from rvc_core.repo import Repository as LocalRepo
from rvc_core.store import ObjectStore

from .config import get_settings


_s3_client = None
_s3_lock = threading.Lock()


def s3_client():
    """One shared, thread-safe boto3 client per process (created eagerly at app startup)."""
    global _s3_client
    with _s3_lock:
        if _s3_client is None:
            import boto3

            s = get_settings()
            _s3_client = boto3.client("s3", endpoint_url=s.s3_endpoint, aws_access_key_id=s.s3_access_key,
                                      aws_secret_access_key=s.s3_secret_key, region_name=s.s3_region)
        return _s3_client


def reset_s3_client() -> None:
    global _s3_client
    _s3_client = None


class S3Store(ObjectStore):
    def __init__(self, root: Path, repo_id: str):
        super().__init__(root, fsync=False)
        self.bucket = get_settings().s3_bucket
        self.prefix = f"repos/{repo_id}/objects/"
        self.s3 = s3_client()

    def _key(self, oid: str) -> str:
        return self.prefix + oid

    def _upload(self, oid: str) -> None:
        with open(self.path_for(oid), "rb") as f:
            self.s3.upload_fileobj(f, self.bucket, self._key(oid))

    def put_bytes(self, data: bytes) -> str:
        oid = super().put_bytes(data)
        self._upload(oid)
        return oid

    def put_stream(self, src, size_hint=None):
        oid, size = super().put_stream(src, size_hint)
        self._upload(oid)
        return oid, size

    def has(self, oid: str) -> bool:
        if super().has(oid):
            return True
        try:
            self.s3.head_object(Bucket=self.bucket, Key=self._key(oid))
        except Exception:  # noqa: BLE001
            return False
        p = self.path_for(oid)
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".dl")
        with open(tmp, "wb") as f:
            self.s3.download_fileobj(self.bucket, self._key(oid), f)
        tmp.replace(p)
        return True

    def open(self, oid: str):
        self.has(oid)
        return super().open(oid)

    def delete(self, oid: str) -> None:
        super().delete(oid)
        self.s3.delete_object(Bucket=self.bucket, Key=self._key(oid))

    def presign(self, oid: str, ttl: int) -> str:
        return self.s3.generate_presigned_url("get_object", Params={"Bucket": self.bucket, "Key": self._key(oid)},
                                              ExpiresIn=ttl)


def repo_dir(repo_id: str) -> Path:
    return Path(get_settings().storage_path) / "repos" / repo_id


def open_repo(repo_id: str) -> LocalRepo:
    d = repo_dir(repo_id)
    if not (d / ".rvc" / "HEAD").exists():
        LocalRepo.init(d, project_name=repo_id)
        (d / ".rvcignore").unlink(missing_ok=True)
        r = LocalRepo(d)
        r.config_set("core.fsync", True)
    r = LocalRepo(d)
    if get_settings().storage_backend == "s3":
        r.store = S3Store(r.dir / "objects", repo_id)
    return r


def sync_ref_files(repo: LocalRepo, refs: dict[str, str], head: str) -> None:
    """Mirror authoritative DB refs into the bare repo so names resolve in engine code."""
    existing = dict(repo.refs.list("refs/"))
    for name, target in refs.items():
        if existing.get(name) != target:
            repo.refs.update(name, target, msg="server mirror")
    for name in set(existing) - set(refs):
        repo.refs.update(name, None, msg="server mirror")
    if repo.refs.read("HEAD") != f"ref: {head}":
        (repo.dir / "HEAD").write_text(f"ref: {head}\n")


# ----------------------------------------------------------------------------- signed URLs


def sign(repo_id: str, oid: str, ttl: int | None = None) -> tuple[int, str]:
    s = get_settings()
    exp = int(time.time()) + (ttl or s.signed_url_ttl)
    msg = f"{repo_id}:{oid}:{exp}".encode()
    sig = hmac.new(s.secret_key.encode(), msg, hashlib.sha256).hexdigest()
    return exp, sig


def verify_signature(repo_id: str, oid: str, exp: int, sig: str) -> bool:
    if exp < time.time():
        return False
    msg = f"{repo_id}:{oid}:{exp}".encode()
    good = hmac.new(get_settings().secret_key.encode(), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(good, sig)


class BytesStream(io.RawIOBase):
    def __init__(self, data: bytes):
        self._b = io.BytesIO(data)

    def readable(self):
        return True

    def read(self, n=-1):
        return self._b.read(n)
