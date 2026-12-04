"""Structured object schemas (version 1) and validation.

Object types: ``manifest``, ``commit``, ``entity``, ``edge``, ``graph``, ``tag``,
``release``, ``annotation``. Blobs are raw bytes and have no envelope.

Validation is strict on write *and* on read (via ``load``) so that malformed objects
received over the network are rejected before they can be referenced.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from .canonical import is_hash
from .errors import ValidationError

SCHEMA_VERSION = 1

OBJECT_TYPES = {"manifest", "commit", "entity", "edge", "graph", "tag", "release", "annotation"}


def utcnow_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$")


def check_ts(ts: Any, what: str) -> None:
    if not isinstance(ts, str) or not _TS_RE.match(ts):
        raise ValidationError(f"{what} must be a UTC ISO-8601 timestamp ending in Z, got {ts!r}")


def check_hash(h: Any, what: str) -> None:
    if not isinstance(h, str) or not is_hash(h):
        raise ValidationError(f"{what} must be a sha256 hex id, got {h!r}")


def normalize_repo_path(p: str) -> str:
    """Normalize a repository-relative POSIX path and reject traversal / absolute paths."""
    if not isinstance(p, str) or not p:
        raise ValidationError("empty path")
    if "\x00" in p or "\\" in p:
        raise ValidationError(f"invalid character in path {p!r}")
    if p.startswith("/") or re.match(r"^[A-Za-z]:", p):
        raise ValidationError(f"absolute path not allowed: {p!r}")
    n = posixpath.normpath(p)
    if n == "." or n.startswith("../") or n == ".." or "/../" in f"/{n}/":
        raise ValidationError(f"path escapes repository: {p!r}")
    parts = n.split("/")
    if parts[0] in (".rvc", ".git"):
        raise ValidationError(f"path inside reserved directory: {p!r}")
    return n


# --------------------------------------------------------------------------- manifest

MODE_FILE = "f"
MODE_EXEC = "x"


@dataclass(frozen=True)
class ManifestEntry:
    path: str
    kind: str  # "file" | "external"
    blob: str | None = None
    size: int | None = None
    mode: str = MODE_FILE
    uri: str | None = None  # external only
    digest: str | None = None  # external only: "<algo>:<value>" immutable reference

    def to_dict(self) -> dict:
        if self.kind == "file":
            return {"path": self.path, "kind": "file", "blob": self.blob, "size": self.size, "mode": self.mode}
        d: dict[str, Any] = {"path": self.path, "kind": "external", "uri": self.uri, "digest": self.digest}
        if self.size is not None:
            d["size"] = self.size
        return d

    @staticmethod
    def from_dict(d: dict) -> ManifestEntry:
        kind = d.get("kind")
        path = d.get("path")
        if not isinstance(path, str) or normalize_repo_path(path) != path:
            raise ValidationError(f"manifest path not normalized: {path!r}")
        if kind == "file":
            check_hash(d.get("blob"), f"blob of {path}")
            if not isinstance(d.get("size"), int) or d["size"] < 0:
                raise ValidationError(f"bad size for {path}")
            if d.get("mode") not in (MODE_FILE, MODE_EXEC):
                raise ValidationError(f"bad mode for {path}")
            if set(d) != {"path", "kind", "blob", "size", "mode"}:
                raise ValidationError(f"unexpected keys in manifest entry {path}")
            return ManifestEntry(path, "file", d["blob"], d["size"], d["mode"])
        if kind == "external":
            if not isinstance(d.get("uri"), str) or not isinstance(d.get("digest"), str):
                raise ValidationError(f"external entry {path} needs uri and digest")
            if ":" not in d["digest"]:
                raise ValidationError(f"external digest must be '<algo>:<value>' for {path}")
            return ManifestEntry(path, "external", None, d.get("size"), MODE_FILE, d["uri"], d["digest"])
        raise ValidationError(f"unknown manifest entry kind {kind!r}")


def manifest_payload(entries: list[ManifestEntry]) -> dict:
    ents = sorted(entries, key=lambda e: e.path)
    seen = set()
    for e in ents:
        if e.path in seen:
            raise ValidationError(f"duplicate path {e.path}")
        seen.add(e.path)
    return {"entries": [e.to_dict() for e in ents]}


def parse_manifest(payload: dict) -> dict[str, ManifestEntry]:
    ents = payload.get("entries")
    if not isinstance(ents, list):
        raise ValidationError("manifest.entries must be a list")
    out: dict[str, ManifestEntry] = {}
    prev = None
    for raw in ents:
        e = ManifestEntry.from_dict(raw)
        if prev is not None and e.path <= prev:
            raise ValidationError("manifest entries must be strictly sorted by path")
        prev = e.path
        out[e.path] = e
    return out


# --------------------------------------------------------------------------- commit


@dataclass
class Commit:
    parents: list[str]
    manifest: str
    graph_snapshot: str
    author: dict
    created_at: str
    message: str
    code_refs: list[dict] = field(default_factory=list)
    artifact_versions: list[str] = field(default_factory=list)
    experiment_refs: list[str] = field(default_factory=list)

    def to_payload(self) -> dict:
        return {
            "parents": list(self.parents),
            "manifest": self.manifest,
            "graph_snapshot": self.graph_snapshot,
            "author": {"name": self.author.get("name", ""), "email": self.author.get("email", "")},
            "created_at": self.created_at,
            "message": self.message,
            "code_refs": sorted(self.code_refs, key=lambda r: (r.get("repository", ""), r.get("commit", ""))),
            "artifact_versions": sorted(set(self.artifact_versions)),
            "experiment_refs": sorted(set(self.experiment_refs)),
        }

    @staticmethod
    def from_payload(p: dict) -> Commit:
        validate("commit", p)
        return Commit(
            parents=p["parents"],
            manifest=p["manifest"],
            graph_snapshot=p["graph_snapshot"],
            author=p["author"],
            created_at=p["created_at"],
            message=p["message"],
            code_refs=p["code_refs"],
            artifact_versions=p["artifact_versions"],
            experiment_refs=p["experiment_refs"],
        )


# --------------------------------------------------------------------------- validation


def _validate_commit(p: dict) -> None:
    req = {"parents", "manifest", "graph_snapshot", "author", "created_at", "message", "code_refs",
           "artifact_versions", "experiment_refs"}
    if set(p) != req:
        raise ValidationError(f"commit keys mismatch: {sorted(set(p) ^ req)}")
    if not isinstance(p["parents"], list) or len(set(p["parents"])) != len(p["parents"]):
        raise ValidationError("commit.parents must be a list of distinct ids")
    for h in p["parents"]:
        check_hash(h, "commit parent")
    check_hash(p["manifest"], "commit.manifest")
    check_hash(p["graph_snapshot"], "commit.graph_snapshot")
    check_ts(p["created_at"], "commit.created_at")
    if not isinstance(p["message"], str):
        raise ValidationError("commit.message must be a string")
    a = p["author"]
    if not isinstance(a, dict) or set(a) != {"name", "email"}:
        raise ValidationError("commit.author must have name and email")
    for r in p["code_refs"]:
        if not isinstance(r, dict) or not isinstance(r.get("commit"), str):
            raise ValidationError("code_refs entries need a commit")
    for k in ("artifact_versions", "experiment_refs"):
        for h in p[k]:
            check_hash(h, f"commit.{k}")


def _validate_entity(p: dict) -> None:
    from .graph import NODE_TYPES

    req = {"entity_id", "entity_type", "version", "previous", "created_at", "author", "data"}
    if set(p) != req:
        raise ValidationError(f"entity keys mismatch: {sorted(set(p) ^ req)}")
    if p["entity_type"] not in NODE_TYPES:
        raise ValidationError(f"unknown entity type {p['entity_type']!r}")
    if not isinstance(p["entity_id"], str) or not re.match(r"^[a-z_]+:[A-Za-z0-9._-]+$", p["entity_id"]):
        raise ValidationError(f"bad entity id {p['entity_id']!r}")
    if not isinstance(p["version"], int) or p["version"] < 1:
        raise ValidationError("entity.version must be a positive integer")
    if p["previous"] is not None:
        check_hash(p["previous"], "entity.previous")
    check_ts(p["created_at"], "entity.created_at")
    if not isinstance(p["data"], dict):
        raise ValidationError("entity.data must be an object")


def _validate_edge(p: dict) -> None:
    from .graph import EDGE_TYPES

    req = {"type", "source", "target", "created_at", "origin", "created_by", "evidence",
           "review_status", "confidence", "model", "prompt_version", "note"}
    if set(p) != req:
        raise ValidationError(f"edge keys mismatch: {sorted(set(p) ^ req)}")
    if p["type"] not in EDGE_TYPES:
        raise ValidationError(f"unknown edge type {p['type']!r}")
    for end in ("source", "target"):
        e = p[end]
        if not isinstance(e, dict) or set(e) != {"entity", "version"}:
            raise ValidationError(f"edge.{end} must have entity and version")
        if e["version"] is not None:
            check_hash(e["version"], f"edge.{end}.version")
    if p["origin"] not in ("declared", "inferred", "system"):
        raise ValidationError("edge.origin must be declared|inferred|system")
    if p["review_status"] not in ("accepted", "proposed", "rejected"):
        raise ValidationError("edge.review_status invalid")
    if p["origin"] == "inferred" and not p["model"] and p["created_by"] != "heuristic":
        raise ValidationError("inferred edges must record the model or heuristic that produced them")
    check_ts(p["created_at"], "edge.created_at")
    if not isinstance(p["evidence"], list):
        raise ValidationError("edge.evidence must be a list")


def _validate_graph(p: dict) -> None:
    if set(p) != {"nodes", "edges"}:
        raise ValidationError("graph must have nodes and edges")
    for eid, vh in p["nodes"].items():
        check_hash(vh, f"graph node {eid}")
    for k, eh in p["edges"].items():
        check_hash(eh, f"graph edge {k}")


def _validate_tag(p: dict) -> None:
    if set(p) != {"name", "target", "target_type", "message", "created_at", "author"}:
        raise ValidationError("tag keys mismatch")
    check_hash(p["target"], "tag.target")
    check_ts(p["created_at"], "tag.created_at")


def _validate_release(p: dict) -> None:
    req = {"name", "kind", "commit", "created_at", "author", "message", "manuscripts", "runs", "datasets",
           "figures", "tables", "code_refs", "graph_snapshot", "reproducibility"}
    if set(p) != req:
        raise ValidationError(f"release keys mismatch: {sorted(set(p) ^ req)}")
    check_hash(p["commit"], "release.commit")
    check_hash(p["graph_snapshot"], "release.graph_snapshot")
    check_ts(p["created_at"], "release.created_at")


def _validate_manifest(p: dict) -> None:
    parse_manifest(p)


def _validate_annotation(p: dict) -> None:
    req = {"subject", "kind", "content", "generator", "model", "prompt_version", "input_hash", "created_at"}
    if set(p) != req:
        raise ValidationError(f"annotation keys mismatch: {sorted(set(p) ^ req)}")
    check_ts(p["created_at"], "annotation.created_at")


_VALIDATORS = {
    "manifest": _validate_manifest,
    "commit": _validate_commit,
    "entity": _validate_entity,
    "edge": _validate_edge,
    "graph": _validate_graph,
    "tag": _validate_tag,
    "release": _validate_release,
    "annotation": _validate_annotation,
}


def validate(obj_type: str, payload: dict) -> None:
    v = _VALIDATORS.get(obj_type)
    if v is None:
        raise ValidationError(f"unknown object type {obj_type!r}")
    v(payload)


def references(obj_type: str, payload: dict) -> list[str]:
    """Object ids directly referenced by an object (used by fsck, gc and sync)."""
    if obj_type == "manifest":
        return [e["blob"] for e in payload["entries"] if e["kind"] == "file"]
    if obj_type == "commit":
        return [*payload["parents"], payload["manifest"], payload["graph_snapshot"],
                *payload["artifact_versions"], *payload["experiment_refs"]]
    if obj_type == "graph":
        return [*payload["nodes"].values(), *payload["edges"].values()]
    if obj_type == "entity":
        refs = [payload["previous"]] if payload["previous"] else []
        refs.extend(_blob_refs(payload["data"]))
        return refs
    if obj_type == "edge":
        return [v for v in (payload["source"]["version"], payload["target"]["version"]) if v]
    if obj_type == "tag":
        return [payload["target"]]
    if obj_type == "release":
        return [payload["commit"], payload["graph_snapshot"]]
    if obj_type == "annotation":
        return []
    return []


def _blob_refs(data: Any) -> list[str]:
    """Entity data may reference stored objects under keys named ``blob`` or ``*_blob``."""
    out: list[str] = []
    if isinstance(data, dict):
        for k, v in data.items():
            if (k == "blob" or k.endswith("_blob")) and isinstance(v, str) and is_hash(v):
                out.append(v)
            else:
                out.extend(_blob_refs(v))
    elif isinstance(data, list):
        for v in data:
            out.extend(_blob_refs(v))
    return out
