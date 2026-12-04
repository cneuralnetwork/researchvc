"""Integration adapters (mocked HTTP), SDK behaviour, bundles, CLI JSON contract."""

import json
import subprocess
import sys
import threading
from pathlib import Path

import httpx
import pytest

from rvc_integrations import (
    GitHub,
    HuggingFace,
    MLflow,
    WandB,
    import_dvc,
    import_runs,
    verify_github_signature,
)

from ..conftest import write

RVC = str(Path(sys.executable).parent / "rvc")


def mock(handler):
    return httpx.MockTransport(handler)


def test_huggingface_resolves_immutable_revision(repo):
    def h(req):
        assert req.url.path == "/api/datasets/org/mlqa/revision/main"
        return httpx.Response(200, json={"sha": "f" * 40, "siblings": [{"rfilename": "data.parquet"}],
                                         "cardData": {"license": "cc-by-4.0"}})

    hf = HuggingFace(transport=mock(h))
    eid = hf.register(repo, "org/mlqa", "dataset", "main", name="mlqa-hf")
    d = repo.entity_head(eid)["data"]
    assert d["revision"] == "f" * 40 and d["immutable"] and d["license"] == "cc-by-4.0"


def test_wandb_and_mlflow_import(repo):
    def wb(req):
        node = {"name": "abc123", "displayName": "lr-sweep-1", "state": "finished",
                "config": json.dumps({"lr": {"value": 0.001}, "_wandb": {}}),
                "summaryMetrics": json.dumps({"acc": 0.81, "_step": 10}), "createdAt": "2026-01-01T00:00:00", "tags": []}
        return httpx.Response(200, json={"data": {"project": {"runs": {"edges": [{"node": node}]}}}})

    runs = WandB("key", transport=mock(wb)).runs("lab", "proj")
    assert runs[0].config == {"lr": 0.001} and runs[0].metrics == {"acc": 0.81}

    def ml(req):
        return httpx.Response(200, json={"runs": [{"info": {"run_id": "r1", "run_name": "mlf", "status": "FAILED"},
                                                   "data": {"params": [{"key": "seed", "value": "3"}],
                                                            "metrics": [{"key": "loss", "value": 1.5}]}}]})

    mruns = MLflow("http://mlflow.local", transport=mock(ml)).runs("7")
    ids = import_runs(repo, runs + mruns, group="imported")
    d = repo.entity_head(ids[1])["data"]
    assert d["status"] == "failed" and d["metrics"]["loss"]["last"] == 1.5 and "mlflow" in d["notes"][0]


def test_wandb_requires_key():
    from rvc_integrations import IntegrationError

    with pytest.raises(IntegrationError):
        WandB(None)


def test_github_signature_and_push_summary():
    body = b'{"x":1}'
    import hashlib
    import hmac

    sig = "sha256=" + hmac.new(b"s", body, hashlib.sha256).hexdigest()
    assert verify_github_signature("s", body, sig) and not verify_github_signature("t", body, sig)
    s = GitHub.summarize_push({"repository": {"full_name": "a/b"}, "ref": "refs/heads/main",
                               "commits": [{"id": "1", "message": "m", "added": ["x.py"]}]})
    assert s["commits"][0]["files"] == ["x.py"]


def test_dvc_references(repo):
    write(repo.worktree, "data/raw.csv.dvc", "outs:\n- md5: " + "a" * 32 + "\n  size: 10\n  path: raw.csv\n")
    write(repo.worktree, ".dvc/config", "[core]\n    remote = s3\n['remote \"s3\"']\n    url = s3://bucket/dvc\n")
    ids = import_dvc(repo)
    e = repo.index.get("data/raw.csv")
    assert e.kind == "external" and e.digest == "md5:" + "a" * 32 and "s3://bucket/dvc" in e.uri
    assert ids


def test_sdk_standalone_threadsafe_and_failure(repo, monkeypatch):
    import researchvc as rvc

    monkeypatch.delenv("RVC_RUN_DIR", raising=False)
    with rvc.start_run("threads", config={"seed": 7}) as run:
        def work(k):
            for i in range(50):
                run.log_metric(f"m{k}", i, step=i)

        ts = [threading.Thread(target=work, args=(k,)) for k in range(4)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        run.log_metric("nan", float("nan"))
    d = repo.entity_head(run.run_id)["data"]
    assert all(d["metrics"][f"m{k}"]["count"] == 50 for k in range(4))
    assert "nan" not in d["metrics"] and d["seeds"]["config.seed"] == 7
    with pytest.raises(ValueError):
        with rvc.start_run("boom") as r2:
            r2.log_metric("x", 1)
            raise ValueError("diverged")
    d2 = repo.entity_head(r2.run_id)["data"]
    assert d2["status"] == "failed" and "diverged" in d2["error"]


def test_sdk_offline_buffer_and_import(tmp_path, monkeypatch, repo):
    import researchvc as rvc

    off = tmp_path / "offline"
    monkeypatch.setenv("RVC_OFFLINE_DIR", str(off))
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(rvc.Run, "_find_repo", staticmethod(lambda p: None))
    with rvc.start_run("cluster-job") as r:
        r.log_metric("acc", 0.5)
    assert r.mode == "offline"
    out = subprocess.run([RVC, "--json", "experiments", "import", str(off)], cwd=repo.worktree, capture_output=True,
                         text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    rid = json.loads(out.stdout)["imported"][0]
    assert repo.entity_head(rid)["data"]["metrics"]["acc"]["last"] == 0.5


def test_bundle_export_import_roundtrip(repo, tmp_path):
    from rvc_core.bundle import export_bundle, import_bundle

    write(repo.worktree, "a.txt", "hello")
    repo.add(["a.txt"])
    c = repo.commit("x")
    out = export_bundle(repo, tmp_path / "b.rvcbundle")
    res = import_bundle(tmp_path / "b.rvcbundle", dest=tmp_path / "restored")
    from rvc_core.repo import Repository

    r2 = Repository(tmp_path / "restored")
    assert r2.head_commit() == c and (tmp_path / "restored/a.txt").read_text() == "hello"
    assert res["objects"] == out["objects"]


def test_cli_json_errors_and_exit_codes(tmp_path):
    r = subprocess.run([RVC, "--json", "status"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 2 and json.loads(r.stdout)["error"] == "not_a_repository"
    subprocess.run([RVC, "init"], cwd=tmp_path, check=True, capture_output=True)
    r = subprocess.run([RVC, "--json", "commit", "-m", "x"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 11 and json.loads(r.stdout)["error"] == "nothing_to_commit"
    r = subprocess.run([RVC, "--json", "checkout", "nope"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 5
