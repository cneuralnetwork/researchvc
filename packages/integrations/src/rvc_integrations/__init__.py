"""Integration adapters.

Each adapter is an explicit, credentialed connection with a status. Adapters that need
network credentials only *reference* external objects by immutable identifiers (commit
SHAs, repository revisions, run ids); they never silently copy private data.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx

from rvc_core.errors import ValidationError
from rvc_core.repo import Repository

TIMEOUT = 30.0


class IntegrationError(Exception):
    pass


@dataclass
class ImportedRun:
    name: str
    status: str
    config: dict
    metrics: dict[str, float]
    source: dict
    started_at: str | None = None
    tags: list[str] | None = None


# ============================================================================ GitHub


def verify_github_signature(secret: str, body: bytes, header: str | None) -> bool:
    if not header or not header.startswith("sha256="):
        return False
    good = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(good, header)


class GitHub:
    def __init__(self, token: str | None, base: str = "https://api.github.com", transport=None):
        h = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        self.http = httpx.Client(base_url=base, headers=h, timeout=TIMEOUT, transport=transport)

    def commit(self, repo: str, sha: str) -> dict:
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
            raise ValidationError("repository must be owner/name")
        r = self.http.get(f"/repos/{repo}/commits/{sha}")
        if r.status_code >= 400:
            raise IntegrationError(f"GitHub {r.status_code}: {r.text[:200]}")
        d = r.json()
        return {"sha": d["sha"], "message": d["commit"]["message"], "author": d["commit"]["author"],
                "url": d["html_url"], "files": [f["filename"] for f in d.get("files", [])][:500]}

    @staticmethod
    def summarize_push(payload: dict) -> dict:
        return {"repository": payload.get("repository", {}).get("full_name"), "ref": payload.get("ref"),
                "before": payload.get("before"), "after": payload.get("after"),
                "commits": [{"id": c.get("id"), "message": c.get("message", "")[:500],
                             "author": (c.get("author") or {}).get("name"),
                             "files": (c.get("added", []) + c.get("modified", []) + c.get("removed", []))[:200]}
                            for c in payload.get("commits", [])[:100]]}


# ============================================================================ Hugging Face


class HuggingFace:
    def __init__(self, token: str | None = None, base: str = "https://huggingface.co", transport=None):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        self.http = httpx.Client(base_url=base, headers=h, timeout=TIMEOUT, transport=transport)

    def resolve(self, repo_id: str, kind: str = "dataset", revision: str = "main") -> dict:
        """Resolve a (possibly mutable) revision to an immutable commit sha."""
        if not re.fullmatch(r"[\w.-]+(/[\w.-]+)?", repo_id):
            raise ValidationError("invalid Hugging Face repo id")
        path = {"dataset": "datasets", "model": "models", "space": "spaces"}[kind]
        r = self.http.get(f"/api/{path}/{repo_id}/revision/{revision}")
        if r.status_code >= 400:
            raise IntegrationError(f"Hugging Face {r.status_code}: {r.text[:200]}")
        d = r.json()
        return {"repo_id": repo_id, "kind": kind, "requested_revision": revision, "sha": d.get("sha"),
                "last_modified": d.get("lastModified"), "files": [s["rfilename"] for s in d.get("siblings", [])][:1000],
                "license": (d.get("cardData") or {}).get("license")}

    def register(self, repo: Repository, repo_id: str, kind: str = "dataset", revision: str = "main",
                 name: str | None = None) -> str:
        info = self.resolve(repo_id, kind, revision)
        if not info["sha"]:
            raise IntegrationError("could not resolve an immutable revision")
        uri = f"hf://{'datasets/' if kind == 'dataset' else ''}{repo_id}"
        if kind == "dataset":
            from rvc_core.datasets import register_external_dataset

            eid, _ = register_external_dataset(repo, name=name or repo_id, uri=uri, revision=info["sha"],
                                               license=info["license"], description=f"Hugging Face {kind} {repo_id}")
            return eid
        eid, _ = repo.stage_entity("model", {"title": name or repo_id, "uri": uri, "revision": info["sha"],
                                             "external": True, "source": "huggingface", "files": info["files"][:200]},
                                   slug=(name or repo_id).replace("/", "-"))
        return eid


# ============================================================================ Weights & Biases


class WandB:
    """Imports runs through the public GraphQL API (needs WANDB_API_KEY)."""

    def __init__(self, api_key: str | None, base: str = "https://api.wandb.ai", transport=None):
        if not api_key:
            raise IntegrationError("W&B import needs an API key (WANDB_API_KEY)")
        self.http = httpx.Client(base_url=base, auth=("api", api_key), timeout=TIMEOUT, transport=transport)

    def runs(self, entity: str, project: str, limit: int = 100) -> list[ImportedRun]:
        q = """query R($entity:String!,$project:String!,$n:Int!){project(name:$project,entityName:$entity){
               runs(first:$n){edges{node{name displayName state config summaryMetrics createdAt tags}}}}}"""
        r = self.http.post("/graphql", json={"query": q, "variables": {"entity": entity, "project": project, "n": limit}})
        if r.status_code >= 400:
            raise IntegrationError(f"W&B {r.status_code}: {r.text[:200]}")
        data = r.json()
        if data.get("errors"):
            raise IntegrationError(f"W&B: {data['errors'][0].get('message')}")
        out = []
        for e in (((data.get("data") or {}).get("project") or {}).get("runs") or {}).get("edges", []):
            n = e["node"]
            cfg = json.loads(n["config"]) if isinstance(n.get("config"), str) else (n.get("config") or {})
            cfg = {k: (v.get("value") if isinstance(v, dict) and "value" in v else v) for k, v in cfg.items()
                   if not k.startswith("_")}
            summ = json.loads(n["summaryMetrics"]) if isinstance(n.get("summaryMetrics"), str) else (n.get("summaryMetrics") or {})
            metrics = {k: float(v) for k, v in summ.items() if isinstance(v, (int, float)) and not isinstance(v, bool)
                       and not k.startswith("_")}
            state = {"finished": "succeeded", "failed": "failed", "crashed": "failed", "killed": "cancelled"}.get(
                n.get("state"), "interrupted")
            out.append(ImportedRun(n.get("displayName") or n["name"], state, cfg, metrics,
                                   {"system": "wandb", "entity": entity, "project": project, "run_id": n["name"]},
                                   n.get("createdAt"), n.get("tags")))
        return out


# ============================================================================ MLflow


class MLflow:
    def __init__(self, tracking_uri: str, token: str | None = None, transport=None):
        h = {"Authorization": f"Bearer {token}"} if token else {}
        self.http = httpx.Client(base_url=tracking_uri.rstrip("/"), headers=h, timeout=TIMEOUT, transport=transport)

    def runs(self, experiment_id: str, limit: int = 200) -> list[ImportedRun]:
        r = self.http.post("/api/2.0/mlflow/runs/search", json={"experiment_ids": [experiment_id], "max_results": limit})
        if r.status_code >= 400:
            raise IntegrationError(f"MLflow {r.status_code}: {r.text[:200]}")
        out = []
        for run in r.json().get("runs", []):
            info, data = run["info"], run.get("data", {})
            params = {p["key"]: p["value"] for p in data.get("params", [])}
            metrics = {mm["key"]: float(mm["value"]) for mm in data.get("metrics", [])}
            state = {"FINISHED": "succeeded", "FAILED": "failed", "KILLED": "cancelled"}.get(info.get("status"),
                                                                                          "interrupted")
            out.append(ImportedRun(info.get("run_name") or info["run_id"], state, params, metrics,
                                   {"system": "mlflow", "experiment_id": experiment_id, "run_id": info["run_id"],
                                    "artifact_uri": info.get("artifact_uri")},
                                   None, [t["key"] for t in data.get("tags", []) if not t["key"].startswith("mlflow.")]))
        return out


def import_runs(repo: Repository, runs: list[ImportedRun], group: str | None = None) -> list[str]:
    """Stage imported runs as ResearchVC run entities (provenance points to the source system)."""
    from rvc_core.runs import RunBuffer, finalize_run

    out = []
    for r in runs:
        buf = RunBuffer.create(repo, r.name)
        buf.write_meta({"config": r.config, "tags": r.tags or [], "group": group, "started_at": r.started_at,
                        "imported_from": r.source})
        for k, v in r.metrics.items():
            buf.append({"t": "metric", "name": k, "value": v})
        buf.append({"t": "note", "text": f"Imported from {r.source.get('system')}: {json.dumps(r.source)}"})
        out.append(finalize_run(repo, buf, status=r.status, group=group, track_outputs=False))
    return out


# ============================================================================ DVC (local files, no credentials)


def dvc_outputs(root: Path) -> list[dict]:
    """Read `.dvc` files and dvc.lock to obtain immutable content references (md5/etag)."""
    out = []
    for f in sorted(root.rglob("*.dvc")):
        if ".dvc/" in f.as_posix() or "/.git/" in f.as_posix():
            continue
        try:
            text = f.read_text()
        except OSError:
            continue
        for m in re.finditer(r"-\s*md5:\s*([0-9a-f]{32})(?:\.dir)?\s*\n(?:.*\n)*?\s*path:\s*(\S+)", text):
            out.append({"dvc_file": f.relative_to(root).as_posix(), "md5": m.group(1),
                        "path": (f.parent.relative_to(root) / m.group(2)).as_posix()})
    lock = root / "dvc.lock"
    stages = []
    if lock.exists():
        cur = None
        for line in lock.read_text().splitlines():
            st = re.match(r"^  ([\w.-]+):\s*$", line)
            if st:
                cur = {"stage": st.group(1), "cmd": None, "deps": [], "outs": []}
                stages.append(cur)
            elif cur is not None:
                c = re.match(r"^\s+cmd:\s*(.+)$", line)
                if c:
                    cur["cmd"] = c.group(1)
                p = re.match(r"^\s+- path:\s*(\S+)", line)
                if p:
                    cur.setdefault("_last", []).append(p.group(1))
                h = re.match(r"^\s+md5:\s*([0-9a-f]{32})", line)
                if h and cur.get("_last"):
                    cur["outs"].append({"path": cur["_last"][-1], "md5": h.group(1)})
        for s in stages:
            s.pop("_last", None)
    return out + [{"stage": s} for s in stages]


def import_dvc(repo: Repository, root: Path | None = None) -> list[str]:
    root = root or repo.worktree
    ids = []
    remote = None
    cfg = root / ".dvc" / "config"
    if cfg.exists():
        m = re.search(r"url\s*=\s*(\S+)", cfg.read_text())
        remote = m.group(1) if m else None
    for o in dvc_outputs(root):
        if "md5" in o:
            repo.add_external(o["path"], f"dvc://{remote or 'local-cache'}/{o['md5'][:2]}/{o['md5'][2:]}",
                              f"md5:{o['md5']}")
            eid, _ = repo.stage_entity("dataset", {"name": o["path"], "kind": "external", "uri": f"dvc:{o['path']}",
                                                   "digest": f"md5:{o['md5']}", "immutable": True, "files": [],
                                                   "version_label": "dvc", "version_number": 1, "source": "dvc"},
                                       slug=o["path"].replace("/", "-"))
            ids.append(eid)
        elif "stage" in o:
            s = o["stage"]
            eid, _ = repo.stage_entity("preprocessing", {"title": s["stage"], "command": s["cmd"],
                                                         "outputs": s["outs"], "source": "dvc.lock"},
                                       slug=f"dvc-{s['stage']}")
            ids.append(eid)
    return ids


# ============================================================================ Jupyter


def register_notebook(repo: Repository, path: str) -> str:
    from rvc_parsers import parse_notebook

    rel = repo.rel(path)
    repo.add([rel])
    nb = parse_notebook((repo.worktree / rel).read_text(), rel)
    e = repo.index.get(rel)
    eid, _ = repo.stage_entity("code", {"title": Path(rel).name, "path": rel, "blob": e.blob if e else None,
                                        "kind": "notebook", "kernel": nb.get("kernel"), "cells": len(nb["cells"]),
                                        "output_metrics": nb.get("metrics", {})}, slug=Path(rel).stem)
    return eid


# ============================================================================ Editor (Lattedit) client


class EditorClient:
    """Client used by external LaTeX editors (e.g. Lattedit) to talk to a ResearchVC server."""

    def __init__(self, server: str, org: str, project: str, token: str, transport=None):
        self.base = f"{server.rstrip('/')}/api/v1/projects/{org}/{project}/editor"
        self.http = httpx.Client(headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT, transport=transport)

    def snapshot(self, files: dict[str, str], message: str, branch: str | None = None,
                 expected_head: str | None = None) -> dict:
        r = self.http.post(f"{self.base}/snapshots", json={"files": files, "message": message, "branch": branch,
                                                            "expected_head": expected_head})
        if r.status_code >= 400:
            raise IntegrationError(f"snapshot failed {r.status_code}: {r.text[:200]}")
        return r.json()

    def annotations(self, path: str, rev: str | None = None) -> dict:
        r = self.http.get(f"{self.base}/annotations", params={"path": path, "rev": rev})
        if r.status_code >= 400:
            raise IntegrationError(f"annotations failed {r.status_code}")
        return r.json()


def env_secret(name: str) -> str | None:
    return os.environ.get(name)


__all__ = ["GitHub", "HuggingFace", "WandB", "MLflow", "import_runs", "dvc_outputs", "import_dvc", "register_notebook",
           "EditorClient", "verify_github_signature", "IntegrationError", "ImportedRun", "Any"]
