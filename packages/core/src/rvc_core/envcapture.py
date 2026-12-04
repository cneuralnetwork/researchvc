"""Environment and provenance capture for experiment runs.

Privacy rules:

* Environment variables are captured **only** from an explicit allowlist, and even
  allowlisted names are dropped if they look like secrets.
* Captured text (stdout/stderr/command lines) passes through ``redact`` which masks common
  credential formats.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

ENV_ALLOWLIST = {
    "CUDA_VISIBLE_DEVICES", "PYTHONHASHSEED", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
    "CUBLAS_WORKSPACE_CONFIG", "TF_DETERMINISTIC_OPS", "TF_CUDNN_DETERMINISTIC", "TOKENIZERS_PARALLELISM",
    "HF_DATASETS_OFFLINE", "TRANSFORMERS_OFFLINE", "HF_HUB_OFFLINE", "WANDB_MODE", "CONDA_DEFAULT_ENV",
    "SLURM_JOB_ID", "SLURM_JOB_NAME", "SLURM_NTASKS", "SLURM_GPUS", "WORLD_SIZE", "LOCAL_RANK", "RANK",
    "NCCL_DEBUG", "XLA_FLAGS", "JAX_PLATFORMS", "PYTORCH_CUDA_ALLOC_CONF",
}
_SECRETISH = re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL|AUTH|COOKIE|SESSION|PRIVATE)", re.I)

_REDACTIONS = [
    (re.compile(r"sk-(?:proj-|ant-)?[A-Za-z0-9_\-]{16,}"), "sk-***REDACTED***"),
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "gh*_***REDACTED***"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "github_pat_***REDACTED***"),
    (re.compile(r"hf_[A-Za-z0-9]{20,}"), "hf_***REDACTED***"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "AKIA***REDACTED***"),
    (re.compile(r"xox[abpr]-[A-Za-z0-9-]{10,}"), "xox*-***REDACTED***"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{30,}"), "AIza***REDACTED***"),
    (re.compile(r"rvc_pat_[A-Za-z0-9]{20,}"), "rvc_pat_***REDACTED***"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"), "***REDACTED PRIVATE KEY***"),
    (re.compile(r"(?i)((?:api[_-]?key|token|secret|password|passwd)\s*[=:]\s*)([^\s'\"]{6,})"), r"\1***REDACTED***"),
    (re.compile(r"(?i)(authorization:\s*bearer\s+)[A-Za-z0-9._\-]+"), r"\1***REDACTED***"),
    (re.compile(r"(?i)(https?://)[^/\s:@]+:[^/\s@]+@"), r"\1***:***@"),
]

LOCKFILES = ["uv.lock", "poetry.lock", "Pipfile.lock", "requirements.txt", "requirements-dev.txt",
             "environment.yml", "environment.yaml", "conda-lock.yml", "pyproject.toml", "setup.cfg",
             "package-lock.json", "renv.lock", "Manifest.toml"]


def redact(text: str) -> str:
    for rx, rep in _REDACTIONS:
        text = rx.sub(rep, text)
    return text


def redact_argv(argv: list[str]) -> list[str]:
    out, mask_next = [], False
    for a in argv:
        if mask_next:
            out.append("***REDACTED***")
            mask_next = False
            continue
        if re.match(r"^--?[\w-]*(key|token|secret|password)[\w-]*$", a, re.I):
            out.append(a)
            mask_next = True
            continue
        out.append(redact(a))
    return out


def capture_env(extra_allow: list[str] | None = None) -> dict:
    allow = ENV_ALLOWLIST | set(extra_allow or [])
    out = {}
    for k in sorted(allow):
        if k in os.environ and not _SECRETISH.search(k):
            out[k] = redact(os.environ[k])
    if "VIRTUAL_ENV" in os.environ:
        out["VIRTUAL_ENV_NAME"] = Path(os.environ["VIRTUAL_ENV"]).name
    return out


def _run(cmd: list[str], timeout: float = 10.0, cwd: Path | None = None) -> str | None:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def capture_git(cwd: Path) -> dict | None:
    if not shutil.which("git"):
        return None
    top = _run(["git", "rev-parse", "--show-toplevel"], cwd=cwd)
    if not top:
        return None
    sha = _run(["git", "rev-parse", "HEAD"], cwd=cwd)
    porcelain = _run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=cwd) or ""
    diff = _run(["git", "diff", "HEAD"], cwd=cwd, timeout=30) if porcelain else ""
    info = {
        "root": top, "commit": sha, "branch": _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=cwd),
        "dirty": bool(porcelain), "dirty_files": porcelain.splitlines()[:200],
        "remote": re.sub(r"//[^/@]+@", "//", _run(["git", "config", "--get", "remote.origin.url"], cwd=cwd) or "") or None,
    }
    if diff:
        info["diff_sha256"] = hashlib.sha256(diff.encode()).hexdigest()
        info["diff"] = redact(diff[:2_000_000])
    return info


def capture_python_packages(python: str | None) -> dict:
    """Installed distributions of the interpreter that ran the experiment (best effort)."""
    exe = python or sys.executable
    code = ("import importlib.metadata as m, json, sys, platform;"
            "print(json.dumps({'python': sys.version.split()[0], 'implementation': platform.python_implementation(),"
            "'packages': sorted({(d.metadata['Name'] or '').lower()+'=='+d.version for d in m.distributions() "
            "if d.metadata['Name']})}))")
    out = _run([exe, "-c", code], timeout=30)
    if not out:
        return {"python": None, "packages": [], "note": f"could not query interpreter {exe}"}
    try:
        return json.loads(out.splitlines()[-1])
    except json.JSONDecodeError:
        return {"python": None, "packages": []}


def capture_gpu() -> dict:
    info: dict = {"gpus": [], "cuda_version": None, "driver_version": None}
    if shutil.which("nvidia-smi"):
        q = _run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version,uuid", "--format=csv,noheader"])
        if q:
            for line in q.splitlines():
                parts = [p.strip() for p in line.split(",")]
                if len(parts) >= 3:
                    info["gpus"].append({"name": parts[0], "memory": parts[1]})
                    info["driver_version"] = parts[2]
        smi = _run(["nvidia-smi"])
        if smi:
            m = re.search(r"CUDA Version:\s*([\d.]+)", smi)
            if m:
                info["cuda_version"] = m.group(1)
    if shutil.which("nvcc"):
        v = _run(["nvcc", "--version"])
        if v:
            m = re.search(r"release ([\d.]+)", v)
            if m:
                info["nvcc_version"] = m.group(1)
    return info


def capture_hardware() -> dict:
    mem = None
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    mem = int(line.split()[1]) * 1024
                    break
    except OSError:
        pass
    cpu_model = None
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    cpu_model = line.split(":", 1)[1].strip()
                    break
    except OSError:
        cpu_model = platform.processor() or None
    return {"os": platform.system(), "os_release": platform.release(), "platform": platform.platform(),
            "machine": platform.machine(), "cpu_count": os.cpu_count(), "cpu_model": cpu_model,
            "memory_bytes": mem, "hostname_hash": hashlib.sha256(platform.node().encode()).hexdigest()[:12]}


def capture_lockfiles(*dirs: Path) -> list[dict]:
    out, seen = [], set()
    for d in dirs:
        for name in LOCKFILES:
            p = d / name
            if p.is_file() and p.resolve() not in seen:
                seen.add(p.resolve())
                out.append({"path": str(p), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                            "size": p.stat().st_size})
    return out


_SEED_ARG = re.compile(r"^--?(?:random[-_]?)?seed(?:=(\d+))?$")


def detect_seeds(argv: list[str], config: dict | None = None) -> dict:
    seeds: dict = {}
    for i, a in enumerate(argv):
        m = _SEED_ARG.match(a)
        if m:
            v = m.group(1) or (argv[i + 1] if i + 1 < len(argv) else None)
            if v is not None and str(v).lstrip("-").isdigit():
                seeds["argv"] = int(v)
    if config:
        for k, v in _walk(config):
            if "seed" in k.lower() and isinstance(v, int) and not isinstance(v, bool):
                seeds[f"config.{k}"] = v
    if "PYTHONHASHSEED" in os.environ:
        seeds["PYTHONHASHSEED"] = os.environ["PYTHONHASHSEED"]
    return seeds


def _walk(d: dict, prefix: str = ""):
    for k, v in d.items():
        key = f"{prefix}.{k}" if prefix else str(k)
        if isinstance(v, dict):
            yield from _walk(v, key)
        else:
            yield key, v
