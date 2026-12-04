"""ResearchVC Python SDK.

    import researchvc as rvc

    with rvc.start_run(name="multilingual-rl", config={"lr": 1e-5, "seed": 42}) as run:
        run.log_metric("accuracy", 0.782)
        run.log_artifact("results.json")
        run.log_dataset("datasets/train.jsonl")
        run.log_claim("Reward normalization improves Bengali accuracy", evidence=["accuracy"])

Behaviour:

* Inside ``rvc run -- python train.py`` the SDK writes into the wrapper's run buffer; the
  wrapper finalizes the run (it owns command, stdout and provenance capture).
* Standalone, the SDK creates and finalizes its own run in the enclosing repository.
* Outside any repository (or with ``RVC_OFFLINE_DIR`` set) events are buffered to a local
  directory and can be imported later with ``rvc experiments import <dir>``.

All logging methods are thread-safe.
"""

from __future__ import annotations

import json
import math
import os
import secrets
import threading
import time
import traceback
from pathlib import Path
from typing import Any

__all__ = ["Run", "start_run", "active_run", "log_metric", "log_metrics"]
__version__ = "0.1.0"

_active: threading.local = threading.local()
_global_active: list[Run] = []


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Run:
    def __init__(self, name: str, config: dict | None = None, tags: list[str] | None = None,
                 group: str | None = None, hypothesis: str | None = None, repo_path: str | None = None):
        self.name = name
        self.hypothesis = hypothesis
        self.group = group
        self._lock = threading.Lock()
        self._finished = False
        self.status = "running"
        self._repo = None
        self._owned = False
        self.run_id: str | None = None
        wrapper_dir = os.environ.get("RVC_RUN_DIR")
        if wrapper_dir:
            self.dir = Path(wrapper_dir)
            self.mode = "wrapped"
        else:
            repo = self._find_repo(repo_path)
            if repo is not None:
                from rvc_core.runs import RunBuffer

                self._repo = repo
                buf = RunBuffer.create(repo, name)
                self.dir = buf.path
                self._buf = buf
                self.mode = "standalone"
                self._owned = True
            else:
                base = Path(os.environ.get("RVC_OFFLINE_DIR", Path.home() / ".rvc-offline"))
                self.dir = base / f"{name}-{secrets.token_hex(3)}"
                self.dir.mkdir(parents=True, exist_ok=True)
                (self.dir / "meta.json").write_text(json.dumps({"name": name, "started_at": _now(), "status": "running",
                                                                "offline": True}))
                self.mode = "offline"
        self._events = self.dir / "events.jsonl"
        if config:
            self.log_config(config)
        if tags or group:
            self._append({"t": "meta", "tags": tags or [], "group": group})

    @staticmethod
    def _find_repo(path: str | None):
        try:
            from rvc_core.repo import Repository

            return Repository.discover(Path(path) if path else None)
        except Exception:
            return None

    # ------------------------------------------------------------------ logging
    def _append(self, ev: dict) -> None:
        ev.setdefault("ts", _now())
        line = json.dumps(ev, sort_keys=True, default=str)
        with self._lock:
            if self._finished:
                raise RuntimeError("run already finished")
            with open(self._events, "a") as f:
                f.write(line + "\n")

    def log_metric(self, name: str, value: float, step: int | None = None) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            try:
                value = float(value)  # numpy / torch scalars
            except (TypeError, ValueError) as e:
                raise TypeError(f"metric {name} must be numeric") from e
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            self._append({"t": "metric_invalid", "name": name, "value": str(value), "step": step})
            return
        self._append({"t": "metric", "name": name, "value": value, "step": step})

    def log_metrics(self, metrics: dict[str, float], step: int | None = None) -> None:
        for k, v in metrics.items():
            self.log_metric(k, v, step)

    def log_config(self, config: dict) -> None:
        self._append({"t": "config", "values": config})
        for k, v in config.items():
            if "seed" in k.lower() and isinstance(v, int):
                self._append({"t": "seed", "name": f"config.{k}", "value": v})

    log_params = log_config

    def log_seed(self, value: int, name: str = "sdk") -> None:
        self._append({"t": "seed", "name": name, "value": int(value)})

    def log_artifact(self, path: str, kind: str = "output") -> None:
        self._append({"t": "artifact", "path": str(Path(path).resolve()), "kind": kind})

    def log_dataset(self, ref: str) -> None:
        """``ref`` is a registered dataset name, entity id, or a tracked file path."""
        p = Path(ref)
        self._append({"t": "dataset", "ref": str(p.resolve()) if p.exists() else ref})

    def log_note(self, text: str) -> None:
        self._append({"t": "note", "text": text})

    def log_claim(self, text: str, evidence: list[str] | None = None, category: str = "other") -> None:
        """Register a claim supported by the named metrics of this run (an assertion, not a verification)."""
        self._append({"t": "claim", "text": text, "evidence": evidence or [], "category": category})

    def cancel(self) -> None:
        self._set_status("cancelled")

    def _set_status(self, status: str, error: str | None = None) -> None:
        meta_p = self.dir / "meta.json"
        try:
            m = json.loads(meta_p.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            m = {}
        m["status"] = status
        if error:
            m["error"] = error
        tmp = meta_p.with_suffix(".tmp")
        tmp.write_text(json.dumps(m, sort_keys=True))
        os.replace(tmp, meta_p)
        self.status = status

    # ------------------------------------------------------------------ lifecycle
    def finish(self, status: str = "succeeded", error: str | None = None) -> str | None:
        with self._lock:
            if self._finished:
                return self.run_id
        if self.status == "cancelled":
            status = "cancelled"
        if self.mode == "standalone" and self._repo is not None:
            from rvc_core.runs import finalize_run

            self.run_id = finalize_run(self._repo, self._buf, status=status, error=error, hypothesis=self.hypothesis,
                                       group=self.group)
            self._repo.close()
        elif self.mode == "wrapped":
            if status != "succeeded":
                self._set_status(status, error)  # wrapper picks up cancelled; exit code covers failure
            self._append({"t": "sdk_finished", "status": status, "error": error})
        else:
            self._set_status(status, error)
        with self._lock:
            self._finished = True
        if self in _global_active:
            _global_active.remove(self)
        return self.run_id

    def __enter__(self) -> Run:
        _global_active.append(self)
        _active.run = self
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        _active.run = None
        if exc_type is None:
            self.finish("succeeded")
        elif issubclass(exc_type, KeyboardInterrupt):
            self.finish("interrupted", error="KeyboardInterrupt")
        else:
            err = "".join(traceback.format_exception(exc_type, exc, tb))[-8000:]
            try:
                self._append({"t": "exception", "error": err})
            except RuntimeError:
                pass
            self.finish("failed", error=err)
        return False


def start_run(name: str, config: dict | None = None, *, tags: list[str] | None = None, group: str | None = None,
              hypothesis: str | None = None, repo_path: str | None = None) -> Run:
    return Run(name, config=config, tags=tags, group=group, hypothesis=hypothesis, repo_path=repo_path)


def active_run() -> Run | None:
    r = getattr(_active, "run", None)
    return r or (_global_active[-1] if _global_active else None)


def log_metric(name: str, value: float, step: int | None = None) -> None:
    r = active_run()
    if r is None:
        raise RuntimeError("no active run; use `with researchvc.start_run(...)`")
    r.log_metric(name, value, step)


def log_metrics(metrics: dict[str, Any], step: int | None = None) -> None:
    r = active_run()
    if r is None:
        raise RuntimeError("no active run")
    r.log_metrics(metrics, step)
