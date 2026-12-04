"""Portable bundles: a tar archive of objects plus a refs manifest (offline export/import)."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from .canonical import is_hash, sha256_hex
from .errors import CorruptObject, ValidationError
from .maintenance import object_closure
from .repo import Repository
from .sync import validate_object_bytes

FORMAT = "rvc-bundle/1"


def export_bundle(repo: Repository, out: Path, rev: str = "HEAD", all_history: bool = True) -> dict:
    if all_history:
        refs = dict(repo.refs.list("refs/heads/")) | dict(repo.refs.list("refs/tags/")) | dict(repo.refs.list("refs/releases/"))
    else:
        refs = {"refs/heads/snapshot": repo.resolve(rev)}
    head = repo.current_branch()
    ids = object_closure(repo, list(refs.values()))
    total = 0
    with tarfile.open(out, "w") as tar:
        manifest = {"format": FORMAT, "refs": refs, "head": f"refs/heads/{head}" if head else None,
                    "project": repo.config.get("project", {}).get("name"), "objects": len(ids)}
        data = json.dumps(manifest, indent=1, sort_keys=True).encode()
        ti = tarfile.TarInfo("bundle.json")
        ti.size = len(data)
        tar.addfile(ti, io.BytesIO(data))
        for oid in ids:
            b = repo.store.get_bytes(oid)
            total += len(b)
            ti = tarfile.TarInfo(f"objects/{oid}")
            ti.size = len(b)
            tar.addfile(ti, io.BytesIO(b))
    return {"path": str(out), "objects": len(ids), "bytes": total, "refs": sorted(refs)}


def import_bundle(bundle: Path, dest: Path | None = None) -> dict:
    """Import safely: members are read as data only (never extracted to paths) and verified."""
    if dest is not None:
        dest.mkdir(parents=True, exist_ok=True)
        repo = Repository.init(dest)
        (dest / ".rvcignore").unlink(missing_ok=True)
    else:
        repo = Repository.discover()
    n = 0
    with tarfile.open(bundle, "r") as tar:
        mf = tar.extractfile("bundle.json")
        if mf is None:
            raise ValidationError("not a bundle (bundle.json missing)")
        manifest = json.loads(mf.read())
        if manifest.get("format") != FORMAT:
            raise ValidationError(f"unsupported bundle format {manifest.get('format')}")
        for m in tar.getmembers():
            if not m.isfile() or not m.name.startswith("objects/"):
                continue
            oid = m.name[len("objects/"):]
            if not is_hash(oid):
                raise CorruptObject(f"bad member name {m.name!r}")
            f = tar.extractfile(m)
            data = f.read() if f else b""
            if sha256_hex(data) != oid:
                raise CorruptObject(f"bundle object {oid} failed integrity check")
            validate_object_bytes(data)
            repo.store.put_bytes(data)
            n += 1
    refs = manifest["refs"]
    for v in refs.values():
        object_closure(repo, [v])  # raises if incomplete
    applied = []
    for ref, v in sorted(refs.items()):
        if dest is not None:
            repo.refs.update(ref, v, expected_old=None, msg="import bundle")
            applied.append(ref)
        elif ref.startswith("refs/heads/"):
            target = "refs/remotes/bundle/" + ref[len("refs/heads/"):]
            repo.refs.update(target, v, msg="import bundle")
            applied.append(target)
        elif repo.refs.read(ref) is None:
            repo.refs.update(ref, v, expected_old=None, msg="import bundle")
            applied.append(ref)
    if dest is not None:
        head = manifest.get("head") or next(iter(sorted(r for r in refs if r.startswith("refs/heads/"))), None)
        if head and head in refs:
            repo.refs.set_head_symbolic(head, msg="import bundle")
            repo.materialize(refs[head], force=True)
    return {"objects": n, "refs": applied, "path": str(repo.worktree)}
