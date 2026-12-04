"""Integrity checking (fsck) and garbage collection."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from .canonical import parse_envelope
from .errors import CorruptObject, ObjectNotFound
from .objects import references, validate
from .repo import Repository


@dataclass
class FsckReport:
    checked: int = 0
    corrupt: list[str] = field(default_factory=list)
    missing: list[dict] = field(default_factory=list)
    invalid: list[dict] = field(default_factory=list)
    dangling_refs: list[str] = field(default_factory=list)
    unreachable: int = 0

    @property
    def ok(self) -> bool:
        return not (self.corrupt or self.missing or self.invalid or self.dangling_refs)

    def to_dict(self) -> dict:
        return {**self.__dict__, "ok": self.ok}


def root_ids(repo: Repository, include_reflogs: bool = True) -> set[str]:
    roots: set[str] = set()
    for _, v in repo.refs.list("refs/"):
        roots.add(v)
    _, h = repo.head()
    if h:
        roots.add(h)
    for name in ("MERGE_HEAD", "ORIG_HEAD"):
        state = repo._read_state(name)
        if state:
            roots.add(state)
    # staged state is reachable too
    for _, (_, vid) in repo.index.entities().items():
        roots.add(vid)
    for eid in repo.index.edges().values():
        roots.add(eid)
    for e in repo.index.files():
        if e.blob:
            roots.add(e.blob)
    if include_reflogs:
        logs = repo.dir / "logs"
        if logs.exists():
            for f in logs.rglob("*"):
                if f.is_file():
                    for line in f.read_text().splitlines():
                        try:
                            rec = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        for k in ("old", "new"):
                            v = rec.get(k)
                            if v and len(v) == 64 and repo.store.has(v):
                                roots.add(v)
    # local annotations / run buffers referencing objects
    ann = repo.dir / "annotations.jsonl"
    if ann.exists():
        for line in ann.read_text().splitlines():
            try:
                roots.add(json.loads(line)["id"])
            except (json.JSONDecodeError, KeyError):
                pass
    return roots


def reachable(repo: Repository, roots: set[str], report: FsckReport | None = None, verify: bool = False) -> set[str]:
    seen: set[str] = set()
    stack = list(roots)
    while stack:
        oid = stack.pop()
        if oid in seen:
            continue
        seen.add(oid)
        if not repo.store.has(oid):
            if report is not None:
                report.missing.append({"id": oid})
            continue
        try:
            data = repo.store.get_bytes(oid, verify=True)
        except CorruptObject:
            if report is not None:
                report.corrupt.append(oid)
            continue
        if report is not None:
            report.checked += 1
        if not data.startswith(b'{"payload":'):
            continue  # blob
        try:
            t, _, payload = parse_envelope(data)
        except ValueError:
            continue  # a blob that happens to start like JSON
        try:
            validate(t, payload)
        except Exception as e:  # noqa: BLE001
            if report is not None:
                report.invalid.append({"id": oid, "type": t, "error": str(e)})
            continue
        for r in references(t, payload):
            if r not in seen:
                stack.append(r)
    return seen


def fsck(repo: Repository, full: bool = False) -> FsckReport:
    rep = FsckReport()
    for ref, v in repo.refs.list("refs/"):
        if not repo.store.has(v):
            rep.dangling_refs.append(ref)
    reach = reachable(repo, root_ids(repo), rep)
    if full:
        for oid in repo.store.all_ids():
            if oid in reach:
                continue
            rep.unreachable += 1
            if not repo.store.verify(oid):
                rep.corrupt.append(oid)
    return rep


def gc(repo: Repository, grace_seconds: int = 14 * 24 * 3600, dry_run: bool = False,
       include_reflogs: bool = True) -> dict:
    """Delete unreachable objects older than the grace period, and stale temp files.

    Objects referenced from any ref, reflog entry, the index, or merge state are kept. The
    grace period protects objects written by concurrent operations that have not yet been
    referenced (e.g. a commit in progress).
    """
    with repo.lock("gc", timeout=5):
        keep = reachable(repo, root_ids(repo, include_reflogs=include_reflogs))
        now = time.time()
        deleted, kept_young, freed = [], 0, 0
        for oid in repo.store.all_ids():
            if oid in keep:
                continue
            p = repo.store.path_for(oid)
            try:
                st = p.stat()
            except FileNotFoundError:
                continue
            if now - st.st_mtime < grace_seconds:
                kept_young += 1
                continue
            deleted.append(oid)
            freed += st.st_size
            if not dry_run:
                repo.store.delete(oid)
        tmp_removed = 0
        if repo.store.tmp.exists():
            for f in repo.store.tmp.iterdir():
                if now - f.stat().st_mtime > 3600:
                    tmp_removed += 1
                    if not dry_run:
                        f.unlink(missing_ok=True)
        if not dry_run:
            for d in repo.store.root.iterdir():
                if d.is_dir() and len(d.name) == 2:
                    try:
                        d.rmdir()
                    except OSError:
                        pass
    return {"deleted": len(deleted), "bytes_freed": freed, "kept_recent_unreachable": kept_young,
            "temp_files_removed": tmp_removed, "dry_run": dry_run}


def object_closure(repo: Repository, roots: list[str], stop: set[str] | None = None) -> list[str]:
    """All objects reachable from ``roots`` excluding the closure of commits in ``stop``.

    Used by push: ``stop`` is the set of commits already known to be on the remote.
    """
    stop_set: set[str] = set()
    if stop:
        stop_set = reachable(repo, set(stop))
    seen: set[str] = set()
    order: list[str] = []
    stack = [r for r in roots if r not in stop_set]
    while stack:
        oid = stack.pop()
        if oid in seen or oid in stop_set:
            continue
        seen.add(oid)
        if not repo.store.has(oid):
            raise ObjectNotFound(f"object {oid} missing locally; run `rvc fsck`")
        order.append(oid)
        data = repo.store.get_bytes(oid, verify=False)
        if data.startswith(b'{"payload":'):
            try:
                t, _, payload = parse_envelope(data)
                stack.extend(references(t, payload))
            except ValueError:
                pass
    return order
