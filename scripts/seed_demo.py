#!/usr/bin/env python
"""Build the synthetic multilingual-QA demonstration repository (and optionally push it).

    uv run python scripts/seed_demo.py [--dest var/demo/multilingual-qa] [--server http://localhost:8000]

All data and results are SYNTHETIC. The script drives the real engine (runs are executed
through the experiment wrapper and the SDK), so the resulting history is exactly what a
researcher would produce with the CLI. It is deterministic up to wall-clock run timings.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import struct
import subprocess
import sys
import zlib
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "examples" / "nlp-benchmark"
clock = datetime(2026, 9, 1, 9, 0, 0)


def tick(hours: float = 3) -> None:
    global clock
    clock += timedelta(hours=hours)
    os.environ["RVC_FIXED_TIME"] = clock.strftime("%Y-%m-%dT%H:%M:%SZ")


def png(path: Path, w: int = 32, h: int = 16) -> None:
    row = bytes(v for x in range(w) for v in (30 + x * 6, 110, 200 - x * 4))
    raw = b"".join(b"\x00" + row for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def git(dest: Path, *args: str) -> None:
    if shutil.which("git"):
        env = {**os.environ, "GIT_AUTHOR_NAME": "Demo Researcher", "GIT_AUTHOR_EMAIL": "demo@example.org",
               "GIT_COMMITTER_NAME": "Demo Researcher", "GIT_COMMITTER_EMAIL": "demo@example.org",
               "GIT_AUTHOR_DATE": clock.isoformat(), "GIT_COMMITTER_DATE": clock.isoformat()}
        subprocess.run(["git", *args], cwd=dest, check=True, capture_output=True, env=env)


def fill(dest: Path, values: dict) -> None:
    for rel in ("paper/main.tex", "paper/sections/results.tex"):
        t = (TEMPLATE / rel).read_text()
        for k, v in values.items():
            t = t.replace("{{" + k + "}}", str(v))
        (dest / rel).write_text(t)


def line_of(dest: Path, rel: str, needle: str) -> int:
    for i, line in enumerate((dest / rel).read_text().splitlines(), 1):
        if needle in line:
            return i
    raise ValueError(needle)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dest", default=str(ROOT / "var" / "demo" / "multilingual-qa"))
    ap.add_argument("--server", help="Also push to this ResearchVC server (registers a demo user if needed)")
    ap.add_argument("--email", default="demo@example.org")
    ap.add_argument("--password", default="demo-password-123")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()

    os.environ.setdefault("RVC_NO_FSYNC", "1")
    os.environ["RVC_AUTHOR_NAME"] = "Demo Researcher"
    os.environ["RVC_AUTHOR_EMAIL"] = a.email
    from rvc_core import research as R
    from rvc_core.datasets import register_dataset
    from rvc_core.merge import Merger
    from rvc_core.releases import create_release
    from rvc_core.repo import Repository
    from rvc_core.runs import execute_run
    from rvc_intel.manuscripts import register_manuscript

    dest = Path(a.dest).resolve()
    if dest.exists():
        if not a.force:
            sys.exit(f"{dest} exists; pass --force to rebuild")
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for p in ("train.py", "configs/base.json", "scripts/make_data.py", "paper/refs.bib", "paper/sections/intro.tex",
              "README.md"):
        (dest / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TEMPLATE / p, dest / p)
    (dest / ".gitignore").write_text(".rvc/\nresults/\ndata/\n__pycache__/\n")
    (dest / "uv.lock").write_text("# synthetic lockfile placeholder for the demo\n")
    os.chdir(dest)
    tick(0)
    git(dest, "init", "-q", "-b", "main")
    git(dest, "add", "-A")
    git(dest, "commit", "-qm", "Synthetic training code")
    repo = Repository.init(dest, project_name="multilingual-qa")
    repo.config_set("user.name", "Demo Researcher")
    repo.config_set("user.email", a.email)
    py = sys.executable

    def run(method: str, seed: int, hyp: str | None = None):
        tick(1)
        res = execute_run(repo, [py, "train.py", "--method", method, "--seed", str(seed)], name=method,
                          datasets=["mlqa-indic"], config_files=["configs/base.json"], hypothesis=hyp, group=method,
                          echo=False, capture_packages=False)
        return res["run"], repo.entity_head(res["run"])["data"]["metrics"]

    # ---------------------------------------------------------------- 1. setup + dataset v1
    subprocess.run([py, "scripts/make_data.py", "v1"], check=True)
    tick()
    register_dataset(repo, ["data"], name="mlqa-indic", key="id", label="label", source="synthetic generator",
                     license="CC0 (synthetic)", description="Synthetic Indic QA benchmark (bn/hi/ml). Not real data.")
    repo.add(["train.py", "configs", "scripts", "README.md", "uv.lock", ".gitignore"])
    h1 = R.add_hypothesis(repo, "Language-specific reward normalization improves cross-lingual transfer",
                          title="Reward normalization improves transfer", rationale="Reward scales differ by language")
    h2 = R.add_hypothesis(repo, "Character-level tokenization improves Malayalam QA",
                          title="Char tokenization helps Malayalam", rationale="Rich morphology")
    q = repo.stage_entity("research_question", {"title": "How to transfer QA ability to low-resource Indic languages?"},
                          slug="indic-transfer")[0]
    repo.stage_edge("BELONGS_TO", h1, q)
    repo.stage_edge("BELONGS_TO", h2, q)
    R.add_note(repo, "Synthetic data: 60 test examples in v1 across bn/hi/ml. Using exact match as the metric.",
               title="Benchmark setup", tags=["setup"])
    tick()
    repo.commit("Set up synthetic MLQA-Indic benchmark and hypotheses")

    # ---------------------------------------------------------------- 2. baseline + method on v1
    R.set_hypothesis_status(repo, h1, "investigating", "running baseline and normalized variants")
    base, norm = {}, {}
    for s in (1, 2, 3):
        base[s] = run("baseline", s)
    for s in (1, 2, 3):
        norm[s] = run("normalized", s, h1)
    tick()
    repo.commit("Evaluate reward normalization on dataset v1 (3 seeds each)")

    def pct(m, k):
        return f"{m[k]['last'] * 100:.1f}"

    nb, bb = norm[1][1], base[1][1]
    v1 = {"ABS_BN": pct(nb, "accuracy_bn"), "RES_BN": pct(nb, "accuracy_bn"), "BASE_BN": pct(bb, "accuracy_bn"),
          "BASE_HI": pct(bb, "accuracy_hi"), "BASE_ML": pct(bb, "accuracy_ml"), "RES_HI": pct(nb, "accuracy_hi"),
          "RES_ML": pct(nb, "accuracy_ml"), "HI_NOTE": "within seed variance", "DATA_VER": "v1", "EXTRA": ""}
    fill(dest, v1)
    png(dest / "paper/figures/accuracy.png")
    tick()
    ms = register_manuscript(repo, "paper/main.tex", title="Language-Specific Reward Normalization", venue="ACL (demo)")
    fig, _ = repo.stage_entity("figure", {"title": "Accuracy by language", "path": "paper/figures/accuracy.png",
                                          "label": "fig:accuracy", "blob": repo.index.get("paper/figures/accuracy.png").blob},
                               slug="fig-accuracy")
    repo.stage_edge("PRODUCED_BY", fig, norm[1][0])
    tab, _ = repo.stage_entity("table", {"title": "Main results", "label": "tab:main", "path": "paper/sections/results.tex"},
                               slug="tab-main")
    repo.stage_edge("DERIVED_FROM", tab, norm[1][0])
    repo.stage_edge("DERIVED_FROM", tab, base[1][0])
    rl = "paper/sections/results.tex"
    c_main = R.add_claim(repo, f"LangNorm reaches {v1['RES_BN']}% accuracy on Bengali, outperforming the baseline at "
                               f"{v1['BASE_BN']}%.", category="comparative",
                         source={"path": rl, "line": line_of(dest, rl, "reaches"), "section": "2.1"})
    R.link_evidence(repo, c_main, norm[1][0], metric="accuracy_bn", quoted_value=float(v1["RES_BN"]), scale=100, decimals=1)
    R.link_evidence(repo, c_main, base[1][0], metric="accuracy_bn", quoted_value=float(v1["BASE_BN"]), scale=100, decimals=1)
    c_abs = R.add_claim(repo, f"LangNorm reaches {v1['ABS_BN']}% accuracy on Bengali.", category="quantitative",
                        source={"path": "paper/main.tex", "line": line_of(dest, "paper/main.tex", "reaches")})
    R.link_evidence(repo, c_abs, norm[1][0], metric="accuracy_bn", quoted_value=float(v1["ABS_BN"]), scale=100, decimals=1)
    c_gen = R.add_claim(repo, "The improvement holds consistently across all languages.", category="generalization",
                        source={"path": rl, "line": line_of(dest, rl, "consistently")})
    R.link_evidence(repo, c_gen, norm[1][0])
    repo.stage_edge("REFERENCES", ms, tab)
    R.add_decision(repo, "Use exact match instead of token F1", context="F1 rewarded partial spans on short answers",
                   alternatives=["token F1", "exact match"], rationale="Exact match is stricter and standard for MLQA",
                   evidence=[base[1][0]])
    R.set_hypothesis_status(repo, h1, "supported", "LangNorm > baseline on bn across 3 seeds (synthetic)")
    tick()
    repo.commit("Draft manuscript with v1 results; link claims to evidence")
    tick(1)
    create_release(repo, "initial-submission", kind="submission", message="ACL submission (synthetic demo)")
    repo.commit("Record initial submission release")

    # ---------------------------------------------------------------- 3. failed direction on a branch
    tick(24)
    repo.switch_new("experiments/char-tokenizer")
    R.set_hypothesis_status(repo, h2, "investigating", "trying char-level tokenizer")
    ct1 = run("char-tokenizer", 1, h2)
    ct2 = run("char-tokenizer", 2, h2)
    R.link_run_to_hypothesis(repo, ct1[0], h2, "contradicts")
    R.set_hypothesis_status(repo, h2, "abandoned", "Malayalam accuracy dropped; seed 2 diverged")
    R.add_decision(repo, "Abandon character-level tokenization", context="Two runs: one worse, one diverged",
                   alternatives=["keep subword tokenizer", "char-level tokenizer"],
                   rationale="Malayalam accuracy fell below baseline and training was unstable",
                   evidence=[ct1[0], ct2[0]])
    tick()
    repo.commit("Try character-level tokenization (negative result)")
    tick()
    repo.checkout("main")
    Merger(repo).merge("experiments/char-tokenizer", message="Merge negative result: char-level tokenization",
                       no_ff=True)

    # ---------------------------------------------------------------- 4. reviews
    tick(24 * 20)
    r1 = R.add_review_comment(repo, "Please report variance across random seeds for the main table.", reviewer="Reviewer 1",
                              release="initial-submission", section="2.1", severity="minor", about=[tab])
    r2 = R.add_review_comment(repo, "The v1 test set appears to contain label noise and examples that also occur in the "
                                    "training data. Please re-evaluate on a cleaned split.", reviewer="Reviewer 2",
                              release="initial-submission", section="2", severity="major", about=["dataset:mlqa-indic"])
    tick()
    repo.commit("Record reviewer comments on the initial submission")

    # ---------------------------------------------------------------- 5. rebuttal branch: dataset v2 + reruns
    tick(24)
    repo.switch_new("rebuttal/reviewer-2")
    subprocess.run([py, "scripts/make_data.py", "v2"], check=True)
    tick()
    register_dataset(repo, ["data"], name="mlqa-indic", key="id", label="label", source="synthetic generator",
                     license="CC0 (synthetic)", description="v2: cleaned labels, removed train/test leakage, more examples.")
    R.add_decision(repo, "Re-evaluate all methods on dataset v2", context="Reviewer 2 identified leakage and label noise",
                   rationale="Results on v1 are not comparable with a cleaned test set", related=[r2])
    tick()
    repo.commit("Register cleaned dataset v2")
    nb2, bb2 = {}, {}
    for s in (1, 2, 3):
        bb2[s] = run("baseline", s)
    for s in (1, 2, 3):
        nb2[s] = run("normalized", s, h1)
    n2, b2 = nb2[1][1], bb2[1][1]
    v2 = {"ABS_BN": pct(n2, "accuracy_bn"), "RES_BN": v1["RES_BN"],  # ← deliberately stale sentence (still v1)
          "BASE_BN": pct(b2, "accuracy_bn"), "BASE_HI": pct(b2, "accuracy_hi"), "BASE_ML": pct(b2, "accuracy_ml"),
          "RES_HI": pct(n2, "accuracy_hi"), "RES_ML": pct(n2, "accuracy_ml"), "HI_NOTE": "within seed variance",
          "DATA_VER": "v2", "EXTRA": "We report results for seed 1; variance across three seeds is shown in the appendix."}
    fill(dest, v2)
    # the table row must show the v2 number even though the prose sentence was not updated
    t = (dest / rl).read_text().replace(f"\\method & {v1['RES_BN']}", f"\\method & {pct(n2, 'accuracy_bn')}")
    (dest / rl).write_text(t)
    repo.add(["paper"])
    # claims now point at the v2 evidence; the main-results sentence still quotes the v1 number → stale
    repo.update_entity(c_abs, text=f"LangNorm reaches {v2['ABS_BN']}% accuracy on Bengali.", values=[])
    R.link_evidence(repo, c_abs, nb2[1][0], metric="accuracy_bn", quoted_value=float(v2["ABS_BN"]), scale=100, decimals=1)
    repo.remove_edge("SUPPORTS", norm[1][0], c_abs)
    repo.update_entity(c_main, values=[])
    R.link_evidence(repo, c_main, nb2[1][0], metric="accuracy_bn", quoted_value=float(v1["RES_BN"]), scale=100, decimals=1)
    R.link_evidence(repo, c_main, bb2[1][0], metric="accuracy_bn", quoted_value=float(v2["BASE_BN"]), scale=100, decimals=1)
    repo.remove_edge("SUPPORTS", norm[1][0], c_main)
    repo.remove_edge("SUPPORTS", base[1][0], c_main)
    R.add_rebuttal(repo, r1, "Added three seeds per method; variance reported in the appendix.", changes=[tab])
    R.add_rebuttal(repo, r2, "Re-evaluated all methods on the cleaned dataset v2 (105 test examples, leakage removed).",
                   changes=["dataset:mlqa-indic"])
    tick()
    repo.commit("Rebuttal: re-run on dataset v2 and update manuscript")
    tick(2)
    repo.checkout("main")
    Merger(repo).merge("rebuttal/reviewer-2")
    tick(1)
    create_release(repo, "revised-submission", kind="revision", message="Revised submission after rebuttal (synthetic)")
    repo.commit("Record revised submission release")

    from rvc_intel.audit import run_audit

    findings = run_audit(repo, "HEAD")
    summary = {"path": str(dest), "head": repo.head_commit(), "branches": [b for b, _ in repo.branches()],
               "runs": len(repo.find_entities("run")), "findings": {}}
    for f in findings:
        summary["findings"][f.code] = summary["findings"].get(f.code, 0) + 1
    if a.server:
        summary["server"] = push_to_server(repo, a)
    print(json.dumps(summary, indent=2))


def push_to_server(repo, a) -> dict:
    import httpx

    from rvc_core import sync

    s = a.server.rstrip("/")
    c = httpx.Client(timeout=60)
    r = c.post(f"{s}/api/v1/auth/login", json={"email": a.email, "password": a.password})
    if r.status_code != 200:
        r = c.post(f"{s}/api/v1/auth/register", json={"email": a.email, "name": "Demo Researcher",
                                                        "password": a.password})
        r.raise_for_status()
    tok = r.json()["token"]
    H = {"Authorization": f"Bearer {tok}"}
    orgs = c.get(f"{s}/api/v1/organizations", headers=H).json()
    if not any(o["slug"] == "demo-lab" for o in orgs):
        c.post(f"{s}/api/v1/organizations", json={"slug": "demo-lab", "name": "Demo Lab"}, headers=H).raise_for_status()
    r = c.post(f"{s}/api/v1/organizations/demo-lab/projects", json={"slug": "multilingual-qa",
               "name": "Multilingual QA (synthetic demo)", "description": "Synthetic demonstration project"}, headers=H)
    if r.status_code not in (201, 409):
        r.raise_for_status()
    url = f"{s}/api/v1/sync/demo-lab/multilingual-qa"
    repo.config.setdefault("remote", {})["origin"] = {"url": url}
    repo.save_config()
    os.environ["RVC_TOKEN"] = tok
    out = {}
    for b, _ in repo.branches():
        res = sync.push(repo, "origin", [b], tags=True)
        out[b] = {"pushed": len(res["pushed"]), "rejected": res["rejected"]}
    return {"url": url, "login": a.email, "branches": out}


if __name__ == "__main__":
    main()
