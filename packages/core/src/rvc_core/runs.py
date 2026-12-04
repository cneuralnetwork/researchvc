"""Experiment runs: buffering, execution wrapper, provenance capture and finalization.

A run in progress lives in ``.rvc/runs/<run_key>/`` as an append-only ``events.jsonl``
(metrics, artifacts, datasets, claims, notes, config) plus captured stdout/stderr. When the
run ends it is *finalized* into an immutable ``run`` entity version that is staged for the
next commit. Buffers survive crashes (offline buffering); ``rvc experiments recover``
finalizes orphaned buffers as ``interrupted``.
"""

from __future__ import annotations

import fnmatch
import json
import os
import resource
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from . import envcapture
from .errors import ValidationError
from .repo import Repository

RUN_STATES = ["running", "succeeded", "failed", "interrupted", "cancelled"]
IMAGE_EXT = (".png", ".pdf", ".svg", ".jpg", ".jpeg", ".eps")
_buffer_locks: dict[str, threading.Lock] = {}
_buffer_locks_guard = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    with _buffer_locks_guard:
        return _buffer_locks.setdefault(str(path), threading.Lock())


class RunBuffer:
    """Append-only, thread-safe event log for one run (shared by CLI wrapper and SDK)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.events = self.path / "events.jsonl"
        self._lock = _lock_for(self.path)

    @classmethod
    def create(cls, repo: Repository, name: str, run_key: str | None = None) -> RunBuffer:
        key = run_key or f"{_slug(name)}-{secrets.token_hex(3)}"
        p = repo.dir / "runs" / key
        p.mkdir(parents=True, exist_ok=False)
        b = cls(p)
        b.write_meta({"run_key": key, "name": name, "started_at": repo.now(), "pid": os.getpid(), "status": "running"})
        return b

    @property
    def run_key(self) -> str:
        return self.path.name

    def meta(self) -> dict:
        try:
            return json.loads((self.path / "meta.json").read_text())
        except FileNotFoundError:
            return {}

    def write_meta(self, updates: dict) -> None:
        with self._lock:
            m = self.meta()
            m.update(updates)
            tmp = self.path / "meta.json.tmp"
            tmp.write_text(json.dumps(m, indent=1, sort_keys=True, default=str))
            os.replace(tmp, self.path / "meta.json")

    def append(self, event: dict) -> None:
        line = json.dumps(event, sort_keys=True, default=str)
        with self._lock:
            with open(self.events, "a") as f:
                f.write(line + "\n")
                f.flush()

    def read_events(self) -> list[dict]:
        if not self.events.exists():
            return []
        out = []
        for line in self.events.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # torn last line after a crash
        return out


def _slug(s: str) -> str:
    import re

    return re.sub(r"[^A-Za-z0-9._-]+", "-", s).strip("-")[:40] or "run"


def _snapshot(repo: Repository, patterns: list[str]) -> dict[str, tuple[int, int]]:
    out = {}
    for rel in repo.walk():
        if any(fnmatch.fnmatch(rel, p) for p in patterns):
            st = (repo.worktree / rel).stat()
            out[rel] = (st.st_mtime_ns, st.st_size)
    return out


def _numeric(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def summarize_metrics(events: list[dict]) -> dict:
    out: dict[str, dict] = {}
    for e in events:
        if e.get("t") != "metric" or not _numeric(e.get("value")):
            continue
        m = out.setdefault(e["name"], {"count": 0, "min": e["value"], "max": e["value"]})
        m["count"] += 1
        m["last"] = e["value"]
        m["min"] = min(m["min"], e["value"])
        m["max"] = max(m["max"], e["value"])
        if e.get("step") is not None:
            m["last_step"] = e["step"]
    return dict(sorted(out.items()))


def _metrics_from_file(path: Path) -> dict[str, float]:
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return {}
    flat = {}

    def walk(d, pre=""):
        for k, v in d.items():
            key = f"{pre}{k}"
            if isinstance(v, dict):
                walk(v, key + ".")
            elif _numeric(v):
                flat[key] = v

    if isinstance(data, dict):
        walk(data)
    return flat


def finalize_run(repo: Repository, buf: RunBuffer, *, status: str, exit_code: int | None = None,
                 command: list[str] | None = None, stdout_path: Path | None = None, stderr_path: Path | None = None,
                 outputs: list[str] | None = None, inputs: list[str] | None = None, resources: dict | None = None,
                 capture: dict | None = None, hypothesis: str | None = None, group: str | None = None,
                 track_outputs: bool = True, error: str | None = None, metrics_file: str | None = None) -> str:
    if status not in RUN_STATES:
        raise ValidationError(f"invalid run status {status}")
    meta = buf.meta()
    events = buf.read_events()
    config: dict = dict(meta.get("config") or {})
    for e in events:
        if e.get("t") == "config":
            config.update(e.get("values", {}))
    if metrics_file:
        mf = repo.worktree / metrics_file
        for k, v in _metrics_from_file(mf).items():
            events.append({"t": "metric", "name": k, "value": v, "step": None, "source": metrics_file})
    metrics = summarize_metrics(events)
    metrics_blob = None
    mlines = [json.dumps({k: e.get(k) for k in ("name", "value", "step", "ts")}, sort_keys=True)
              for e in events if e.get("t") == "metric"]
    if mlines:
        metrics_blob = repo.store.put_bytes(("\n".join(mlines) + "\n").encode())

    def blob_of(p: Path | None) -> str | None:
        if p and p.exists() and p.stat().st_size:
            return repo.store.put_bytes(envcapture.redact(p.read_text(errors="replace")).encode())
        return None

    # artifacts declared through the SDK
    declared = [e for e in events if e.get("t") == "artifact"]
    out_paths = sorted(set((outputs or []) + [repo.rel(e["path"]) for e in declared if (repo.worktree / repo.rel(e["path"])).exists()]))
    if track_outputs and out_paths:
        repo.add(out_paths, allow_large=False, force=True)
    out_items: list[dict[str, Any]] = []
    for rel in out_paths:
        ie = repo.index.get(rel)
        if ie and ie.blob:
            out_items.append({"path": rel, "blob": ie.blob, "size": ie.size})
        else:
            p = repo.worktree / rel
            out_items.append({"path": rel, "blob": None, "size": p.stat().st_size if p.exists() else None,
                              "note": "not stored (above large_file_threshold)"})
    in_items: list[dict[str, Any]] = []
    for rel in sorted(set(inputs or [])):
        ie = repo.index.get(rel)
        in_items.append({"path": rel, "blob": ie.blob if ie else None, "tracked": bool(ie)})
    datasets = []
    for e in events:
        if e.get("t") == "dataset":
            datasets.append(e["ref"])

    cap = capture or {}
    seeds = envcapture.detect_seeds(command or [], config)
    for e in events:
        if e.get("t") == "seed":
            seeds[e.get("name", "sdk")] = e["value"]
    limitations = []
    git = cap.get("git")
    if git is None:
        limitations.append("code is not under Git; exact source version cannot be pinned")
    elif git.get("dirty"):
        limitations.append("Git working tree was dirty; uncommitted diff recorded (diff_sha256)")
    if not seeds:
        limitations.append("no random seed recorded")
    if not cap.get("lockfiles"):
        limitations.append("no dependency lockfile found")
    if cap.get("gpu", {}).get("gpus"):
        limitations.append("GPU execution may be nondeterministic unless deterministic algorithms are enforced")
    for i in in_items:
        if not i["tracked"]:
            limitations.append(f"input {i['path']} is not tracked by ResearchVC")
    for o in out_items:
        if o["blob"] is None:
            limitations.append(f"output {o['path']} bytes not stored")

    pkgs = cap.get("python", {}).get("packages") or []
    packages_blob = repo.store.put_bytes(("\n".join(pkgs) + "\n").encode()) if pkgs else None
    ended = repo.now()
    data: dict[str, Any] = {
        "name": meta.get("name"), "run_key": buf.run_key, "status": status, "group": group or meta.get("group"),
        "tags": meta.get("tags", []), "command": envcapture.redact_argv(command) if command else None,
        "cwd": meta.get("cwd"), "started_at": meta.get("started_at"), "ended_at": ended,
        "exit_code": exit_code, "error": envcapture.redact(error) if error else None,
        "config": config, "seeds": seeds, "metrics": metrics, "metrics_blob": metrics_blob,
        "stdout_blob": blob_of(stdout_path), "stderr_blob": blob_of(stderr_path),
        "outputs": out_items, "inputs": in_items,
        "environment": {"python": cap.get("python", {}).get("python"), "packages_blob": packages_blob,
                        "package_count": len(pkgs), "env": cap.get("env", {}), "lockfiles": cap.get("lockfiles", [])},
        "git": {k: v for k, v in (git or {}).items() if k != "diff"} if git else None,
        "git_diff_blob": repo.store.put_bytes(git["diff"].encode()) if git and git.get("diff") else None,
        "hardware": cap.get("hardware"), "gpu": cap.get("gpu"), "resources": resources or {},
        "limitations": limitations,
        "notes": [e["text"] for e in events if e.get("t") == "note"],
    }
    eid, _ = repo.stage_entity("run", data, slug=buf.run_key)
    # graph edges
    for ref in datasets:
        target = _resolve_dataset_ref(repo, ref)
        if target:
            repo.stage_edge("USES", eid, target)
    if hypothesis:
        repo.stage_edge("TESTS", eid, repo.resolve_entity(hypothesis, "hypothesis"))
    for o in out_items:
        if o["blob"] and o["path"].lower().endswith(IMAGE_EXT):
            fid = _upsert_artifact(repo, "figure", o["path"], o["blob"])
            repo.stage_edge("PRODUCED_BY", fid, eid)
        elif o["blob"] and o["path"].lower().endswith(".json") and "result" in o["path"].lower():
            vals = _metrics_from_file(repo.worktree / o["path"])
            rid = _upsert_artifact(repo, "result", o["path"], o["blob"], values=vals)
            repo.stage_edge("PRODUCED_BY", rid, eid)
    from .research import add_claim, link_evidence

    for e in events:
        if e.get("t") == "claim":
            cid = add_claim(repo, e["text"], category=e.get("category", "other"), origin="sdk")
            for m in e.get("evidence", []) or [None]:
                link_evidence(repo, cid, eid, metric=m,
                              quoted_value=metrics.get(m, {}).get("last") if m else None)
    buf.write_meta({"status": status, "finalized": eid, "ended_at": ended})
    return eid


def _upsert_artifact(repo: Repository, etype: str, path: str, blob: str, **extra) -> str:
    for eid, (t, vid) in repo.index.entities().items():
        if t == etype and repo.get(vid, "entity")["data"].get("path") == path:
            d = dict(repo.get(vid, "entity")["data"])
            d.update({"blob": blob, **extra})
            repo.stage_entity(etype, d, entity_id=eid)
            return eid
    eid, _ = repo.stage_entity(etype, {"title": Path(path).name, "path": path, "blob": blob, **extra},
                               slug=Path(path).stem)
    return eid


def _resolve_dataset_ref(repo: Repository, ref: str) -> str | None:
    """A dataset reference is an entity id, a dataset name, or a tracked file path."""
    ents = repo.index.entities()
    if ref in ents:
        return ref
    for eid, (t, vid) in ents.items():
        if t != "dataset":
            continue
        d = repo.get(vid, "entity")["data"]
        if d.get("name") == ref or any(f.get("path") == ref for f in d.get("files", [])):
            return eid
        try:
            rel = repo.rel(ref)
        except ValidationError:
            continue
        if any(f.get("path") == rel or f.get("path", "").startswith(rel.rstrip("/") + "/") for f in d.get("files", [])):
            return eid
    return None


def _tee(src, dest_file, echo) -> None:
    with open(dest_file, "wb") as f:
        for chunk in iter(lambda: src.read1(65536) if hasattr(src, "read1") else src.read(65536), b""):
            f.write(chunk)
            if echo is not None:
                try:
                    echo.write(chunk)
                    echo.flush()
                except (OSError, ValueError):
                    pass


def execute_run(repo: Repository, argv: list[str], *, name: str, outputs: list[str] | None = None,
                inputs: list[str] | None = None, datasets: list[str] | None = None, config_files: list[str] | None = None,
                hypothesis: str | None = None, group: str | None = None, tags: list[str] | None = None,
                metrics_file: str | None = None, echo: bool = True, capture_packages: bool = True,
                track_outputs: bool = True, timeout: float | None = None) -> dict:
    """Run ``argv`` as a tracked experiment. The command runs with the user's privileges in
    the current environment; ResearchVC does not sandbox it (see docs: security model)."""
    if not argv:
        raise ValidationError("no command given")
    buf = RunBuffer.create(repo, name)
    cfg: dict = {}
    for cf in config_files or []:
        from .diff import load_structured

        p = repo.worktree / repo.rel(cf)
        parsed = load_structured(p.name, p.read_bytes()) if p.exists() else None
        if isinstance(parsed, dict):
            cfg[repo.rel(cf)] = parsed
    buf.write_meta({"cwd": repo.rel(os.getcwd()) or ".", "config": cfg, "tags": tags or [], "group": group,
                    "command": argv})
    for d in datasets or []:
        buf.append({"t": "dataset", "ref": d})
    patterns = list(repo.config.get("run", {}).get("outputs", [])) + list(outputs or [])
    before = _snapshot(repo, patterns)
    env = dict(os.environ)
    env.update({"RVC_RUN_DIR": str(buf.path), "RVC_RUN_KEY": buf.run_key, "RVC_REPO": str(repo.worktree)})
    stdout_p, stderr_p = buf.path / "stdout.log", buf.path / "stderr.log"
    r0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.monotonic()
    status, code, err = "failed", None, None
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, cwd=os.getcwd())
    except OSError as e:
        err = f"could not start command: {e}"
        proc = None
    if proc is not None:
        out_t = threading.Thread(target=_tee, args=(proc.stdout, stdout_p, sys.stdout.buffer if echo else None), daemon=True)
        err_t = threading.Thread(target=_tee, args=(proc.stderr, stderr_p, sys.stderr.buffer if echo else None), daemon=True)
        out_t.start()
        err_t.start()
        interrupted = False
        try:
            code = proc.wait(timeout=timeout)
        except KeyboardInterrupt:
            interrupted = True
            proc.send_signal(signal.SIGINT)
            try:
                code = proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                code = proc.wait()
        except subprocess.TimeoutExpired:
            interrupted = True
            proc.kill()
            code = proc.wait()
            err = f"timed out after {timeout}s"
        out_t.join(5)
        err_t.join(5)
        meta = buf.meta()
        if meta.get("status") == "cancelled":
            status = "cancelled"
        elif interrupted or code in (-signal.SIGINT, 130, -signal.SIGTERM):
            status = "interrupted"
        else:
            status = "succeeded" if code == 0 else "failed"
    wall = time.monotonic() - t0
    r1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    resources = {"wall_seconds": round(wall, 3), "cpu_user_seconds": round(r1.ru_utime - r0.ru_utime, 3),
                 "cpu_system_seconds": round(r1.ru_stime - r0.ru_stime, 3),
                 "max_rss_kb": r1.ru_maxrss}
    after = _snapshot(repo, patterns)
    discovered = sorted(p for p, s in after.items() if before.get(p) != s)
    py = None
    if os.path.basename(argv[0]).startswith("python"):
        py = shutil.which(argv[0]) or argv[0]
    capture: dict[str, Any] = {
        "git": envcapture.capture_git(repo.worktree), "env": envcapture.capture_env(),
        "hardware": envcapture.capture_hardware(), "gpu": envcapture.capture_gpu(),
        "lockfiles": envcapture.capture_lockfiles(Path(os.getcwd()), repo.worktree),
        "python": envcapture.capture_python_packages(py) if capture_packages else {},
    }
    for lf in capture["lockfiles"]:
        try:
            lf["path"] = repo.rel(lf["path"])
        except ValidationError:
            lf["path"] = Path(lf["path"]).name
    eid = finalize_run(repo, buf, status=status, exit_code=code, command=argv, stdout_path=stdout_p,
                       stderr_path=stderr_p, outputs=discovered, inputs=[repo.rel(i) for i in inputs or []],
                       resources=resources, capture=capture, hypothesis=hypothesis, group=group,
                       track_outputs=track_outputs, error=err, metrics_file=metrics_file)
    return {"run": eid, "status": status, "exit_code": code, "outputs": discovered, "run_key": buf.run_key,
            "wall_seconds": resources["wall_seconds"]}


def recover_orphans(repo: Repository) -> list[str]:
    """Finalize buffers whose process died without finalizing (status → interrupted)."""
    done: list[str] = []
    d = repo.dir / "runs"
    if not d.exists():
        return done
    for p in sorted(d.iterdir()):
        buf = RunBuffer(p)
        m = buf.meta()
        if m.get("finalized") or m.get("status") not in ("running", None):
            continue
        pid = m.get("pid")
        alive = False
        if pid:
            try:
                os.kill(pid, 0)
                alive = True
            except (ProcessLookupError, PermissionError):
                alive = False
        if alive and pid != os.getpid():
            continue
        done.append(finalize_run(repo, buf, status="interrupted", error="process ended without finalizing the run",
                                 command=m.get("command"), stdout_path=p / "stdout.log", stderr_path=p / "stderr.log"))
    return done
