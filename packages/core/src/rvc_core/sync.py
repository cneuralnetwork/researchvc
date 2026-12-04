"""Synchronization protocol client (see docs/protocol/sync.md).

Design:

* Objects are immutable and content addressed, so transfers are idempotent and retryable.
* Objects are always written before references. An interrupted push/fetch leaves at most
  unreferenced objects behind (harmless, garbage-collectable); refs never point to
  incomplete history.
* Remote reference updates are compare-and-swap (``old`` must match) and the server
  verifies that the full closure of the new commit is present before accepting it.
* Large objects use resumable chunked uploads; small objects travel in packs.
"""

from __future__ import annotations

import hashlib
import io
import os
import struct
import tomllib
from collections.abc import Iterator
from pathlib import Path

import httpx
import tomli_w

from .canonical import is_hash, parse_envelope, sha256_hex
from .errors import CorruptObject, RemoteError, ValidationError
from .maintenance import object_closure
from .objects import validate
from .repo import Repository

PACK_MAGIC = b"RVCPACK1"
PROTOCOL_VERSION = 1
LARGE_OBJECT = 8 * 1024 * 1024
PACK_LIMIT = 32 * 1024 * 1024
CHUNK = 8 * 1024 * 1024
BATCH = 2000


# ----------------------------------------------------------------------------- pack format


def encode_pack(items: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    buf.write(PACK_MAGIC)
    for oid, data in items:
        buf.write(oid.encode("ascii"))
        buf.write(struct.pack(">Q", len(data)))
        buf.write(data)
    return buf.getvalue()


def decode_pack(data: bytes | io.BufferedIOBase, max_object: int = 1 << 34) -> Iterator[tuple[str, bytes]]:
    """Yield (id, bytes) after verifying each object's hash. Raises on any malformed input."""
    f = io.BytesIO(data) if isinstance(data, (bytes, bytearray)) else data
    if f.read(len(PACK_MAGIC)) != PACK_MAGIC:
        raise CorruptObject("not an rvc pack")
    while True:
        head = f.read(64)
        if not head:
            return
        if len(head) != 64:
            raise CorruptObject("truncated pack header")
        oid = head.decode("ascii", errors="replace")
        if not is_hash(oid):
            raise CorruptObject("invalid object id in pack")
        ln_b = f.read(8)
        if len(ln_b) != 8:
            raise CorruptObject("truncated pack length")
        (ln,) = struct.unpack(">Q", ln_b)
        if ln > max_object:
            raise CorruptObject("object too large for pack")
        body = f.read(ln)
        if len(body) != ln:
            raise CorruptObject("truncated pack body")
        if sha256_hex(body) != oid:
            raise CorruptObject(f"pack object {oid} failed integrity check")
        yield oid, body


def validate_object_bytes(data: bytes) -> str | None:
    """If ``data`` is a structured object, validate it and return its type; blobs → None."""
    if not data.startswith(b'{"payload":'):
        return None
    try:
        t, _, payload = parse_envelope(data)
    except ValueError:
        return None  # an arbitrary blob that merely looks like JSON
    validate(t, payload)
    return t


# ----------------------------------------------------------------------------- credentials


def credentials_path() -> Path:
    base = Path(os.environ.get("RVC_CONFIG_HOME") or Path.home() / ".config" / "rvc")
    return base / "credentials.toml"


def load_token(url: str) -> str | None:
    if os.environ.get("RVC_TOKEN"):
        return os.environ["RVC_TOKEN"]
    p = credentials_path()
    if not p.exists():
        return None
    host = httpx.URL(url).host
    data = tomllib.loads(p.read_text())
    return (data.get("hosts", {}).get(host) or {}).get("token")


def save_token(url: str, token: str) -> Path:
    p = credentials_path()
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    data = tomllib.loads(p.read_text()) if p.exists() else {}
    host = httpx.URL(url).host
    data.setdefault("hosts", {})[host] = {"token": token}
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(tomli_w.dumps(data))
    return p


# ----------------------------------------------------------------------------- client


class RemoteClient:
    def __init__(self, url: str, token: str | None = None, transport: httpx.BaseTransport | None = None,
                 timeout: float = 120.0):
        if not url.startswith(("http://", "https://")):
            raise ValidationError("remote URL must be http(s)://…/api/v1/sync/<org>/<project>")
        self.url = url.rstrip("/")
        tok = token or load_token(url)
        headers = {"User-Agent": "rvc/0.1", "X-RVC-Protocol": str(PROTOCOL_VERSION)}
        if tok:
            headers["Authorization"] = f"Bearer {tok}"
        self.http = httpx.Client(headers=headers, timeout=timeout, transport=transport, follow_redirects=False)

    def _req(self, method: str, path: str, *, retries: int = 3, **kw) -> httpx.Response:
        last: Exception | None = None
        for attempt in range(retries):
            try:
                r = self.http.request(method, self.url + path, **kw)
            except httpx.TransportError as e:
                last = e
                continue
            if r.status_code in (502, 503, 504) and attempt < retries - 1:
                continue
            if r.status_code >= 400:
                try:
                    body = r.json()
                    msg = body.get("message") or body.get("detail") or r.text
                except ValueError:
                    body, msg = {}, r.text
                code = body.get("error") if isinstance(body, dict) else None
                raise RemoteError(f"remote {method} {path} failed ({r.status_code}): {msg}",
                                  details={"status": r.status_code, "error": code})
            return r
        raise RemoteError(f"cannot reach remote {self.url}: {last}")

    def info(self) -> dict:
        return self._req("GET", "/info").json()

    def refs(self) -> dict:
        return self._req("GET", "/refs").json()

    def missing(self, ids: list[str]) -> list[str]:
        out: list[str] = []
        for i in range(0, len(ids), BATCH):
            out += self._req("POST", "/objects/missing", json={"ids": ids[i : i + BATCH]}).json()["missing"]
        return out

    def send_pack(self, items: list[tuple[str, bytes]]) -> dict:
        return self._req("POST", "/objects/pack", content=encode_pack(items),
                         headers={"Content-Type": "application/x-rvc-pack"}).json()

    def upload_large(self, repo: Repository, oid: str, progress=None) -> None:
        size = repo.store.size(oid)
        r = self._req("POST", "/uploads", json={"object_id": oid, "size": size}).json()
        if r.get("stored"):
            return
        uid, offset = r["upload_id"], r["offset"]
        with repo.store.open(oid) as fh:
            skipped = 0
            while skipped < offset:  # resume: skip bytes already accepted by the server
                chunk = fh.read(min(CHUNK, offset - skipped))
                if not chunk:
                    break
                skipped += len(chunk)
            while True:
                chunk = fh.read(CHUNK)
                if not chunk:
                    break
                resp = self._req("PUT", f"/uploads/{uid}", params={"offset": offset}, content=chunk,
                                 headers={"Content-Type": "application/octet-stream",
                                          "X-Chunk-SHA256": hashlib.sha256(chunk).hexdigest()}).json()
                offset = resp["offset"]
                if progress:
                    progress(oid, offset, size)
        self._req("POST", f"/uploads/{uid}/complete")

    def closure(self, wants: list[str], haves: list[str]) -> list[str]:
        return self._req("POST", "/closure", json={"wants": wants, "haves": haves}).json()["ids"]

    def fetch_pack(self, ids: list[str]) -> Iterator[tuple[str, bytes]]:
        r = self._req("POST", "/objects/fetch", json={"ids": ids})
        yield from decode_pack(r.content)

    def fetch_object(self, repo: Repository, oid: str) -> None:
        with self.http.stream("GET", f"{self.url}/objects/{oid}") as r:
            if r.status_code >= 400:
                raise RemoteError(f"could not download {oid}: HTTP {r.status_code}")
            oid2, _ = repo.store.put_stream(_IterReader(r.iter_bytes(1024 * 1024)), size_hint=None)  # type: ignore[arg-type]
        if oid2 != oid:
            repo.store.delete(oid2)
            raise CorruptObject(f"downloaded object {oid} failed integrity check")

    def update_refs(self, updates: list[dict]) -> dict:
        return self._req("POST", "/refs/update", json={"updates": updates}).json()


class _IterReader(io.RawIOBase):
    def __init__(self, it):
        self.it = it
        self.buf = b""

    def readable(self):
        return True

    def read(self, n=-1):
        while (n < 0 or len(self.buf) < n):
            try:
                self.buf += next(self.it)
            except StopIteration:
                break
        if n < 0:
            out, self.buf = self.buf, b""
        else:
            out, self.buf = self.buf[:n], self.buf[n:]
        return out


# ----------------------------------------------------------------------------- operations


def remote_url(repo: Repository, name: str) -> str:
    r = (repo.config.get("remote") or {}).get(name)
    if not r or not r.get("url"):
        raise ValidationError(f"no remote named {name!r}", hint=f"rvc remote add {name} <url>")
    return r["url"]


def client_for(repo: Repository, name: str, transport=None) -> RemoteClient:
    return RemoteClient(remote_url(repo, name), transport=transport)


def push(repo: Repository, remote: str = "origin", branches: list[str] | None = None, force: bool = False,
         tags: bool = True, transport=None, progress=None) -> dict:
    cl = client_for(repo, remote, transport)
    remote_refs = cl.refs()["refs"]
    local = dict(repo.refs.list("refs/heads/"))
    if branches:
        sel = {}
        for b in branches:
            full = b if b.startswith("refs/") else f"refs/heads/{b}"
            if full not in local:
                raise ValidationError(f"no local branch {b}")
            sel[full] = local[full]
        local = sel
    elif repo.current_branch():
        cur = f"refs/heads/{repo.current_branch()}"
        local = {cur: local[cur]} if cur in local else {}
    to_push = dict(local)
    if tags:
        to_push.update(dict(repo.refs.list("refs/tags/")))
        to_push.update(dict(repo.refs.list("refs/releases/")))
    updates, rejected = [], []
    known_remote = {v for v in remote_refs.values() if repo.store.has(v)}
    for ref, new in sorted(to_push.items()):
        old = remote_refs.get(ref)
        if old == new:
            continue
        if ref.startswith(("refs/tags/", "refs/releases/")) and old is not None:
            rejected.append({"ref": ref, "reason": "immutable ref already exists on remote"})
            continue
        if old and not force:
            if not repo.store.has(old) or not repo.is_ancestor(old, repo.peel_to_commit(new)):
                rejected.append({"ref": ref, "reason": "non-fast-forward (fetch and merge first, or --force)"})
                continue
        updates.append({"ref": ref, "old": old, "new": new, "force": force})
    if not updates:
        return {"pushed": [], "rejected": rejected, "objects_sent": 0, "bytes_sent": 0}
    ids = object_closure(repo, [u["new"] for u in updates], stop=known_remote)
    need = cl.missing(ids)
    sent_bytes = 0
    batch: list[tuple[str, bytes]] = []
    batch_size = 0
    for oid in need:
        p = repo.store.path_for(oid)
        if p.stat().st_size > LARGE_OBJECT:
            cl.upload_large(repo, oid, progress)
            sent_bytes += repo.store.size(oid)
            continue
        data = repo.store.get_bytes(oid)
        batch.append((oid, data))
        batch_size += len(data)
        if batch_size >= PACK_LIMIT:
            cl.send_pack(batch)
            sent_bytes += batch_size
            batch, batch_size = [], 0
    if batch:
        cl.send_pack(batch)
        sent_bytes += batch_size
    res = cl.update_refs(updates)
    for u in res.get("updated", []):
        if u["ref"].startswith("refs/heads/"):
            repo.refs.update(f"refs/remotes/{remote}/{u['ref'][len('refs/heads/'):]}", u["new"],
                             msg=f"push to {remote}")
    return {"pushed": res.get("updated", []), "rejected": rejected + res.get("rejected", []),
            "objects_sent": len(need), "bytes_sent": sent_bytes}


def fetch(repo: Repository, remote: str = "origin", transport=None) -> dict:
    cl = client_for(repo, remote, transport)
    info = cl.refs()
    remote_refs: dict[str, str] = info["refs"]
    wants = sorted({v for v in remote_refs.values() if not repo.store.has(v)})
    haves = sorted({v for _, v in repo.refs.list("refs/")})
    received = 0
    if wants:
        ids = cl.closure(wants, haves)
        need = [i for i in ids if not repo.store.has(i)]
        for i in range(0, len(need), 500):
            chunk = need[i : i + 500]
            got = set()
            for oid, data in cl.fetch_pack(chunk):
                validate_object_bytes(data)
                repo.store.put_bytes(data)
                got.add(oid)
                received += 1
            for oid in chunk:  # large objects are omitted from packs → stream individually
                if oid not in got and not repo.store.has(oid):
                    cl.fetch_object(repo, oid)
                    received += 1
    # verify closure before touching refs
    for v in remote_refs.values():
        object_closure(repo, [v])
    updated = []
    for ref, v in sorted(remote_refs.items()):
        if ref.startswith("refs/heads/"):
            local_ref = f"refs/remotes/{remote}/{ref[len('refs/heads/'):]}"
            if repo.refs.read(local_ref) != v:
                repo.refs.update(local_ref, v, msg=f"fetch from {remote}")
                updated.append(local_ref)
        elif ref.startswith(("refs/tags/", "refs/releases/")):
            cur = repo.refs.read(ref)
            if cur is None:
                repo.refs.update(ref, v, expected_old=None, msg=f"fetch from {remote}")
                updated.append(ref)
            elif cur != v:
                updated.append(f"{ref} (conflict: local differs, kept local)")
    return {"objects_received": received, "updated_refs": updated, "remote_head": info.get("head")}


def pull(repo: Repository, remote: str = "origin", branch: str | None = None, transport=None) -> dict:
    from .merge import Merger

    f = fetch(repo, remote, transport)
    b = branch or repo.current_branch()
    if not b:
        raise ValidationError("detached HEAD: specify a branch to pull")
    rt = f"refs/remotes/{remote}/{b}"
    if not repo.refs.read(rt):
        return {"fetch": f, "merge": "remote branch not found"}
    if repo.head_commit() is None:
        cid = repo.refs.read(rt)
        repo.materialize(cid)  # type: ignore[arg-type]
        repo.refs.update(f"refs/heads/{b}", cid, expected_old=None, msg="pull: initial")
        return {"fetch": f, "merge": {"status": "fast_forward", "commit": cid}}
    m = Merger(repo).merge(rt, message=f"Merge {remote}/{b}")
    return {"fetch": f, "merge": m.to_dict()}


def clone(url: str, dest: Path, token: str | None = None, transport=None) -> dict:
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise ValidationError(f"destination {dest} is not empty")
    dest.mkdir(parents=True, exist_ok=True)
    cl = RemoteClient(url, token=token, transport=transport)
    info = cl.refs()
    head = (info.get("head") or "refs/heads/main")
    repo = Repository.init(dest, project_name=dest.name, initial_branch=head.removeprefix("refs/heads/"))
    (dest / ".rvcignore").unlink(missing_ok=True)  # the tracked one arrives with checkout
    repo.config.setdefault("remote", {})["origin"] = {"url": url}
    repo.save_config()
    if token:
        save_token(url, token)
    f = fetch(repo, "origin", transport)
    b = head.removeprefix("refs/heads/")
    cid = repo.refs.read(f"refs/remotes/origin/{b}")
    if cid:
        repo.refs.update(f"refs/heads/{b}", cid, expected_old=None, msg=f"clone from {url}")
        repo.materialize(cid, force=True)
    return {"path": str(dest), "branch": b, "commit": cid, **f}
