"""Deterministic three-way merge of research states.

Merges two commits against their merge base across three layers:

1. **Files** — identical-content short-circuits, line-based diff3 for text, key-level
   three-way merge for JSON configs, and typed conflicts for everything else.
2. **Research entities** — per-entity three-way merge. Runs (experiments) are append-only:
   a run present on either side survives the merge, so failed/negative results are never
   lost. Claims changed on both sides *always* conflict; other entity types are merged
   field-by-field when the changed fields do not overlap.
3. **Edges** — per-edge-key three-way merge.

No AI participates in deciding the merge result.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from .diff import is_probably_text, merge3
from .errors import DirtyWorkingTree, MergeConflict, ValidationError
from .graph import split_edge_key
from .index import IndexEntry
from .objects import MODE_FILE, ManifestEntry
from .repo import Repository

CONFIG_EXT = (".json", ".yaml", ".yml", ".toml", ".cfg", ".ini")


@dataclass
class Conflict:
    kind: str  # text | artifact | metadata | dataset_version | configuration | graph | claim | modify_delete
    target: str  # file path, entity id or edge key
    layer: str  # file | entity | edge
    base: str | None
    ours: str | None
    theirs: str | None
    detail: str = ""


@dataclass
class MergeResult:
    status: str  # up_to_date | fast_forward | merged | conflicts
    commit: str | None = None
    base: str | None = None
    conflicts: list[Conflict] = field(default_factory=list)
    auto_merged: list[str] = field(default_factory=list)
    preserved_runs: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def _ident(e: ManifestEntry | None) -> tuple | None:
    if e is None:
        return None
    return (e.kind, e.blob, e.digest, e.mode)


def _dataset_paths(repo: Repository, *commits: str | None) -> set[str]:
    out: set[str] = set()
    for c in commits:
        g = repo.load_commit_graph(c) if c else None
        if not g:
            continue
        for n in g.nodes.values():
            if n.type == "dataset":
                for f in n.data.get("files", []):
                    if isinstance(f, dict) and f.get("path"):
                        out.add(f["path"])
    return out


def _merge_json(base: object, ours: object, theirs: object) -> tuple[object, list[str]]:
    """Recursive key-level three-way merge. Returns (merged, conflicting key paths)."""
    if ours == theirs:
        return ours, []
    if ours == base:
        return theirs, []
    if theirs == base:
        return ours, []
    if isinstance(base, dict) and isinstance(ours, dict) and isinstance(theirs, dict):
        out: dict = {}
        conf: list[str] = []
        for k in sorted(set(base) | set(ours) | set(theirs)):
            miss = object()
            b, o, t = base.get(k, miss), ours.get(k, miss), theirs.get(k, miss)
            m, c = _merge_json(b, o, t)
            conf.extend(f"{k}.{x}" if x else k for x in c)
            if m is not miss:
                out[k] = m
        return out, conf
    return ours, [""]


class Merger:
    def __init__(self, repo: Repository):
        self.repo = repo

    def merge(self, other: str, message: str | None = None, no_ff: bool = False, no_commit: bool = False) -> MergeResult:
        r = self.repo
        if r._read_state("MERGE_HEAD"):
            raise ValidationError("a merge is already in progress", hint="commit, or run `rvc merge --abort`")
        ref, head = r.head()
        if not head:
            raise ValidationError("cannot merge into an empty branch")
        theirs = r.resolve(other)
        if r.is_ancestor(theirs, head):
            return MergeResult("up_to_date", commit=head)
        st = r.status(include_untracked=False)
        if st.is_dirty:
            raise DirtyWorkingTree("commit or discard local changes before merging")
        if r.is_ancestor(head, theirs) and not no_ff:
            r.materialize(theirs)
            if ref:
                r.refs.update(ref, theirs, expected_old=head, msg=f"merge {other}: fast-forward")
            else:
                r.refs.set_head_detached(theirs, msg=f"merge {other}: fast-forward")
            return MergeResult("fast_forward", commit=theirs)
        base = r.merge_base(head, theirs)
        res = MergeResult("merged", base=base)
        label_o = r.current_branch() or head[:12]
        files = self._merge_files(base, head, theirs, label_o, other, res)
        entities = self._merge_entities(base, head, theirs, res)
        edges = self._merge_edges(base, head, theirs, entities, res)

        # Write merged state into index (conflicted files are staged as "ours").
        with r.lock("index"):
            r.index.replace_all(files, {k: (t, v) for k, (t, v) in entities.items()}, edges)
        r._write_state("ORIG_HEAD", head)
        r._write_state("MERGE_HEAD", theirs)
        msg = message or f"Merge {other} into {label_o}"
        r._write_state("MERGE_MSG", msg)
        if res.conflicts:
            res.status = "conflicts"
            r._write_state("MERGE_CONFLICTS", json.dumps([asdict(c) for c in res.conflicts], indent=1))
            return res
        if no_commit:
            res.status = "staged"
            return res
        res.commit = r.commit(msg)
        return res

    # ------------------------------------------------------------------ files
    def _merge_files(self, base, head, theirs, label_o, label_t, res: MergeResult) -> list[IndexEntry]:
        r = self.repo
        mb, mo, mt = r.commit_manifest(base), r.commit_manifest(head), r.commit_manifest(theirs)
        dataset_paths = _dataset_paths(r, base, head, theirs)
        out: list[IndexEntry] = []
        for p in sorted(set(mb) | set(mo) | set(mt)):
            b, o, t = mb.get(p), mo.get(p), mt.get(p)
            ib, io, it = _ident(b), _ident(o), _ident(t)
            pick: ManifestEntry | None
            if io == it:
                pick = o
            elif io == ib:
                pick = t
                self._write(p, t)
            elif it == ib:
                pick = o
            else:
                pick = self._file_conflict(p, b, o, t, label_o, label_t, dataset_paths, res)
            if pick is not None:
                e = self._entry(p, pick)
                if any(c.target == p for c in res.conflicts):
                    e.mtime_ns = 0  # worktree holds conflict markers; never trust the stat cache
                out.append(e)
        return out

    def _entry(self, p: str, e: ManifestEntry) -> IndexEntry:
        ap = self.repo.worktree / p
        if e.kind == "file" and ap.exists():
            s = ap.stat()
            return self.repo._entry_for(p, s, e.blob)  # type: ignore[arg-type]
        return IndexEntry(p, e.kind, e.blob, e.size, e.mode, e.uri, e.digest, 0, 0)

    def _write(self, p: str, e: ManifestEntry | None) -> None:
        ap = self.repo.abspath(p)
        if e is None:
            ap.unlink(missing_ok=True)
        elif e.kind == "file":
            self.repo.store.checkout_to(e.blob, ap)  # type: ignore[arg-type]

    def _file_conflict(self, p, b, o, t, label_o, label_t, dataset_paths, res: MergeResult) -> ManifestEntry | None:
        r = self.repo
        bid = b.blob if b else None
        kind = "text"
        if p in dataset_paths:
            kind = "dataset_version"
        elif p.lower().endswith(CONFIG_EXT):
            kind = "configuration"
        if o is None or t is None:
            res.conflicts.append(Conflict("modify_delete", p, "file", bid, o.blob if o else None,
                                          t.blob if t else None, "deleted on one side, modified on the other"))
            if o is None and t is not None:
                self._write(p, t)  # leave the surviving version in the tree for inspection
                return t
            return o
        if o.kind != "file" or t.kind != "file":
            res.conflicts.append(Conflict("artifact", p, "file", bid, o.blob or o.digest, t.blob or t.digest,
                                          "external artifact reference changed on both sides"))
            return o
        ob, tb = r.store.get_bytes(o.blob), r.store.get_bytes(t.blob)  # type: ignore[arg-type]
        bb = r.store.get_bytes(b.blob) if b and b.kind == "file" else b""  # type: ignore[arg-type]
        if p.lower().endswith(".json") and kind != "dataset_version":
            try:
                jb = json.loads(bb or b"{}")
                jo, jt = json.loads(ob), json.loads(tb)
                merged, conf = _merge_json(jb, jo, jt)
                if not conf:
                    data = (json.dumps(merged, indent=2, sort_keys=True) + "\n").encode()
                    blob = r.store.put_bytes(data)
                    (r.worktree / p).write_bytes(data)
                    res.auto_merged.append(p)
                    return ManifestEntry(p, "file", blob, len(data), o.mode)
                res.conflicts.append(Conflict("configuration", p, "file", bid, o.blob, t.blob,
                                              "conflicting keys: " + ", ".join(conf)))
            except (json.JSONDecodeError, UnicodeDecodeError):
                pass
        if kind != "dataset_version" and is_probably_text(ob) and is_probably_text(tb) and is_probably_text(bb):
            m = merge3(bb.decode("utf-8", "replace").splitlines(keepends=True),
                       ob.decode("utf-8", "replace").splitlines(keepends=True),
                       tb.decode("utf-8", "replace").splitlines(keepends=True), label_o, label_t)
            data = "".join(m.lines).encode()
            (r.worktree / p).write_bytes(data)
            if m.conflicts == 0:
                blob = r.store.put_bytes(data)
                res.auto_merged.append(p)
                return ManifestEntry(p, "file", blob, len(data), o.mode)
            if not any(c.target == p for c in res.conflicts):
                res.conflicts.append(Conflict(kind, p, "file", bid, o.blob, t.blob, f"{m.conflicts} conflicting hunk(s)"))
            return o
        if not any(c.target == p for c in res.conflicts):
            res.conflicts.append(Conflict("artifact" if kind == "text" else kind, p, "file", bid, o.blob, t.blob,
                                          "binary or dataset content changed on both sides"))
        return o

    # ------------------------------------------------------------------ entities
    def _merge_entities(self, base, head, theirs, res: MergeResult) -> dict[str, tuple[str, str]]:
        r = self.repo
        nb, _ = r.commit_graph_ids(base)
        no, _ = r.commit_graph_ids(head)
        nt, _ = r.commit_graph_ids(theirs)
        out: dict[str, tuple[str, str]] = {}

        def etype(vid: str) -> str:
            return r.get(vid, "entity")["entity_type"]

        for eid in sorted(set(nb) | set(no) | set(nt)):
            b, o, t = nb.get(eid), no.get(eid), nt.get(eid)
            pick: str | None = None
            some = o or t or b
            et = etype(some)  # type: ignore[arg-type]
            if et == "run":
                # Append-only: keep any run that exists on either side.
                cand = [v for v in (o, t) if v]
                if not cand:
                    res.notes.append(f"run {eid} was removed on both sides")
                    continue
                if o and t and o != t:
                    pick = max(cand, key=lambda v: (r.get(v, "entity")["version"], v))
                else:
                    pick = cand[0]
                if (o is None) != (t is None) and b is not None:
                    res.notes.append(f"run {eid} was removed on one side; preserved (negative results are never dropped)")
                if o is None or t is None:
                    res.preserved_runs.append(eid)
                out[eid] = ("run", pick)
                continue
            if o == t:
                pick = o
            elif o == b:
                pick = t
            elif t == b:
                pick = o
            elif o is None or t is None:
                res.conflicts.append(Conflict("modify_delete", eid, "entity", b, o, t,
                                              f"{et} removed on one side and modified on the other"))
                pick = o or t
            else:
                pick = self._entity_conflict(eid, et, b, o, t, res)
            if pick:
                out[eid] = (et, pick)
        return out

    def _entity_conflict(self, eid, et, b, o, t, res: MergeResult) -> str:
        r = self.repo
        do = r.get(o, "entity")["data"]
        dt = r.get(t, "entity")["data"]
        db = r.get(b, "entity")["data"] if b else {}
        if et == "claim":
            res.conflicts.append(Conflict("claim", eid, "entity", b, o, t,
                                          "claim changed on both branches; scientific claims are never auto-resolved"))
            return o
        merged, conf = _merge_json(db, do, dt)
        if conf:
            kind = {"dataset": "dataset_version", "config": "configuration"}.get(et, "metadata")
            res.conflicts.append(Conflict(kind, eid, "entity", b, o, t, "conflicting fields: " + ", ".join(conf)))
            return o
        po = r.get(o, "entity")
        payload = {**po, "version": max(po["version"], r.get(t, "entity")["version"]) + 1, "previous": o,
                   "created_at": r.now(), "data": merged}
        vid = r.put("entity", payload)
        res.auto_merged.append(eid)
        return vid

    # ------------------------------------------------------------------ edges
    def _merge_edges(self, base, head, theirs, entities, res: MergeResult) -> dict[str, str]:
        r = self.repo
        _, eb = r.commit_graph_ids(base)
        _, eo = r.commit_graph_ids(head)
        _, et = r.commit_graph_ids(theirs)
        out: dict[str, str] = {}
        for k in sorted(set(eb) | set(eo) | set(et)):
            b, o, t = eb.get(k), eo.get(k), et.get(k)
            if o == t:
                pick = o
            elif o == b:
                pick = t
            elif t == b:
                pick = o
            else:
                res.conflicts.append(Conflict("graph", k, "edge", b, o, t, "relationship changed on both sides"))
                pick = o or t
            if not pick:
                continue
            _, s, d = split_edge_key(k)
            if s in entities and d in entities:
                out[k] = pick
        return out


# ---------------------------------------------------------------------- conflict state helpers


def load_conflicts(repo: Repository) -> list[dict]:
    raw = repo._read_state("MERGE_CONFLICTS")
    return json.loads(raw) if raw else []


def _save_conflicts(repo: Repository, conflicts: list[dict]) -> None:
    if conflicts:
        repo._write_state("MERGE_CONFLICTS", json.dumps(conflicts, indent=1))
    else:
        (repo.dir / "MERGE_CONFLICTS").unlink(missing_ok=True)


def resolve_conflict(repo: Repository, target: str, how: str) -> dict:
    """Resolve one conflict with ``ours`` / ``theirs`` / ``manual`` (use working-tree / staged state)."""
    conflicts = load_conflicts(repo)
    match = [c for c in conflicts if c["target"] == target]
    if not match:
        raise ValidationError(f"no unresolved conflict for {target!r}")
    c = match[0]
    if how not in ("ours", "theirs", "manual"):
        raise ValidationError("resolution must be ours, theirs or manual")
    if c["layer"] == "file":
        if how == "manual":
            data = (repo.worktree / target).read_bytes() if (repo.worktree / target).exists() else None
            if data is not None and b"<<<<<<< " in data and b"\n>>>>>>> " in data:
                raise MergeConflict(f"{target} still contains conflict markers")
            if data is None:
                repo.index.remove(target)
            else:
                repo.add([str(repo.worktree / target)], force=True)
        else:
            blob = c[how]
            if blob is None:
                (repo.worktree / target).unlink(missing_ok=True)
                repo.index.remove(target)
            else:
                ap = repo.abspath(target)
                repo.store.checkout_to(blob, ap)
                s = ap.stat()
                repo.index.upsert(IndexEntry(target, "file", blob, s.st_size, MODE_FILE, None, None, 0, s.st_ino))
    elif c["layer"] == "entity":
        if how in ("ours", "theirs"):
            vid = c[how]
            if vid is None:
                repo.remove_entity(target)
            else:
                et = repo.get(vid, "entity")["entity_type"]
                repo.index.set_entity(target, et, vid)
        # manual: the researcher already staged a new version (e.g. `rvc claim edit`)
    else:
        if how in ("ours", "theirs"):
            if c[how] is None:
                repo.index.remove_edge(target)
            else:
                repo.index.set_edge(target, c[how])
    conflicts = [x for x in conflicts if x["target"] != target]
    _save_conflicts(repo, conflicts)
    return {"resolved": target, "how": how, "remaining": len(conflicts)}


def mark_paths_resolved(repo: Repository, paths: list[str]) -> list[str]:
    """`rvc add` on a conflicted file resolves it if no conflict markers remain."""
    conflicts = load_conflicts(repo)
    if not conflicts:
        return []
    done = []
    for p in paths:
        for c in conflicts:
            if c["layer"] == "file" and c["target"] == p:
                data = (repo.worktree / p).read_bytes() if (repo.worktree / p).exists() else b""
                if not (b"<<<<<<< " in data and b"\n>>>>>>> " in data):
                    done.append(p)
    _save_conflicts(repo, [c for c in conflicts if c["target"] not in done])
    return done


def abort_merge(repo: Repository) -> None:
    orig = repo._read_state("ORIG_HEAD")
    if not repo._read_state("MERGE_HEAD") or not orig:
        raise ValidationError("no merge in progress")
    repo.materialize(orig, force=True)
    repo._clear_merge_state()
