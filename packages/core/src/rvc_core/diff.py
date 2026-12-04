"""Deterministic differences: manifests, text, structured data, graphs; and diff3 merging."""

from __future__ import annotations

import difflib
import json
from dataclasses import dataclass, field
from typing import Any

from .objects import ManifestEntry

TEXT_SNIFF = 8192


def is_probably_text(data: bytes) -> bool:
    head = data[:TEXT_SNIFF]
    if b"\x00" in head:
        return False
    try:
        head.decode("utf-8")
    except UnicodeDecodeError as e:
        # a multibyte char may be cut at the boundary
        return e.start >= len(head) - 4
    return True


@dataclass
class ManifestDiff:
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    mode_changed: list[str] = field(default_factory=list)
    renamed: list[tuple[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"added": self.added, "removed": self.removed, "modified": self.modified,
                "mode_changed": self.mode_changed, "renamed": [list(r) for r in self.renamed]}

    @property
    def empty(self) -> bool:
        return not (self.added or self.removed or self.modified or self.mode_changed or self.renamed)


def _ident(e: ManifestEntry) -> str | None:
    return e.blob if e.kind == "file" else e.digest


def diff_manifests(a: dict[str, ManifestEntry], b: dict[str, ManifestEntry], detect_renames: bool = True) -> ManifestDiff:
    d = ManifestDiff()
    for p in sorted(set(a) | set(b)):
        ea, eb = a.get(p), b.get(p)
        if ea is None:
            d.added.append(p)
        elif eb is None:
            d.removed.append(p)
        elif _ident(ea) != _ident(eb) or ea.kind != eb.kind:
            d.modified.append(p)
        elif ea.mode != eb.mode:
            d.mode_changed.append(p)
    if detect_renames:
        by_id: dict[str, list[str]] = {}
        for p in d.removed:
            i = _ident(a[p])
            if i:
                by_id.setdefault(i, []).append(p)
        still_added = []
        for p in d.added:
            i = _ident(b[p])
            if i and by_id.get(i):
                src = by_id[i].pop(0)
                d.renamed.append((src, p))
                d.removed.remove(src)
            else:
                still_added.append(p)
        d.added = still_added
    return d


def unified_text_diff(a: str, b: str, path_a: str, path_b: str, context: int = 3) -> str:
    return "".join(difflib.unified_diff(a.splitlines(keepends=True), b.splitlines(keepends=True),
                                        fromfile=f"a/{path_a}", tofile=f"b/{path_b}", n=context))


# --------------------------------------------------------------------------- structured diffs


def flatten(obj: Any, prefix: str = "") -> dict[str, Any]:
    out: dict[str, Any] = {}
    if isinstance(obj, dict):
        if not obj and prefix:
            out[prefix] = {}
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}.{k}" if prefix else str(k)))
    elif isinstance(obj, list) and obj and all(isinstance(x, dict) for x in obj):
        for i, v in enumerate(obj):
            out.update(flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def diff_structured(a: Any, b: Any) -> list[dict]:
    """Key-level diff of two JSON-like documents (configs, entity data)."""
    fa, fb = flatten(a), flatten(b)
    changes = []
    for k in sorted(set(fa) | set(fb)):
        if k not in fa:
            changes.append({"key": k, "change": "added", "new": fb[k]})
        elif k not in fb:
            changes.append({"key": k, "change": "removed", "old": fa[k]})
        elif fa[k] != fb[k]:
            c = {"key": k, "change": "modified", "old": fa[k], "new": fb[k]}
            if isinstance(fa[k], (int, float)) and isinstance(fb[k], (int, float)) and not isinstance(fa[k], bool):
                c["delta"] = fb[k] - fa[k]
            changes.append(c)
    return changes


def load_structured(path: str, data: bytes) -> Any | None:
    """Parse JSON/YAML/TOML config bytes if possible (YAML only if PyYAML is installed)."""
    text = data.decode("utf-8", errors="replace")
    low = path.lower()
    try:
        if low.endswith(".json"):
            return json.loads(text)
        if low.endswith(".toml"):
            import tomllib

            return tomllib.loads(text)
        if low.endswith((".yaml", ".yml")):
            try:
                import yaml  # type: ignore[import-untyped]
            except ImportError:
                return _mini_yaml(text)
            return yaml.safe_load(text)
    except Exception:
        return None
    return None


def _mini_yaml(text: str) -> dict | None:
    """Very small YAML subset (nested ``key: scalar`` mappings) used when PyYAML is absent."""
    root: dict = {}
    stack: list[tuple[int, dict]] = [(-1, root)]
    for raw in text.splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if ":" not in line or line.startswith("- "):
            return None
        k, _, v = line.partition(":")
        v = v.split(" #")[0].strip()
        while stack and indent <= stack[-1][0]:
            stack.pop()
        parent = stack[-1][1]
        if v == "":
            child: dict = {}
            parent[k.strip()] = child
            stack.append((indent, child))
        else:
            parent[k.strip()] = _scalar(v)
    return root


def _scalar(v: str) -> Any:
    if v in ("true", "True"):
        return True
    if v in ("false", "False"):
        return False
    if v in ("null", "~"):
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v.strip("'\"")


# --------------------------------------------------------------------------- diff3 merge


@dataclass
class Merge3Result:
    lines: list[str]
    conflicts: int


def merge3(base: list[str], ours: list[str], theirs: list[str], label_ours: str = "ours",
           label_theirs: str = "theirs", label_base: str = "base") -> Merge3Result:
    """Line-based three-way merge (diff3 algorithm over difflib matching blocks).

    Non-overlapping changes from both sides are combined; overlapping changes that differ
    produce conflict markers. Identical changes on both sides are taken once.
    """
    def matches(a: list[str], b: list[str]) -> dict[int, int]:
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        m = {}
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                m[blk.a + k] = blk.b + k
        return m

    mo, mt = matches(base, ours), matches(base, theirs)
    out: list[str] = []
    conflicts = 0
    i = j = k = 0  # cursors in base, ours, theirs
    nb, no, nt = len(base), len(ours), len(theirs)
    while True:
        # find next base line that is stable in both (and aligned in sequence)
        s = i
        while s < nb and not (s in mo and s in mt and mo[s] >= j and mt[s] >= k):
            s += 1
        if s == nb:
            oe, te = no, nt
        else:
            oe, te = mo[s], mt[s]
        if s == i and oe == j and te == k:
            if s == nb:
                break
            out.append(base[s])
            i, j, k = s + 1, oe + 1, te + 1
            continue
        b_chunk, o_chunk, t_chunk = base[i:s], ours[j:oe], theirs[k:te]
        if o_chunk == b_chunk:
            out.extend(t_chunk)
        elif t_chunk == b_chunk or o_chunk == t_chunk:
            out.extend(o_chunk)
        else:
            conflicts += 1
            out.append(f"<<<<<<< {label_ours}\n")
            out.extend(_ensure_nl(o_chunk))
            out.append(f"||||||| {label_base}\n")
            out.extend(_ensure_nl(b_chunk))
            out.append("=======\n")
            out.extend(_ensure_nl(t_chunk))
            out.append(f">>>>>>> {label_theirs}\n")
        if s == nb:
            break
        out.append(base[s])
        i, j, k = s + 1, oe + 1, te + 1
    return Merge3Result(out, conflicts)


def _ensure_nl(lines: list[str]) -> list[str]:
    if lines and not lines[-1].endswith("\n"):
        return [*lines[:-1], lines[-1] + "\n"]
    return lines
