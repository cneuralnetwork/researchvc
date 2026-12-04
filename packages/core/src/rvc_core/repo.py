"""The local research repository."""

from __future__ import annotations

import getpass
import hashlib
import os
import re
import secrets
import shutil
import stat as statmod
import subprocess
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import tomli_w

from . import branding
from .canonical import is_hash
from .errors import (
    DirtyWorkingTree,
    ImmutableError,
    InvalidRevision,
    NotARepository,
    NothingToCommit,
    ObjectNotFound,
    RefConflict,
    ValidationError,
)
from .graph import PROVENANCE_TYPES, Edge, Graph, Node, edge_key, split_edge_key
from .ignore import IgnoreMatcher
from .index import Index, IndexEntry
from .objects import (
    MODE_EXEC,
    MODE_FILE,
    Commit,
    ManifestEntry,
    manifest_payload,
    normalize_repo_path,
    parse_manifest,
    utcnow_iso,
    validate,
)
from .refs import RefStore, file_lock, validate_ref_name
from .store import ObjectStore

FORMAT_VERSION = 1
DEFAULT_LARGE_FILE_THRESHOLD = 512 * 1024 * 1024
ARTIFACT_ENTITY_TYPES = {"dataset", "model", "figure", "table", "manuscript", "code", "config", "preprocessing"}

DEFAULT_CONFIG: dict[str, Any] = {
    "core": {
        "format_version": FORMAT_VERSION,
        "large_file_threshold": DEFAULT_LARGE_FILE_THRESHOLD,
        "fsync": True,
    },
    "project": {"name": ""},
    "user": {},
    "ai": {"enabled": False, "allow_external": False, "provider": "none", "model": ""},
    "run": {"outputs": ["outputs/**", "results/**", "figures/**", "checkpoints/**", "*.metrics.json"],
            "capture_stdout": True},
}


def new_entity_id(entity_type: str, slug: str | None = None) -> str:
    if slug:
        s = re.sub(r"[^A-Za-z0-9._-]+", "-", slug).strip("-")[:48]
        if s:
            return f"{entity_type}:{s}"
    return f"{entity_type}:{secrets.token_hex(5)}"


def _deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


@dataclass
class FileStatus:
    staged_added: list[str] = field(default_factory=list)
    staged_modified: list[str] = field(default_factory=list)
    staged_deleted: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    deleted: list[str] = field(default_factory=list)
    untracked: list[str] = field(default_factory=list)
    research_added: list[str] = field(default_factory=list)
    research_modified: list[str] = field(default_factory=list)
    research_removed: list[str] = field(default_factory=list)
    edges_added: list[str] = field(default_factory=list)
    edges_removed: list[str] = field(default_factory=list)

    @property
    def has_staged(self) -> bool:
        return bool(self.staged_added or self.staged_modified or self.staged_deleted or self.research_added
                    or self.research_modified or self.research_removed or self.edges_added or self.edges_removed)

    @property
    def is_dirty(self) -> bool:
        return self.has_staged or bool(self.modified or self.deleted)

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items()}


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1024 * 1024):
            h.update(chunk)
    return h.hexdigest()


class Repository:
    """A ResearchVC repository rooted at ``worktree`` with metadata in ``worktree/.rvc``."""

    def __init__(self, worktree: Path):
        self.worktree = Path(worktree).resolve()
        self.dir = self.worktree / branding.REPO_DIR
        if not (self.dir / "HEAD").exists():
            raise NotARepository(f"not a {branding.PRODUCT_NAME} repository: {self.worktree}",
                                 hint=f"run `{branding.CLI_NAME} init`")
        self.config = self._load_config()
        fsync = bool(self.config["core"].get("fsync", True)) and not os.environ.get("RVC_NO_FSYNC")
        self.store = ObjectStore(self.dir / "objects", fsync=fsync)
        self.refs = RefStore(self.dir, fsync=fsync)
        self._index: Index | None = None

    # ================================================================ lifecycle
    @classmethod
    def init(cls, path: Path, project_name: str | None = None, initial_branch: str = "main") -> Repository:
        path = Path(path).resolve()
        d = path / branding.REPO_DIR
        if (d / "HEAD").exists():
            raise ValidationError(f"repository already exists at {path}")
        validate_ref_name(initial_branch)
        for sub in ("objects", "refs/heads", "refs/tags", "refs/remotes", "staging", "logs", "locks",
                    "cache", "runs"):
            (d / sub).mkdir(parents=True, exist_ok=True)
        cfg = _deep_merge(DEFAULT_CONFIG, {"project": {"name": project_name or path.name}})
        (d / "config.toml").write_text(tomli_w.dumps(cfg))
        (d / "HEAD").write_text(f"ref: refs/heads/{initial_branch}\n")
        ign = path / ".rvcignore"
        if not ign.exists():
            ign.write_text(branding.DEFAULT_RVCIGNORE)
        return cls(path)

    @classmethod
    def discover(cls, start: Path | None = None) -> Repository:
        env = os.environ.get("RVC_REPO")
        if env:
            return cls(Path(env))
        cur = Path(start or os.getcwd()).resolve()
        for p in [cur, *cur.parents]:
            if (p / branding.REPO_DIR / "HEAD").exists():
                return cls(p)
        raise NotARepository(f"not inside a {branding.PRODUCT_NAME} repository: {cur}",
                             hint=f"run `{branding.CLI_NAME} init` first")

    @property
    def index(self) -> Index:
        if self._index is None:
            self._index = Index(self.dir / "index.db")
        return self._index

    def close(self) -> None:
        if self._index:
            self._index.close()
            self._index = None

    def lock(self, name: str = "repo", timeout: float = 30.0):
        return file_lock(self.dir / "locks" / f"{name}.lock", timeout=timeout)

    # ================================================================ config
    def _load_config(self) -> dict:
        p = self.dir / "config.toml"
        try:
            data = tomllib.loads(p.read_text())
        except FileNotFoundError:
            data = {}
        cfg = _deep_merge(DEFAULT_CONFIG, data)
        fv = cfg["core"].get("format_version", 1)
        if fv > FORMAT_VERSION:
            raise ValidationError(f"repository format {fv} is newer than this {branding.CLI_NAME} supports "
                                  f"({FORMAT_VERSION}); upgrade {branding.CLI_NAME}")
        return cfg

    def save_config(self) -> None:
        p = self.dir / "config.toml"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(tomli_w.dumps(self.config))
        os.replace(tmp, p)

    def config_get(self, key: str) -> Any:
        cur: Any = self.config
        for part in key.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return None
            cur = cur[part]
        return cur

    def config_set(self, key: str, value: Any) -> None:
        parts = key.split(".")
        if len(parts) < 2:
            raise ValidationError("config keys look like section.name")
        cur = self.config
        for p in parts[:-1]:
            cur = cur.setdefault(p, {})
            if not isinstance(cur, dict):
                raise ValidationError(f"{key} is not a section")
        cur[parts[-1]] = value
        self.save_config()

    def config_unset(self, key: str) -> None:
        parts = key.split(".")
        cur = self.config
        for p in parts[:-1]:
            cur = cur.get(p, {})
        cur.pop(parts[-1], None)
        self.save_config()

    def author(self) -> dict:
        u = self.config.get("user", {})
        name = os.environ.get("RVC_AUTHOR_NAME") or u.get("name") or _git_config("user.name") or getpass.getuser()
        email = os.environ.get("RVC_AUTHOR_EMAIL") or u.get("email") or _git_config("user.email") or ""
        return {"name": name, "email": email}

    def now(self) -> str:
        """Timestamp for new objects. ``RVC_FIXED_TIME`` pins it (tests / reproducible seeds)."""
        return os.environ.get("RVC_FIXED_TIME") or utcnow_iso()

    # ================================================================ object helpers
    def put(self, obj_type: str, payload: dict) -> str:
        validate(obj_type, payload)
        return self.store.put_object(obj_type, payload)

    def get(self, oid: str, expected_type: str | None = None) -> dict:
        _, _, payload = self.store.get_object(oid, expected_type)
        if expected_type:
            validate(expected_type, payload)
        return payload

    def obj_type(self, oid: str) -> str:
        t, _, _ = self.store.get_object(oid)
        return t

    def read_commit(self, oid: str) -> Commit:
        return Commit.from_payload(self.get(oid, "commit"))

    def read_manifest(self, oid: str) -> dict[str, ManifestEntry]:
        return parse_manifest(self.get(oid, "manifest"))

    def commit_manifest(self, commit_id: str | None) -> dict[str, ManifestEntry]:
        if not commit_id:
            return {}
        return self.read_manifest(self.read_commit(commit_id).manifest)

    def commit_graph_ids(self, commit_id: str | None) -> tuple[dict[str, str], dict[str, str]]:
        if not commit_id:
            return {}, {}
        g = self.get(self.read_commit(commit_id).graph_snapshot, "graph")
        return dict(g["nodes"]), dict(g["edges"])

    # ================================================================ revisions
    def head(self) -> tuple[str | None, str | None]:
        return self.refs.head()

    def head_commit(self) -> str | None:
        return self.refs.head()[1]

    def current_branch(self) -> str | None:
        ref, _ = self.refs.head()
        return ref[len("refs/heads/"):] if ref and ref.startswith("refs/heads/") else None

    def resolve_ref_name(self, name: str) -> str | None:
        """Return the full ref for a short name (branch, tag, remote branch)."""
        if name.startswith("refs/"):
            return name if self.refs.read(name) else None
        for prefix in ("refs/heads/", "refs/tags/", "refs/remotes/", "refs/releases/"):
            full = prefix + name
            try:
                if self.refs.read(full):
                    return full
            except ValidationError:
                return None
        return None

    def peel_to_commit(self, oid: str) -> str:
        seen = 0
        while True:
            t = self.obj_type(oid)
            if t == "commit":
                return oid
            if t == "tag":
                oid = self.get(oid, "tag")["target"]
            elif t == "release":
                oid = self.get(oid, "release")["commit"]
            else:
                raise InvalidRevision(f"{oid} is a {t}, not a commit")
            seen += 1
            if seen > 16:
                raise InvalidRevision("tag chain too long")

    def resolve(self, rev: str) -> str:
        """Resolve a revision expression to a commit id.

        Grammar: ``<base>(~N|^N|^)*`` where base is ``HEAD``, a branch, tag, release,
        ``remote/branch``, full id, or an unambiguous id prefix (≥4 hex chars).
        """
        rev = rev.strip()
        m = re.match(r"^(.+?)((?:[~^]\d*)*)$", rev)
        if not m:
            raise InvalidRevision(f"bad revision {rev!r}")
        base, suffix = m.group(1), m.group(2)
        cid = self._resolve_base(base)
        for op, num in re.findall(r"([~^])(\d*)", suffix):
            n = int(num) if num else 1
            if op == "~":
                for _ in range(n):
                    ps = self.read_commit(cid).parents
                    if not ps:
                        raise InvalidRevision(f"{rev}: commit has no parent")
                    cid = ps[0]
            else:
                if n == 0:
                    continue
                ps = self.read_commit(cid).parents
                if len(ps) < n:
                    raise InvalidRevision(f"{rev}: commit has no parent #{n}")
                cid = ps[n - 1]
        return cid

    def _resolve_base(self, base: str) -> str:
        if base == "HEAD":
            h = self.head_commit()
            if not h:
                raise InvalidRevision("HEAD does not point to a commit yet")
            return h
        if base in ("MERGE_HEAD", "ORIG_HEAD"):
            p = self.dir / base
            if not p.exists():
                raise InvalidRevision(f"{base} not set")
            return p.read_text().strip()
        full = self.resolve_ref_name(base)
        if full:
            v = self.refs.read(full)
            assert v
            return self.peel_to_commit(v)
        if re.fullmatch(r"[0-9a-f]{4,64}", base):
            if is_hash(base) and self.store.has(base):
                return self.peel_to_commit(base)
            cands = self._prefix_lookup(base)
            if len(cands) == 1:
                return self.peel_to_commit(cands[0])
            if len(cands) > 1:
                raise InvalidRevision(f"ambiguous id prefix {base!r} ({len(cands)} matches)")
        raise InvalidRevision(f"unknown revision {base!r}")

    def _prefix_lookup(self, prefix: str) -> list[str]:
        d = self.store.root / prefix[:2]
        if not d.is_dir():
            return []
        rest = prefix[2:]
        return [prefix[:2] + f.name for f in d.iterdir() if f.name.startswith(rest)]

    def resolve_object(self, rev: str) -> str:
        """Like resolve() but returns non-commit objects for full ids / prefixes."""
        if re.fullmatch(r"[0-9a-f]{4,64}", rev):
            if is_hash(rev) and self.store.has(rev):
                return rev
            c = self._prefix_lookup(rev)
            if len(c) == 1:
                return c[0]
        return self.resolve(rev)

    # ================================================================ history
    def iter_ancestry(self, start: str | list[str], first_parent: bool = False, limit: int | None = None):
        """Yield commit ids reachable from ``start`` newest-first (by timestamp, then id)."""
        import heapq

        starts = [start] if isinstance(start, str) else list(start)
        heap: list[tuple[str, str]] = []
        seen: set[str] = set()

        def push(c: str) -> None:
            if c in seen:
                return
            seen.add(c)
            ts = self.read_commit(c).created_at
            # max-heap by timestamp: invert via negative sort key on a tuple
            heapq.heappush(heap, (_neg(ts), c))

        for s in starts:
            push(s)
        n = 0
        while heap:
            _, c = heapq.heappop(heap)
            yield c
            n += 1
            if limit is not None and n >= limit:
                return
            ps = self.read_commit(c).parents
            for p in ps[:1] if first_parent else ps:
                push(p)

    def is_ancestor(self, anc: str, desc: str) -> bool:
        if anc == desc:
            return True
        stack, seen = [desc], set()
        while stack:
            c = stack.pop()
            if c == anc:
                return True
            if c in seen:
                continue
            seen.add(c)
            stack.extend(self.read_commit(c).parents)
        return False

    def merge_base(self, a: str, b: str) -> str | None:
        """Best common ancestor (one that is not an ancestor of another common ancestor)."""
        def ancestors(x: str) -> set[str]:
            out, stack = set(), [x]
            while stack:
                c = stack.pop()
                if c in out:
                    continue
                out.add(c)
                stack.extend(self.read_commit(c).parents)
            return out

        common = ancestors(a) & ancestors(b)
        if not common:
            return None
        best = [c for c in common if not any(c != o and self.is_ancestor(c, o) for o in common)]
        best.sort(key=lambda c: (self.read_commit(c).created_at, c), reverse=True)
        return best[0]

    # ================================================================ working tree
    def ignore(self) -> IgnoreMatcher:
        return IgnoreMatcher(self.worktree)

    def rel(self, p: str | Path) -> str:
        ap = Path(p)
        if not ap.is_absolute():
            ap = Path(os.getcwd()) / ap
        ap = Path(os.path.abspath(ap))
        try:
            r = ap.relative_to(self.worktree).as_posix()
        except ValueError:
            raise ValidationError(f"{p} is outside the repository") from None
        if r == ".":
            return ""
        return normalize_repo_path(r)

    def abspath(self, rel: str) -> Path:
        rel = normalize_repo_path(rel)
        p = self.worktree / rel
        # Refuse to follow symlinked parents that leave the worktree.
        real = Path(os.path.realpath(p.parent))
        if not (real == self.worktree or real.is_relative_to(self.worktree)):
            raise ValidationError(f"path {rel} resolves outside the repository")
        return p

    def walk(self, rel_dir: str = "") -> list[str]:
        """List non-ignored regular files below ``rel_dir`` (repo-relative POSIX paths)."""
        ign = self.ignore()
        out: list[str] = []
        start = self.worktree / rel_dir if rel_dir else self.worktree
        if start.is_file():
            return [rel_dir] if not ign.is_ignored(rel_dir) else []
        stack = [start]
        while stack:
            d = stack.pop()
            try:
                it = os.scandir(d)
            except (FileNotFoundError, NotADirectoryError, PermissionError):
                continue
            with it:
                for ent in it:
                    rp = Path(ent.path).relative_to(self.worktree).as_posix()
                    if ent.is_symlink():
                        continue  # symlinks are not tracked (documented limitation)
                    if ent.is_dir(follow_symlinks=False):
                        if not ign.is_ignored(rp, is_dir=True):
                            stack.append(Path(ent.path))
                    elif ent.is_file(follow_symlinks=False) and not ign.is_ignored(rp):
                        out.append(rp)
        return sorted(out)

    def _entry_for(self, rel: str, st: os.stat_result, blob: str) -> IndexEntry:
        mode = MODE_EXEC if st.st_mode & statmod.S_IXUSR else MODE_FILE
        mtime = st.st_mtime_ns
        if abs(time.time_ns() - mtime) < 2_000_000_000:
            mtime = 0  # racy: force a re-hash next time (mtime granularity guard)
        return IndexEntry(rel, "file", blob, st.st_size, mode, None, None, mtime, st.st_ino)

    def add(self, paths: list[str], *, allow_large: bool = False, force: bool = False) -> dict:
        """Stage files. Returns {"added": [...], "skipped": [...]}."""
        threshold = int(self.config["core"].get("large_file_threshold", DEFAULT_LARGE_FILE_THRESHOLD))
        added, skipped, removed = [], [], []
        ign = self.ignore()
        targets: list[str] = []
        for p in paths:
            rel = self.rel(p)
            ap = self.worktree / rel if rel else self.worktree
            if ap.is_dir():
                targets.extend(self.walk(rel))
            elif ap.is_file():
                if ign.is_ignored(rel) and not force:
                    skipped.append({"path": rel, "reason": "ignored (use --force to add anyway)"})
                    continue
                targets.append(rel)
            elif self.index.get(rel):
                removed.append(rel)  # `add` of a deleted tracked file stages the deletion
            else:
                prefix = rel + "/" if rel else ""
                gone = [e.path for e in self.index.files() if e.path.startswith(prefix)]
                if gone:
                    removed.extend(gone)
                else:
                    raise ValidationError(f"pathspec {p!r} did not match any files")
        # directories: tracked files that vanished are staged as deletions too
        for p in paths:
            rel = self.rel(p)
            ap = self.worktree / rel if rel else self.worktree
            if ap.is_dir():
                prefix = rel + "/" if rel else ""
                for e in self.index.files():
                    if e.path.startswith(prefix) and not (self.worktree / e.path).exists():
                        removed.append(e.path)
        with self.lock("index"):
            for rel in targets:
                ap = self.worktree / rel
                st = ap.stat()
                if st.st_size > threshold and not allow_large:
                    skipped.append({"path": rel, "reason": f"larger than core.large_file_threshold "
                                    f"({st.st_size} > {threshold}); use --large or register as external"})
                    continue
                cur = self.index.get(rel)
                if cur and cur.kind == "file" and cur.mtime_ns and cur.mtime_ns == st.st_mtime_ns \
                        and cur.size == st.st_size and cur.ino == st.st_ino:
                    continue  # unchanged per stat cache
                blob, size = self.store.put_file(ap)
                if size != st.st_size:
                    st = ap.stat()
                self.index.upsert(self._entry_for(rel, st, blob))
                added.append(rel)
            for rel in sorted(set(removed)):
                self.index.remove(rel)
        return {"added": added, "skipped": skipped, "removed": sorted(set(removed))}

    def add_external(self, rel: str, uri: str, digest: str, size: int | None = None) -> None:
        """Track an artifact by immutable external reference (bytes are not stored)."""
        rel = normalize_repo_path(rel)
        if ":" not in digest or digest.split(":", 1)[1] == "":
            raise ValidationError("digest must be '<algo>:<value>' (e.g. sha256:..., hf-revision:...)")
        self.index.upsert(IndexEntry(rel, "external", None, size, MODE_FILE, uri, digest, 0, 0))

    def rm(self, paths: list[str], cached: bool = False, force: bool = False) -> list[str]:
        removed = []
        idx = self.index.file_map()
        head_m = self.commit_manifest(self.head_commit())
        for p in paths:
            rel = self.rel(p)
            prefix = rel + "/"
            matches = [x for x in idx if x == rel or x.startswith(prefix)]
            if not matches:
                raise ValidationError(f"pathspec {p!r} did not match any tracked files")
            for m in matches:
                ap = self.worktree / m
                e = idx[m]
                if not cached and ap.exists() and not force:
                    if e.kind == "file" and hash_file(ap) != e.blob:
                        raise DirtyWorkingTree(f"{m} has local modifications", hint="use --force or --cached")
                    h = head_m.get(m)
                    if h and h.blob != e.blob:
                        raise DirtyWorkingTree(f"{m} has staged changes", hint="use --force or --cached")
                self.index.remove(m)
                if not cached and ap.exists():
                    ap.unlink()
                removed.append(m)
        return removed

    # ================================================================ status
    def status(self, include_untracked: bool = True) -> FileStatus:
        st = FileStatus()
        head = self.head_commit()
        head_m = self.commit_manifest(head)
        idx = self.index.file_map()
        for p, e in idx.items():
            h = head_m.get(p)
            if h is None:
                st.staged_added.append(p)
            elif h.to_dict() != e.to_manifest().to_dict():
                st.staged_modified.append(p)
        st.staged_deleted = sorted(set(head_m) - set(idx))
        for p, e in idx.items():
            if e.kind != "file":
                continue
            ap = self.worktree / p
            try:
                s = ap.stat()
            except FileNotFoundError:
                st.deleted.append(p)
                continue
            if e.mtime_ns and s.st_mtime_ns == e.mtime_ns and s.st_size == e.size and s.st_ino == e.ino:
                continue
            if s.st_size != e.size or hash_file(ap) != e.blob:
                st.modified.append(p)
            else:
                # refresh stat cache so the next status is fast
                if abs(time.time_ns() - s.st_mtime_ns) >= 2_000_000_000:
                    self.index.update_stat(p, s.st_mtime_ns, s.st_ino)
        if include_untracked:
            st.untracked = [p for p in self.walk() if p not in idx]
        hn, he = self.commit_graph_ids(head)
        ents = {k: v[1] for k, v in self.index.entities().items()}
        for k, v in ents.items():
            if k not in hn:
                st.research_added.append(k)
            elif hn[k] != v:
                st.research_modified.append(k)
        st.research_removed = sorted(set(hn) - set(ents))
        edges = self.index.edges()
        st.edges_added = sorted(k for k, v in edges.items() if he.get(k) != v)
        st.edges_removed = sorted(set(he) - set(edges))
        return st

    # ================================================================ commit
    def build_graph_snapshot(self) -> str:
        nodes = {k: v[1] for k, v in self.index.entities().items()}
        edges = self.index.edges()
        return self.put("graph", {"nodes": nodes, "edges": edges})

    def build_manifest(self) -> str:
        entries = [e.to_manifest() for e in self.index.files()]
        return self.put("manifest", manifest_payload(entries))

    def detect_code_refs(self) -> list[dict]:
        out = []
        if (self.worktree / ".git").exists() and shutil.which("git"):
            sha = _git(self.worktree, "rev-parse", "HEAD")
            if sha and re.fullmatch(r"[0-9a-f]{40,64}", sha):
                dirty = bool(_git(self.worktree, "status", "--porcelain", "--untracked-files=no"))
                ref = {"repository": "worktree", "commit": sha, "dirty": dirty}
                remote = _git(self.worktree, "config", "--get", "remote.origin.url")
                if remote:
                    ref["remote"] = _strip_credentials(remote)
                out.append(ref)
        return out

    def commit(self, message: str, *, allow_empty: bool = False, author: dict | None = None,
               extra_parents: list[str] | None = None) -> str:
        if not message.strip():
            raise ValidationError("commit message must not be empty")
        with self.lock("commit"):
            ref, head = self.refs.head()
            merge_head = self._read_state("MERGE_HEAD")
            if merge_head and self._read_state("MERGE_CONFLICTS"):
                raise ValidationError("unresolved merge conflicts remain",
                                      hint="resolve them (rvc merge --status) and stage the results")
            st = self.status(include_untracked=False)
            parents = [head] if head else []
            if merge_head:
                parents.append(merge_head)
            for p in extra_parents or []:
                if p not in parents:
                    parents.append(p)
            if not st.has_staged and not allow_empty and not merge_head:
                raise NothingToCommit("nothing staged to commit", hint="use `rvc add` or record research objects")
            manifest = self.build_manifest()
            graph = self.build_graph_snapshot()
            pn, _ = self.commit_graph_ids(head)
            new_versions = {k: v for k, v in self.index.entities().items() if pn.get(k) != v[1]}
            experiment_refs = [v for (t, v) in new_versions.values() if t == "run"]
            artifact_versions = [v for (t, v) in new_versions.values() if t in ARTIFACT_ENTITY_TYPES]
            c = Commit(
                parents=parents, manifest=manifest, graph_snapshot=graph, author=author or self.author(),
                created_at=self.now(), message=message.strip() + "\n", code_refs=self.detect_code_refs(),
                artifact_versions=artifact_versions, experiment_refs=experiment_refs,
            )
            cid = self.put("commit", c.to_payload())
            first = message.strip().splitlines()[0]
            kind = "merge" if len(parents) > 1 else ("initial" if not parents else "commit")
            if ref:
                self.refs.update(ref, cid, expected_old=head, msg=f"{kind}: {first}")
                self.refs._append_log("HEAD", head, cid, f"{kind}: {first}")
            else:
                self.refs.set_head_detached(cid, msg=f"{kind}: {first}")
            self.index.set_meta("base_commit", cid)
            self._clear_merge_state()
            return cid

    # ================================================================ branches & tags
    def branches(self) -> list[tuple[str, str]]:
        return [(r[len("refs/heads/"):], v) for r, v in self.refs.list("refs/heads/")]

    def create_branch(self, name: str, start: str = "HEAD") -> str:
        validate_ref_name(name)
        cid = self.resolve(start)
        self.refs.update(f"refs/heads/{name}", cid, expected_old=None, msg=f"branch: created from {start}")
        return cid

    def delete_branch(self, name: str, force: bool = False) -> None:
        full = f"refs/heads/{name}"
        cur = self.refs.read(full)
        if not cur:
            raise InvalidRevision(f"branch {name!r} not found")
        if self.current_branch() == name:
            raise ValidationError(f"cannot delete the checked-out branch {name!r}")
        if not force:
            others = [v for n, v in self.branches() if n != name]
            others += [v for _, v in self.refs.list("refs/tags/")]
            peeled = [p for p in (self._peel_quiet(o) for o in others) if p]
            if not any(self.is_ancestor(cur, p) for p in peeled):
                raise ValidationError(f"branch {name!r} has commits not reachable from any other branch or tag",
                                      hint="use --force to delete anyway (commits stay recoverable via reflog until gc)")
        self.refs.update(full, None, expected_old=cur, msg="branch: deleted")

    def rename_branch(self, old: str, new: str) -> None:
        validate_ref_name(new)
        cur = self.refs.read(f"refs/heads/{old}")
        if not cur:
            raise InvalidRevision(f"branch {old!r} not found")
        self.refs.update(f"refs/heads/{new}", cur, expected_old=None, msg=f"branch: renamed from {old}")
        if self.current_branch() == old:
            self.refs.set_head_symbolic(f"refs/heads/{new}", msg=f"rename {old} -> {new}")
        self.refs.update(f"refs/heads/{old}", None, expected_old=cur, msg=f"branch: renamed to {new}")

    def _peel_quiet(self, oid: str) -> str | None:
        try:
            return self.peel_to_commit(oid)
        except Exception:
            return None

    def tags(self) -> list[tuple[str, str]]:
        return [(r[len("refs/tags/"):], v) for r, v in self.refs.list("refs/tags/")]

    def create_tag(self, name: str, rev: str = "HEAD", message: str | None = None) -> str:
        validate_ref_name(name)
        if self.refs.read(f"refs/tags/{name}"):
            raise ImmutableError(f"tag {name!r} already exists; tags are immutable")
        cid = self.resolve(rev)
        target = cid
        if message:
            target = self.put("tag", {"name": name, "target": cid, "target_type": "commit", "message": message,
                                      "created_at": self.now(), "author": self.author()})
        self.refs.update(f"refs/tags/{name}", target, expected_old=None, msg="tag: created")
        return target

    def delete_tag(self, name: str) -> None:
        cur = self.refs.read(f"refs/tags/{name}")
        if not cur:
            raise InvalidRevision(f"tag {name!r} not found")
        self.refs.update(f"refs/tags/{name}", None, expected_old=cur, msg="tag: deleted")

    # ================================================================ checkout
    def _check_clean(self, target_manifest: dict[str, ManifestEntry], force: bool) -> None:
        if force:
            return
        st = self.status(include_untracked=True)
        if st.is_dirty:
            changed = st.modified + st.deleted + st.staged_added + st.staged_modified + st.staged_deleted
            changed += st.research_added + st.research_modified + st.research_removed
            raise DirtyWorkingTree(
                "working tree has uncommitted changes", hint="commit them, or pass --force to discard",
                details={"paths": sorted(changed)[:50]},
            )
        clobber = [p for p in st.untracked if p in target_manifest]
        if clobber:
            raise DirtyWorkingTree("untracked files would be overwritten by checkout",
                                   hint="move them away or pass --force", details={"paths": clobber[:50]})

    def materialize(self, commit_id: str, *, force: bool = False, paths: list[str] | None = None) -> dict:
        """Make the working tree + index match ``commit_id``. Returns a report."""
        target = self.commit_manifest(commit_id)
        current = self.index.file_map()
        report: dict[str, list] = {"written": [], "removed": [], "missing": [], "external": []}
        if paths is None:
            self._check_clean(target, force)
        selected = None
        if paths is not None:
            selected = set()
            for p in paths:
                rel = self.rel(p)
                selected |= {x for x in set(target) | set(current) if x == rel or x.startswith(rel + "/")}
        with self.lock("index"):
            new_entries: dict[str, IndexEntry] = {} if selected is None else dict(current)
            for path, e in target.items():
                if selected is not None and path not in selected:
                    continue
                ap = self.abspath(path)
                if e.kind == "external":
                    report["external"].append({"path": path, "uri": e.uri, "digest": e.digest})
                    new_entries[path] = IndexEntry(path, "external", None, e.size, MODE_FILE, e.uri, e.digest, 0, 0)
                    continue
                cur = current.get(path)
                need = True
                if cur and cur.blob == e.blob and ap.exists() and not force:
                    s = ap.stat()
                    need = not (s.st_size == e.size and (s.st_mtime_ns == cur.mtime_ns or hash_file(ap) == e.blob))
                if need:
                    assert e.blob is not None
                    if not self.store.has(e.blob):
                        report["missing"].append(path)
                        continue
                    if ap.is_dir():
                        shutil.rmtree(ap)
                    self.store.checkout_to(e.blob, ap)
                    report["written"].append(path)
                os.chmod(ap, 0o755 if e.mode == MODE_EXEC else 0o644)
                new_entries[path] = self._entry_for(path, ap.stat(), e.blob)  # type: ignore[arg-type]
            for path in current:
                if path in target or (selected is not None and path not in selected):
                    continue
                ap = self.worktree / path
                if ap.exists():
                    ap.unlink()
                    _prune_dirs(ap.parent, self.worktree)
                report["removed"].append(path)
                new_entries.pop(path, None)
            if paths is None:
                nodes, edges = self.commit_graph_ids(commit_id)
                ents = {k: (self.get(v, "entity")["entity_type"], v) for k, v in nodes.items()}
                self.index.replace_all(list(new_entries.values()), ents, edges)
                self.index.set_meta("base_commit", commit_id)
            else:
                with self.index.tx() as c:
                    c.execute("DELETE FROM files")
                    for e2 in new_entries.values():
                        self.index.upsert(e2, c)
        return report

    def checkout(self, target: str, *, force: bool = False, detach: bool = False) -> dict:
        """Switch to a branch (attached) or any revision (detached)."""
        if self._read_state("MERGE_HEAD") and not force:
            raise DirtyWorkingTree("a merge is in progress", hint="finish it with commit or `rvc merge --abort`")
        full = None if detach else (f"refs/heads/{target}" if self.refs.read(f"refs/heads/{target}") else None)
        cid = self.resolve(target)
        report = self.materialize(cid, force=force)
        if full:
            self.refs.set_head_symbolic(full, msg=f"checkout: moving to {target}")
            report["branch"] = target
        else:
            self.refs.set_head_detached(cid, msg=f"checkout: detached at {target}")
            report["detached"] = cid
        report["commit"] = cid
        return report

    def switch_new(self, name: str, start: str = "HEAD") -> str:
        """Create a branch at ``start`` and switch to it (``switch -c``)."""
        head = self.head_commit()
        if head is None:
            # unborn branch: just repoint HEAD
            validate_ref_name(name)
            self.refs.set_head_symbolic(f"refs/heads/{name}", msg=f"switch: unborn {name}")
            return ""
        cid = self.create_branch(name, start)
        if cid != head:
            self.materialize(cid)
        self.refs.set_head_symbolic(f"refs/heads/{name}", msg=f"switch: created {name}")
        return cid

    def restore(self, paths: list[str], source: str = "HEAD", staged: bool = False) -> dict:
        """Restore paths from ``source`` into the working tree (and index unless staged-only)."""
        cid = self.resolve(source)
        if staged:
            target = self.commit_manifest(cid)
            with self.lock("index"):
                for p in paths:
                    rel = self.rel(p)
                    hits = [x for x in target if x == rel or x.startswith(rel + "/")]
                    cur = [x for x in self.index.file_map() if x == rel or x.startswith(rel + "/")]
                    for x in cur:
                        if x not in target:
                            self.index.remove(x)
                    for x in hits:
                        e = target[x]
                        self.index.upsert(IndexEntry(x, e.kind, e.blob, e.size, e.mode, e.uri, e.digest, 0, 0))
            return {"unstaged": paths}
        return self.materialize(cid, paths=paths, force=True)

    # ================================================================ merge state
    def _read_state(self, name: str) -> str | None:
        p = self.dir / name
        return p.read_text().strip() if p.exists() else None

    def _write_state(self, name: str, value: str) -> None:
        (self.dir / name).write_text(value)

    def _clear_merge_state(self) -> None:
        for n in ("MERGE_HEAD", "MERGE_MSG", "MERGE_CONFLICTS", "ORIG_HEAD"):
            (self.dir / n).unlink(missing_ok=True)

    # ================================================================ research entities
    def entity_head(self, eid: str) -> dict | None:
        vid = self.index.entity_version(eid)
        return self.get(vid, "entity") if vid else None

    def stage_entity(self, entity_type: str, data: dict, entity_id: str | None = None,
                     slug: str | None = None) -> tuple[str, str]:
        """Create a new immutable entity version and stage it. Returns (entity_id, version_id)."""
        eid = entity_id or new_entity_id(entity_type, slug)
        if entity_id is None and slug and self.index.entity_version(eid):
            eid = new_entity_id(entity_type)  # slug collision → random id
        prev_vid = self.index.entity_version(eid)
        prev = self.get(prev_vid, "entity") if prev_vid else None
        if prev and prev["entity_type"] != entity_type:
            raise ValidationError(f"{eid} is a {prev['entity_type']}, not a {entity_type}")
        if prev and prev["data"] == data:
            return eid, prev_vid  # type: ignore[return-value]
        payload = {
            "entity_id": eid, "entity_type": entity_type, "version": (prev["version"] + 1) if prev else 1,
            "previous": prev_vid, "created_at": self.now(), "author": self.author(), "data": data,
        }
        vid = self.put("entity", payload)
        self.index.set_entity(eid, entity_type, vid)
        return eid, vid

    def update_entity(self, eid: str, **changes: Any) -> str:
        cur = self.entity_head(eid)
        if not cur:
            raise ObjectNotFound(f"entity {eid} not found in the current research state")
        data = dict(cur["data"])
        data.update(changes)
        _, vid = self.stage_entity(cur["entity_type"], data, entity_id=eid)
        return vid

    def remove_entity(self, eid: str) -> None:
        """Remove an entity from the *current* state (history keeps every version)."""
        if not self.index.entity_version(eid):
            raise ObjectNotFound(f"entity {eid} not in current state")
        with self.index.tx() as c:
            self.index.remove_entity(eid, c)
            for k in list(self.index.edges()):
                _, s, t = split_edge_key(k)
                if s == eid or t == eid:
                    self.index.remove_edge(k, c)

    def stage_edge(self, edge_type: str, source: str, target: str, *, origin: str = "declared",
                   evidence: list | None = None, review_status: str | None = None,
                   confidence: float | None = None, model: str | None = None, prompt_version: str | None = None,
                   note: str = "", created_by: str | None = None, pin_versions: bool = True) -> str:
        sv = self.index.entity_version(source)
        tv = self.index.entity_version(target)
        if not sv:
            raise ObjectNotFound(f"source entity {source} is not in the current research state")
        if not tv:
            raise ObjectNotFound(f"target entity {target} is not in the current research state")
        if edge_type in PROVENANCE_TYPES and (review_status or "accepted") != "rejected":
            if self._provenance_reaches(target, source):
                raise ValidationError(f"{edge_type} {source} -> {target} would create a provenance cycle")
        payload = {
            "type": edge_type,
            "source": {"entity": source, "version": sv if pin_versions else None},
            "target": {"entity": target, "version": tv if pin_versions else None},
            "created_at": self.now(), "origin": origin,
            "created_by": created_by or (self.author()["email"] or self.author()["name"]),
            "evidence": evidence or [],
            "review_status": review_status or ("accepted" if origin != "inferred" else "proposed"),
            "confidence": confidence, "model": model, "prompt_version": prompt_version, "note": note,
        }
        eid = self.put("edge", payload)
        self.index.set_edge(edge_key(edge_type, source, target), eid)
        return eid

    def _provenance_reaches(self, start: str, goal: str) -> bool:
        """DFS over provenance edges using only index edge keys (no object loads)."""
        if start == goal:
            return True
        adj: dict[str, list[str]] = {}
        for k in self.index.edges():
            t, s_, d = split_edge_key(k)
            if t in PROVENANCE_TYPES:
                adj.setdefault(s_, []).append(d)
        stack, seen = [start], set()
        while stack:
            cur = stack.pop()
            if cur == goal:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            stack.extend(adj.get(cur, ()))
        return False

    def remove_edge(self, edge_type: str, source: str, target: str) -> None:
        k = edge_key(edge_type, source, target)
        if k not in self.index.edges():
            raise ObjectNotFound(f"edge {k} not in current state")
        self.index.remove_edge(k)

    def set_edge_review(self, key: str, status: str) -> str:
        edges = self.index.edges()
        if key not in edges:
            raise ObjectNotFound(f"edge {key} not found")
        p = dict(self.get(edges[key], "edge"))
        p["review_status"] = status
        p["created_at"] = self.now()
        p["note"] = (p.get("note") or "") + f" [review:{status} by {self.author()['name']}]"
        nid = self.put("edge", p)
        self.index.set_edge(key, nid)
        return nid

    def _graph_from_ids(self, nodes: dict[str, str], edges: dict[str, str]) -> Graph:
        g = Graph()
        for eid, vid in nodes.items():
            p = self.get(vid, "entity")
            g.add_node(Node(eid, p["entity_type"], vid, p))
        for k, oid in edges.items():
            p = self.get(oid, "edge")
            g.add_edge(Edge(k, oid, p["type"], p["source"]["entity"], p["target"]["entity"],
                            p["source"]["version"], p["target"]["version"], p))
        return g

    def load_index_graph(self) -> Graph:
        return self._graph_from_ids({k: v[1] for k, v in self.index.entities().items()}, self.index.edges())

    def load_commit_graph(self, commit_id: str | None) -> Graph:
        n, e = self.commit_graph_ids(commit_id)
        return self._graph_from_ids(n, e)

    def load_graph(self, rev: str | None = None) -> Graph:
        """``None`` → staged (working) research state; otherwise the committed snapshot."""
        return self.load_index_graph() if rev is None else self.load_commit_graph(self.resolve(rev))

    def entity_history(self, eid: str, rev: str | None = None) -> list[dict]:
        """All versions of an entity reachable through its ``previous`` chain."""
        vid = self.index.entity_version(eid) if rev is None else self.commit_graph_ids(self.resolve(rev))[0].get(eid)
        out = []
        while vid:
            p = self.get(vid, "entity")
            out.append({"version_id": vid, **p})
            vid = p["previous"]
        return out

    def find_entities(self, entity_type: str | None = None, rev: str | None = None) -> list[Node]:
        g = self.load_graph(rev)
        return sorted((n for n in g.nodes.values() if entity_type is None or n.type == entity_type),
                      key=lambda n: (n.payload["created_at"], n.id))

    def resolve_entity(self, ref: str, entity_type: str | None = None) -> str:
        """Resolve a user-supplied entity reference: full id, bare suffix, or unique prefix."""
        ents = self.index.entities()
        if ref in ents:
            return ref
        cands = [k for k, (t, _) in ents.items()
                 if (entity_type is None or t == entity_type)
                 and (k.split(":", 1)[1] == ref or k.split(":", 1)[1].startswith(ref) or k.startswith(ref))]
        if len(cands) == 1:
            return cands[0]
        if not cands:
            raise ObjectNotFound(f"no {entity_type or 'entity'} matches {ref!r}")
        raise ValidationError(f"{ref!r} is ambiguous: {', '.join(sorted(cands)[:5])}")

    # ================================================================ misc
    def ensure_no_conflict(self, ref: str, expected: str | None) -> None:
        cur = self.refs.read(ref)
        if cur != expected:
            raise RefConflict(f"{ref} moved concurrently")


def _neg(ts: str) -> str:
    # Invert lexicographic order of an ISO timestamp so heapq pops newest first.
    return "".join(chr(0x10FFFF - ord(c)) for c in ts)


def _prune_dirs(d: Path, stop: Path) -> None:
    while d != stop and d.is_relative_to(stop):
        try:
            d.rmdir()
        except OSError:
            return
        d = d.parent


def _git(cwd: Path, *args: str) -> str | None:
    try:
        r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _git_config(key: str) -> str | None:
    if not shutil.which("git"):
        return None
    return _git(Path.cwd(), "config", "--get", key)


def _strip_credentials(url: str) -> str:
    return re.sub(r"//[^/@]+@", "//", url)
