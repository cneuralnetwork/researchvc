"""Dataset versioning: registration, profiling, and semantic dataset diffs.

Every registered dataset version stores:

* a file manifest (path, blob id = sha256, size, detected format, split)
* profile: record count, schema (field → observed JSON types), missing values, duplicate
  records, optional label distribution, key uniqueness
* a *record index* blob: one line per record ``<key>\t<content-hash>\t<split>`` sorted by
  key. ``content-hash`` excludes the key field so the same example under a new id is
  still recognised (used for diffs and train/test overlap detection).

Files are read in streaming fashion; only the record index (≈100 bytes/record) is held in
memory. Row order never defines identity when a key field is configured; without a key,
records are identified by content hash (so diffs report additions/removals only).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .canonical import canonical_bytes
from .errors import ValidationError
from .repo import Repository

TABULAR = {".csv": "csv", ".tsv": "tsv", ".jsonl": "jsonl", ".ndjson": "jsonl", ".json": "json",
           ".parquet": "parquet", ".txt": "text"}
MAX_LABEL_CLASSES = 200


def detect_format(path: str) -> str:
    for ext, f in TABULAR.items():
        if path.lower().endswith(ext):
            return f
    return "binary"


def _jtype(v: Any) -> str:
    if v is None or v == "":
        return "null"
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, int):
        return "integer"
    if isinstance(v, float):
        return "number"
    if isinstance(v, str):
        return "string"
    if isinstance(v, list):
        return "array"
    return "object"


def _coerce_csv(v: str) -> Any:
    if v == "":
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def iter_records(stream: io.BufferedIOBase, fmt: str) -> Iterator[dict]:
    if fmt in ("csv", "tsv"):
        text = io.TextIOWrapper(stream, encoding="utf-8", errors="replace", newline="")
        reader = csv.DictReader(text, delimiter="\t" if fmt == "tsv" else ",")
        for row in reader:
            yield {k: _coerce_csv(v) if isinstance(v, str) else v for k, v in row.items() if k is not None}
    elif fmt == "jsonl":
        text = io.TextIOWrapper(stream, encoding="utf-8", errors="replace")
        for line in text:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            yield obj if isinstance(obj, dict) else {"value": obj}
    elif fmt == "json":
        data = json.load(io.TextIOWrapper(stream, encoding="utf-8", errors="replace"))
        if isinstance(data, dict):
            for k in ("data", "records", "examples", "rows"):
                if isinstance(data.get(k), list):
                    data = data[k]
                    break
        if isinstance(data, list):
            for obj in data:
                yield obj if isinstance(obj, dict) else {"value": obj}
        else:
            yield data if isinstance(data, dict) else {"value": data}
    elif fmt == "text":
        text = io.TextIOWrapper(stream, encoding="utf-8", errors="replace")
        for i, line in enumerate(text):
            yield {"line": i, "text": line.rstrip("\n")}
    elif fmt == "parquet":
        try:
            import pyarrow.parquet as pq  # type: ignore[import-untyped]
        except ImportError as e:
            raise ValidationError("parquet profiling requires `pip install pyarrow`") from e
        pf = pq.ParquetFile(stream)
        for batch in pf.iter_batches(batch_size=8192):
            yield from batch.to_pylist()
    else:
        return


def record_hash(rec: dict, key: str | None) -> str:
    body = {k: v for k, v in rec.items() if k != key}
    try:
        b = canonical_bytes(body)
    except ValueError:
        b = json.dumps(body, sort_keys=True, default=str).encode()
    return hashlib.sha256(b).hexdigest()[:32]


class Profiler:
    def __init__(self, key: str | None, label: str | None):
        self.key, self.label = key, label
        self.records = 0
        self.schema: dict[str, set[str]] = {}
        self.missing: Counter = Counter()
        self.labels: Counter = Counter()
        self.hashes: Counter = Counter()
        self.keys: Counter = Counter()
        self.index: list[tuple[str, str, str]] = []
        self.numeric: dict[str, list[float]] = {}

    def add(self, rec: dict, split: str, ordinal: int) -> None:
        self.records += 1
        for k, v in rec.items():
            t = _jtype(v)
            self.schema.setdefault(k, set()).add(t)
            if t == "null":
                self.missing[k] += 1
            elif t in ("integer", "number"):
                s = self.numeric.setdefault(k, [0, 0.0, float("inf"), float("-inf")])
                s[0] += 1
                s[1] += float(v)
                s[2] = min(s[2], float(v))
                s[3] = max(s[3], float(v))
        h = record_hash(rec, self.key)
        self.hashes[h] += 1
        if self.label and self.label in rec and len(self.labels) < MAX_LABEL_CLASSES:
            self.labels[str(rec[self.label])] += 1
        k = str(rec.get(self.key)) if self.key and self.key in rec else f"#{split}:{ordinal}"
        if self.key:
            self.keys[k] += 1
        self.index.append((k, h, split))

    def result(self) -> dict:
        out: dict[str, Any] = {
            "records": self.records,
            "schema": {k: sorted(v) for k, v in sorted(self.schema.items())},
            "missing": dict(sorted(self.missing.items())),
            "duplicate_records": sum(c - 1 for c in self.hashes.values() if c > 1),
            "numeric": {k: {"count": s[0], "mean": round(s[1] / s[0], 6), "min": s[2], "max": s[3]}
                        for k, s in sorted(self.numeric.items()) if s[0]},
        }
        if self.label:
            out["label_field"] = self.label
            out["label_distribution"] = dict(sorted(self.labels.items()))
        if self.key:
            out["key"] = self.key
            out["duplicate_keys"] = sum(c - 1 for c in self.keys.values() if c > 1)
        return out


def _find_dataset(repo: Repository, name: str) -> str | None:
    for eid, (t, vid) in repo.index.entities().items():
        if t == "dataset" and repo.get(vid, "entity")["data"].get("name") == name:
            return eid
    return None


def register_dataset(repo: Repository, paths: list[str], *, name: str, key: str | None = None,
                     label: str | None = None, split: str | None = None, splits: dict[str, str] | None = None,
                     source: str | None = None, license: str | None = None, description: str = "",
                     derived_from: str | None = None, preprocessing: str | None = None,
                     allow_large: bool = False) -> tuple[str, str]:
    """Register a new version of dataset ``name`` from local files/directories.

    ``splits`` maps a path to a split name; otherwise ``split`` applies to all files, or the
    split is inferred from file names containing train/dev/validation/test.
    """
    rels: list[str] = []
    for p in paths:
        rel = repo.rel(p)
        ap = repo.worktree / rel
        if ap.is_dir():
            rels.extend(repo.walk(rel))
        elif ap.is_file():
            rels.append(rel)
        else:
            raise ValidationError(f"dataset path not found: {p}")
    if not rels:
        raise ValidationError("no dataset files found")
    added = repo.add(rels, allow_large=allow_large, force=True)
    if added["skipped"]:
        raise ValidationError("some dataset files were not tracked", details={"skipped": added["skipped"]})
    prof = Profiler(key, label)
    files = []
    split_counts: Counter = Counter()
    for rel in sorted(rels):
        e = repo.index.get(rel)
        assert e and e.blob
        fmt = detect_format(rel)
        sp = (splits or {}).get(rel) or split or _infer_split(rel)
        n_before = prof.records
        if fmt != "binary":
            try:
                with repo.store.open(e.blob) as fh:
                    for i, rec in enumerate(iter_records(fh, fmt)):  # type: ignore[arg-type]
                        prof.add(rec, sp, i)
            except (json.JSONDecodeError, UnicodeDecodeError, csv.Error) as ex:
                raise ValidationError(f"could not parse {rel} as {fmt}: {ex}") from ex
        n = prof.records - n_before
        split_counts[sp] += n
        files.append({"path": rel, "blob": e.blob, "size": e.size, "format": fmt, "split": sp,
                      "records": n if fmt != "binary" else None})
    profile = prof.result()
    lines = sorted(f"{k}\t{h}\t{s}" for k, h, s in prof.index)
    index_blob = repo.store.put_bytes(("\n".join(lines) + "\n").encode()) if lines else None
    eid = _find_dataset(repo, name)
    prev = repo.entity_head(eid) if eid else None
    version_number = (prev["data"].get("version_number", 0) + 1) if prev else 1
    data = {
        "name": name, "version_number": version_number, "version_label": f"v{version_number}",
        "description": description, "kind": "local", "files": files, "splits": dict(sorted(split_counts.items())),
        "source": source, "license": license, "record_index_blob": index_blob, **profile,
    }
    if prev and {k: v for k, v in prev["data"].items() if k not in ("version_number", "version_label")} == \
            {k: v for k, v in data.items() if k not in ("version_number", "version_label")}:
        return eid, repo.index.entity_version(eid)  # type: ignore[return-value]
    eid2, vid = repo.stage_entity("dataset", data, entity_id=eid, slug=None if eid else name)
    if derived_from:
        repo.stage_edge("DERIVED_FROM", eid2, derived_from)
    if preprocessing:
        repo.stage_edge("PRODUCED_BY", eid2, preprocessing)
    return eid2, repo.index.entity_version(eid2)  # type: ignore[return-value]


def register_external_dataset(repo: Repository, *, name: str, uri: str, revision: str | None = None,
                              digest: str | None = None, records: int | None = None, license: str | None = None,
                              description: str = "") -> tuple[str, str]:
    """Register a dataset by immutable external reference (e.g. a Hugging Face commit sha)."""
    immutable = bool(digest) or bool(revision and len(revision) >= 40 and all(c in "0123456789abcdef" for c in revision))
    limitations = [] if immutable else [
        "reference is mutable (no content digest or commit revision); exact data cannot be guaranteed"]
    eid = _find_dataset(repo, name)
    prev = repo.entity_head(eid) if eid else None
    vn = (prev["data"].get("version_number", 0) + 1) if prev else 1
    data = {"name": name, "version_number": vn, "version_label": f"v{vn}", "description": description,
            "kind": "external", "uri": uri, "revision": revision, "digest": digest, "immutable": immutable,
            "records": records, "license": license, "files": [], "limitations": limitations}
    eid2, vid = repo.stage_entity("dataset", data, entity_id=eid, slug=None if eid else name)
    return eid2, vid


def _infer_split(path: str) -> str:
    low = path.lower()
    for name in ("train", "validation", "valid", "dev", "test", "eval"):
        if name in Path(low).name or f"/{name}/" in f"/{low}":
            return {"valid": "validation"}.get(name, name)
    return "all"


def _load_index(repo: Repository, blob: str | None) -> dict[str, tuple[str, str]]:
    if not blob:
        return {}
    out = {}
    for line in repo.store.get_bytes(blob).decode().splitlines():
        if not line:
            continue
        k, h, s = line.split("\t")
        out[k] = (h, s)
    return out


def diff_dataset_versions(repo: Repository, old_vid: str, new_vid: str, sample: int = 10) -> dict:
    """Deterministic semantic diff between two dataset versions."""
    a = repo.get(old_vid, "entity")["data"]
    b = repo.get(new_vid, "entity")["data"]
    out: dict[str, Any] = {
        "dataset": b.get("name"), "from": a.get("version_label"), "to": b.get("version_label"),
        "records": {"old": a.get("records"), "new": b.get("records"),
                    "delta": (b.get("records") or 0) - (a.get("records") or 0)},
    }
    sa, sb = a.get("schema", {}), b.get("schema", {})
    out["schema"] = {
        "added_fields": sorted(set(sb) - set(sa)), "removed_fields": sorted(set(sa) - set(sb)),
        "type_changes": {k: {"old": sa[k], "new": sb[k]} for k in sorted(set(sa) & set(sb)) if sa[k] != sb[k]},
    }
    out["splits"] = {k: {"old": a.get("splits", {}).get(k), "new": b.get("splits", {}).get(k)}
                     for k in sorted(set(a.get("splits", {})) | set(b.get("splits", {})))
                     if a.get("splits", {}).get(k) != b.get("splits", {}).get(k)}
    la, lb = a.get("label_distribution"), b.get("label_distribution")
    if la is not None or lb is not None:
        la, lb = la or {}, lb or {}
        out["label_distribution"] = {k: {"old": la.get(k, 0), "new": lb.get(k, 0)} for k in sorted(set(la) | set(lb))
                                     if la.get(k, 0) != lb.get(k, 0)}
    out["missing"] = {k: {"old": a.get("missing", {}).get(k, 0), "new": b.get("missing", {}).get(k, 0)}
                      for k in sorted(set(a.get("missing", {})) | set(b.get("missing", {})))
                      if a.get("missing", {}).get(k, 0) != b.get("missing", {}).get(k, 0)}
    out["duplicates"] = {"old": a.get("duplicate_records"), "new": b.get("duplicate_records")}
    fa = {f["path"]: f["blob"] for f in a.get("files", [])}
    fb = {f["path"]: f["blob"] for f in b.get("files", [])}
    out["files"] = {"added": sorted(set(fb) - set(fa)), "removed": sorted(set(fa) - set(fb)),
                    "modified": sorted(p for p in set(fa) & set(fb) if fa[p] != fb[p])}
    ia, ib = _load_index(repo, a.get("record_index_blob")), _load_index(repo, b.get("record_index_blob"))
    keyed = bool(a.get("key")) and a.get("key") == b.get("key")
    if keyed:
        added = sorted(set(ib) - set(ia))
        removed = sorted(set(ia) - set(ib))
        modified = sorted(k for k in set(ia) & set(ib) if ia[k][0] != ib[k][0])
        moved = sorted(k for k in set(ia) & set(ib) if ia[k][1] != ib[k][1])
        out["by_key"] = {"key": a.get("key"), "added": len(added), "removed": len(removed), "modified": len(modified),
                         "split_changed": len(moved), "sample_added": added[:sample],
                         "sample_removed": removed[:sample], "sample_modified": modified[:sample]}
    else:
        ca = Counter(h for h, _ in ia.values())
        cb = Counter(h for h, _ in ib.values())
        out["by_content"] = {"added": sum((cb - ca).values()), "removed": sum((ca - cb).values()),
                             "note": "no shared key field configured; records compared by content hash only"}
    return out


def split_overlap(repo: Repository, vid: str) -> dict:
    """Records whose content appears in more than one split (potential train/test leakage)."""
    d = repo.get(vid, "entity")["data"]
    idx = _load_index(repo, d.get("record_index_blob"))
    by_hash: dict[str, set[str]] = {}
    for h, s in idx.values():
        by_hash.setdefault(h, set()).add(s)
    pairs: Counter = Counter()
    for splits in by_hash.values():
        if len(splits) > 1:
            pairs[" & ".join(sorted(splits))] += 1
    return {"dataset": d.get("name"), "version": d.get("version_label"), "overlaps": dict(pairs),
            "total_overlapping_contents": sum(pairs.values())}
