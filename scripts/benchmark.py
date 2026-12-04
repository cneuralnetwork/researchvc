#!/usr/bin/env python
"""Measure core engine performance on synthetic workloads. Prints JSON; nothing is assumed.

    uv run python scripts/benchmark.py [--files 20000] [--big-mb 512] [--runs 2000]
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import tempfile
import time
from pathlib import Path


def timed(fn):
    t = time.perf_counter()
    out = fn()
    return round(time.perf_counter() - t, 3), out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--files", type=int, default=20000)
    ap.add_argument("--big-mb", type=int, default=512)
    ap.add_argument("--runs", type=int, default=2000)
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    os.environ["RVC_NO_FSYNC"] = "1"
    os.environ["RVC_AUTHOR_NAME"] = "bench"
    from rvc_core import research as R
    from rvc_core.maintenance import fsck
    from rvc_core.repo import Repository

    root = Path(tempfile.mkdtemp(prefix="rvc-bench-"))
    res: dict = {"machine": {"python": platform.python_version(), "cpu": os.cpu_count(), "platform": platform.platform()},
                 "params": vars(a)}
    try:
        os.chdir(root)
        repo = Repository.init(root)
        # many small files
        t0 = time.perf_counter()
        for i in range(a.files):
            d = root / "src" / f"d{i % 200}"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"f{i}.txt").write_text(f"file {i}\n" * 4)
        res["write_files_s"] = round(time.perf_counter() - t0, 3)
        res["add_files_s"], _ = timed(lambda: repo.add(["."]))
        res["commit_files_s"], c1 = timed(lambda: repo.commit("many files"))
        res["status_clean_s"], _ = timed(lambda: repo.status())
        res["status_clean_second_s"], _ = timed(lambda: repo.status())
        (root / "src/d0/f0.txt").write_text("changed\n")
        res["status_one_change_s"], st = timed(lambda: repo.status())
        assert st.modified == ["src/d0/f0.txt"]
        repo.add(["src/d0/f0.txt"])
        res["commit_one_change_s"], c2 = timed(lambda: repo.commit("one change"))
        res["checkout_back_s"], _ = timed(lambda: repo.checkout(c1, detach=True))
        repo.checkout("main")
        # large file streaming hash/store
        big = root / "ckpt.bin"
        with open(big, "wb") as f:
            chunk = os.urandom(1024 * 1024)
            for _ in range(a.big_mb):
                f.write(chunk)
        repo.config_set("core.large_file_threshold", 1 << 40)
        t, _ = timed(lambda: repo.add(["ckpt.bin"]))
        res["add_large_file_s"] = t
        res["large_file_MBps"] = round(a.big_mb / t, 1) if t else None
        # research graph scale
        t0 = time.perf_counter()
        ds, _ = repo.stage_entity("dataset", {"name": "d"})
        prev = None
        for i in range(a.runs):
            rid, _ = repo.stage_entity("run", {"name": f"r{i}", "status": "succeeded",
                                              "metrics": {"acc": {"last": i / a.runs}}})
            repo.stage_edge("USES", rid, ds)
            if i % 4 == 0:
                cid = R.add_claim(repo, f"Result {i} reaches {i / a.runs * 100:.1f}% accuracy", category="quantitative")
                repo.stage_edge("SUPPORTS", rid, cid)
            prev = rid
        res["stage_graph_s"] = round(time.perf_counter() - t0, 3)
        res["commit_graph_s"], _ = timed(lambda: repo.commit("graph"))
        res["load_graph_s"], g = timed(lambda: repo.load_graph("HEAD"))
        res["graph_nodes"], res["graph_edges"] = len(g.nodes), len(g.edges)
        res["descendants_of_dataset_s"], d = timed(lambda: g.descendants(ds))
        res["descendants_count"] = len(d)
        from rvc_intel.audit import run_audit

        res["audit_s"], f = timed(lambda: run_audit(repo, "HEAD"))
        res["audit_findings"] = len(f)
        res["fsck_s"], rep = timed(lambda: fsck(repo))
        res["fsck_objects"] = rep.checked
        res["repo_size_MB"] = round(sum(p.stat().st_size for p in (root / ".rvc").rglob("*") if p.is_file()) / 1e6, 1)
        _ = prev
    finally:
        os.chdir("/")
        if not a.keep:
            shutil.rmtree(root, ignore_errors=True)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
