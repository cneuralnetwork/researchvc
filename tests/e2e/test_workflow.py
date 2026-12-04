"""Acceptance workflow (spec §26/§32): real `rvc` CLI processes against a real API server process."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

BIN = Path(sys.executable).parent
RVC = str(BIN / "rvc")


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    d = tmp_path_factory.mktemp("server")
    port = free_port()
    env = {**os.environ, "RVC_DATABASE_URL": os.environ.get("RVC_TEST_DATABASE_URL") or f"sqlite:///{d}/rvc.db",
           "RVC_STORAGE_PATH": str(d / "storage"), "RVC_INLINE_JOBS": "true",
           "RVC_SECRET_KEY": "e2e-secret-key-0123456789abcdef", "RVC_PUBLIC_URL": f"http://127.0.0.1:{port}"}
    if env["RVC_DATABASE_URL"].startswith("postgresql"):
        subprocess.run([sys.executable, "-c", "from rvc_api.db import Base, engine; import rvc_api.models;"
                        "Base.metadata.drop_all(engine()); Base.metadata.create_all(engine())"], env=env, check=True)
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "rvc_api.main:app", "--port", str(port), "--log-level",
                             "warning"], env=env, stdout=subprocess.DEVNULL, stderr=open(d / "api.log", "w"))
    base = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if httpx.get(f"{base}/health").status_code == 200:
                break
        except httpx.HTTPError:
            time.sleep(0.1)
    else:
        proc.kill()
        pytest.fail("API did not start: " + (d / "api.log").read_text())
    yield base
    proc.terminate()
    proc.wait(10)


def rvc(cwd: Path, *args: str, check: bool = True, env: dict | None = None) -> dict | list:
    e = {**os.environ, "RVC_NO_FSYNC": "1", **(env or {})}
    r = subprocess.run([RVC, "--json", *args], cwd=cwd, capture_output=True, text=True, env=e, timeout=120)
    if check and r.returncode != 0:
        raise AssertionError(f"rvc {' '.join(args)} failed ({r.returncode}):\n{r.stdout}\n{r.stderr}")
    try:
        return json.loads(r.stdout) if r.stdout.strip() else {}
    except json.JSONDecodeError:
        return {"raw": r.stdout, "code": r.returncode}


def test_full_research_workflow(api, tmp_path):
    work = tmp_path / "study"
    work.mkdir()
    # an existing research repository (Git) gets ResearchVC alongside it
    subprocess.run(["git", "init", "-q"], cwd=work, check=True)
    (work / "train.py").write_text(
        "import json, sys, os\n"
        "import researchvc as rvc\n"
        "method = sys.argv[1]\n"
        "acc = {'baseline': 0.670, 'normalized': 0.712}[method]\n"
        "with rvc.start_run(method, config={'seed': 1, 'method': method}) as run:\n"
        "    run.log_dataset('data/eval.jsonl')\n"
        "    run.log_metric('accuracy', acc)\n"
        "os.makedirs('results', exist_ok=True)\n"
        "json.dump({'accuracy': acc}, open(f'results/{method}.results.json', 'w'))\n")
    subprocess.run(["git", "add", "-A"], cwd=work, check=True)
    subprocess.run(["git", "-c", "user.email=e@x", "-c", "user.name=E", "commit", "-qm", "code"], cwd=work, check=True)
    env = {"RVC_AUTHOR_NAME": "E2E Researcher", "RVC_AUTHOR_EMAIL": "e2e@example.org"}

    # 1. initialize
    assert rvc(work, "init", env=env)["git_detected"] is True
    # 2. add dataset + manuscript
    (work / "data").mkdir()
    (work / "data/eval.jsonl").write_text("".join(json.dumps({"id": i, "q": f"q{i}"}) + "\n" for i in range(20)))
    (work / "paper").mkdir()
    (work / "paper/main.tex").write_text("\\section{Results}\nOur method reaches 71.2\\% accuracy.\n")
    ds = rvc(work, "dataset", "add", "data/eval.jsonl", "--name", "eval", "--key", "id", env=env)
    assert ds["records"] == 20
    rvc(work, "manuscript", "add", "paper/main.tex", env=env)
    # 3. hypothesis
    hyp = rvc(work, "hypothesis", "add", "Reward normalization improves accuracy", env=env)["hypothesis"]
    # 4-5. baseline experiment with provenance
    base = rvc(work, "run", "--name", "baseline", "-d", "eval", "--no-packages", "--", sys.executable, "train.py",
               "baseline", env=env)
    assert base["status"] == "succeeded" and base["metrics"]["accuracy"] == 0.67
    # 6. research commit
    c1 = rvc(work, "commit", "-m", "Baseline on eval", env=env)["commit"]
    # 7. alternative branch
    rvc(work, "branch", "create", "alternative-rewards", "--switch", env=env)
    # 8. modified experiment
    meth = rvc(work, "run", "--name", "normalized", "-d", "eval", "--hypothesis", hyp, "--no-packages", "--",
               sys.executable, "train.py", "normalized", env=env)
    assert meth["status"] == "succeeded"
    # 10. link a manuscript claim to the result
    claim = rvc(work, "claim", "add", "Our method reaches 71.2% accuracy.", "--category", "quantitative",
                "--source", "paper/main.tex:2", "--evidence", meth["run"], "--metric", "accuracy", "--value", "71.2",
                env=env)["claim"]
    c2 = rvc(work, "commit", "-m", "Normalized rewards + claim", env=env)["commit"]
    # 9. compare experiments + research states
    cmp = rvc(work, "experiments", "compare", base["run"], meth["run"], env=env)
    assert cmp["metrics"]["accuracy"] == {base["run"]: 0.67, meth["run"]: 0.712}
    sd = rvc(work, "diff", c1, c2, "--semantic", env=env)
    assert [r["name"] for r in sd["runs"]["added"]] == ["normalized"]
    assert rvc(work, "audit", env=env) == []  # consistent so far (exit 0, no findings at error level)
    # 11. deliberately stale result: re-run produces a new value, manuscript still says 71.2
    (work / "train.py").write_text((work / "train.py").read_text().replace("0.712", "0.738"))
    meth2 = rvc(work, "run", "--name", "normalized-v2", "-d", "eval", "--no-packages", "--", sys.executable,
                "train.py", "normalized", env=env)
    rvc(work, "claim", "link", claim, meth2["run"], "--metric", "accuracy", "--value", "71.2", "--scale", "100",
        "--decimals", "1", env=env)
    findings = rvc(work, "audit", check=False, env=env)
    stale = [f for f in findings if f["code"] == "stale_metric"]
    assert stale and stale[0]["tier"] == "deterministic" and "73.8" in stale[0]["explanation"]
    rvc(work, "commit", "-m", "Re-run normalized rewards", env=env)
    rvc(work, "switch", "main", env=env)
    merged = rvc(work, "merge", "alternative-rewards", env=env)
    assert merged["status"] == "fast_forward"
    # 14. immutable submission release
    rel = rvc(work, "release", "create", "acl-submission", "--kind", "submission", env=env)
    rvc(work, "commit", "-m", "Record release", env=env)
    again = rvc(work, "release", "create", "acl-submission", check=False, env=env)
    assert again.get("error") == "immutable"
    # 12. synchronize with the cloud
    tok = httpx.post(f"{api}/api/v1/auth/register", json={"email": "e2e@example.org", "name": "E2E",
                                                          "password": "a long enough password"}).json()
    org = tok["organization"]
    H = {"Authorization": f"Bearer {tok['token']}"}
    httpx.post(f"{api}/api/v1/organizations/{org}/projects", json={"slug": "study", "name": "Study"},
               headers=H).raise_for_status()
    url = f"{api}/api/v1/sync/{org}/study"
    rvc(work, "remote", "add", "origin", url, env=env)
    push = rvc(work, "push", "origin", "main", env={**env, "RVC_TOKEN": tok["token"]})
    assert push["pushed"] and not push["rejected"]
    # 13. inspect the project through the API used by the web application
    P = f"{api}/api/v1/projects/{org}/study"
    g = httpx.get(f"{P}/graph", headers=H).json()
    types = {n["type"] for n in g["nodes"]}
    assert {"run", "dataset", "claim", "hypothesis", "manuscript", "release"} <= types
    nb = httpx.get(f"{P}/graph/neighborhood", params={"entity": claim, "depth": 3, "direction": "dependencies"},
                   headers=H).json()
    assert "dataset:eval" in {n["id"] for n in nb["nodes"]}
    audits = httpx.get(f"{P}/audits", headers=H).json()["findings"]
    assert any(f["code"] == "stale_metric" for f in audits)
    rels = httpx.get(f"{P}/releases", headers=H).json()
    assert rels[0]["name"] == "acl-submission" and rels[0]["id"] == rel["id"]
    # 15. clone into a clean directory
    clone_dir = tmp_path / "clone"
    rvc(tmp_path, "clone", url, str(clone_dir), "--token", tok["token"], env={**env, "RVC_CONFIG_HOME": str(tmp_path / "cfg")})
    # 16. restored tracked state matches the original
    orig = rvc(work, "show", "HEAD", env=env)
    cl = rvc(clone_dir, "show", "HEAD", env=env)
    assert orig["id"] == cl["id"] and orig["manifest"] == cl["manifest"] and orig["graph_snapshot"] == cl["graph_snapshot"]
    tracked = rvc(work, "status", env=env)
    assert "train.py" in tracked["untracked"]  # code lives in Git; commits reference it via code_refs
    for p in ("data/eval.jsonl", "paper/main.tex", "results/normalized.results.json"):
        assert (clone_dir / p).read_bytes() == (work / p).read_bytes()
    assert not (clone_dir / "train.py").exists()
    assert orig["code_refs"][0]["commit"] == cl["code_refs"][0]["commit"]
    assert rvc(clone_dir, "fsck", env=env)["ok"] is True
    rep = rvc(clone_dir, "reproduce", meth["run"], env=env)
    assert rep["exact_reproducibility"] == "not demonstrated" and rep["code"]["git_commit"]
    # history immutability: the first commit is unchanged and still resolvable in the clone
    assert rvc(clone_dir, "show", c1, env=env)["id"] == c1
