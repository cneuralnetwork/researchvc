import json
import sys

import pytest

from rvc_core import research as R
from rvc_core.datasets import diff_dataset_versions, register_dataset, split_overlap
from rvc_core.errors import ImmutableError, ValidationError
from rvc_core.merge import Merger, resolve_conflict
from rvc_core.releases import create_release, list_releases, reproducibility_report
from rvc_core.runs import RunBuffer, execute_run, finalize_run, recover_orphans

from ..conftest import write


def _jsonl(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


def test_entity_versions_are_immutable_history(repo, clock):
    h = R.add_hypothesis(repo, "Language-specific reward normalization improves transfer")
    c1 = repo.commit("hypothesis")
    clock()
    R.set_hypothesis_status(repo, h, "investigating", "first runs started")
    c2 = repo.commit("investigate")
    hist = repo.entity_history(h)
    assert [v["version"] for v in hist] == [2, 1]
    assert hist[0]["data"]["status"] == "investigating"
    # the historical commit still shows the old status
    assert repo.load_graph(c1).nodes[h].data["status"] == "proposed"
    assert repo.load_graph(c2).nodes[h].data["status"] == "investigating"
    with pytest.raises(ValidationError):
        R.set_hypothesis_status(repo, h, "proven")


def test_dataset_versions_and_diff(repo, clock):
    v1 = [{"id": f"q{i}", "lang": "bn", "label": "a" if i % 2 else "b", "q": f"question {i}"} for i in range(10)]
    write(repo.worktree, "data/qa_test.jsonl", _jsonl(v1))
    ds, vid1 = register_dataset(repo, ["data/qa_test.jsonl"], name="mlqa", key="id", label="label")
    d1 = repo.get(vid1, "entity")["data"]
    assert d1["records"] == 10 and d1["splits"] == {"test": 10} and d1["version_label"] == "v1"
    assert d1["schema"]["id"] == ["string"]
    repo.commit("dataset v1")
    clock()
    v2 = [r for r in v1 if r["id"] != "q0"] + [{"id": "q99", "lang": "hi", "label": "a", "q": "new"}]
    v2[0] = {**v2[0], "q": "edited"}
    write(repo.worktree, "data/qa_test.jsonl", _jsonl(v2))
    ds2, vid2 = register_dataset(repo, ["data/qa_test.jsonl"], name="mlqa", key="id", label="label")
    assert ds2 == ds and vid2 != vid1
    diff = diff_dataset_versions(repo, vid1, vid2)
    assert diff["by_key"]["added"] == 1 and diff["by_key"]["removed"] == 1 and diff["by_key"]["modified"] == 1
    assert diff["records"]["delta"] == 0
    assert diff["to"] == "v2"


def test_split_overlap_detection(repo):
    train = [{"id": f"t{i}", "q": f"same {i}"} for i in range(5)]
    test = [{"id": "x1", "q": "same 3"}, {"id": "x2", "q": "unique"}]
    write(repo.worktree, "d/train.jsonl", _jsonl(train))
    write(repo.worktree, "d/test.jsonl", _jsonl(test))
    _, vid = register_dataset(repo, ["d"], name="toy", key="id")
    ov = split_overlap(repo, vid)
    assert ov["overlaps"] == {"test & train": 1}


def test_run_wrapper_captures_provenance(repo, clock):
    write(repo.worktree, "data/train.jsonl", _jsonl([{"id": 1, "x": 1}]))
    register_dataset(repo, ["data/train.jsonl"], name="toy", key="id")
    write(repo.worktree, "train.py", """
import json, os, sys
os.makedirs("results", exist_ok=True)
json.dump({"accuracy": 0.782, "loss": 0.321}, open("results/metrics.json", "w"))
print("training with token sk-abcdefghijklmnopqrstuvwxyz123456")
with open(os.path.join(os.environ["RVC_RUN_DIR"], "events.jsonl"), "a") as f:
    f.write(json.dumps({"t": "metric", "name": "acc_step", "value": 0.5, "step": 1}) + "\\n")
""")
    hyp = R.add_hypothesis(repo, "it works")
    res = execute_run(repo, [sys.executable, "train.py", "--seed", "42"], name="baseline", datasets=["toy"],
                      hypothesis=hyp, echo=False, capture_packages=False)
    assert res["status"] == "succeeded"
    assert "results/metrics.json" in res["outputs"]
    node = repo.load_graph().nodes[res["run"]]
    d = node.data
    assert d["seeds"] == {"argv": 42}
    assert d["metrics"]["acc_step"]["last"] == 0.5
    out = repo.store.get_bytes(d["stdout_blob"]).decode()
    assert "sk-abcdefghijklmnop" not in out and "REDACTED" in out
    g = repo.load_graph()
    assert [e.target for e in g.out_edges(res["run"], {"USES"})] == ["dataset:toy"]
    assert [e.target for e in g.out_edges(res["run"], {"TESTS"})] == [hyp]
    # result file registered and produced by the run
    results = [n for n in g.nodes.values() if n.type == "result"]
    assert results and results[0].data["values"]["accuracy"] == 0.782
    assert g.dependency_paths(results[0].id, "dataset:toy") == [[results[0].id, res["run"], "dataset:toy"]]
    cid = repo.commit("baseline")
    assert repo.read_commit(cid).experiment_refs == [node.version_id]


def test_failed_run_recorded(repo):
    res = execute_run(repo, [sys.executable, "-c", "import sys; sys.exit(3)"], name="broken", echo=False,
                      capture_packages=False)
    assert res["status"] == "failed" and res["exit_code"] == 3
    d = repo.entity_head(res["run"])["data"]
    assert d["status"] == "failed" and "no random seed recorded" in d["limitations"]


def test_orphan_buffer_recovery(repo):
    buf = RunBuffer.create(repo, "crashed")
    buf.write_meta({"pid": 999999999})
    buf.append({"t": "metric", "name": "loss", "value": 1.0})
    ids = recover_orphans(repo)
    assert len(ids) == 1
    assert repo.entity_head(ids[0])["data"]["status"] == "interrupted"


def test_claim_evidence_and_impact(repo, clock):
    write(repo.worktree, "data/test.jsonl", _jsonl([{"id": 1}]))
    ds, _ = register_dataset(repo, ["data/test.jsonl"], name="eval", key="id")
    buf = RunBuffer.create(repo, "method")
    buf.append({"t": "dataset", "ref": "eval"})
    buf.append({"t": "metric", "name": "accuracy", "value": 0.738})
    run = finalize_run(repo, buf, status="succeeded")
    claim = R.add_claim(repo, "Our method reaches 73.8% accuracy on Bengali.", category="quantitative",
                        source={"path": "paper/main.tex", "line": 10})
    R.link_evidence(repo, claim, run, metric="accuracy", quoted_value=73.8, scale=100, decimals=1)
    g = repo.load_graph()
    ev = g.evidence_for(claim)
    assert [e.source for e in ev["supports"]] == [run]
    desc = [n for n, _, _ in g.descendants(ds)]
    assert run in desc and claim in desc
    assert [n for n, _, _ in g.ancestors(claim)] == [run, ds]
    repo.commit("claim")
    clock()
    # new dataset version → USES edge from the run is now stale
    write(repo.worktree, "data/test.jsonl", _jsonl([{"id": 1}, {"id": 2}]))
    register_dataset(repo, ["data/test.jsonl"], name="eval", key="id")
    stale = repo.load_graph().stale_edges()
    assert [e.key for e in stale] == [f"USES|{run}|{ds}"]


def test_provenance_cycle_rejected(repo):
    a, _ = repo.stage_entity("dataset", {"name": "a"})
    b, _ = repo.stage_entity("dataset", {"name": "b"})
    repo.stage_edge("DERIVED_FROM", a, b)
    with pytest.raises(ValidationError):
        repo.stage_edge("DERIVED_FROM", b, a)
    # semantic (non-provenance) cycles are fine
    repo.stage_edge("COMPARES_WITH", b, a)
    repo.stage_edge("COMPARES_WITH", a, b)


def test_merge_preserves_runs_and_never_autoresolves_claims(repo, clock):
    claim = R.add_claim(repo, "Method A beats B by 2 points", category="comparative")
    repo.commit("base")
    repo.create_branch("alt")
    clock()
    b1 = RunBuffer.create(repo, "main-run")
    r_main = finalize_run(repo, b1, status="failed")
    repo.update_entity(claim, text="Method A beats B by 3 points")
    repo.commit("main: failed run + claim edit")
    clock()
    repo.checkout("alt")
    b2 = RunBuffer.create(repo, "alt-run")
    r_alt = finalize_run(repo, b2, status="succeeded")
    repo.update_entity(claim, text="Method A is comparable to B")
    repo.commit("alt: run + conflicting claim")
    clock()
    repo.checkout("main")
    res = Merger(repo).merge("alt")
    assert res.status == "conflicts"
    assert [(c.kind, c.target) for c in res.conflicts] == [("claim", claim)]
    ents = repo.index.entities()
    assert r_main in ents and r_alt in ents  # both runs (incl. the failed one) survive
    resolve_conflict(repo, claim, "theirs")
    mc = repo.commit("merge alt")
    g = repo.load_graph(mc)
    assert g.nodes[claim].data["text"] == "Method A is comparable to B"
    assert {r_main, r_alt} <= set(g.nodes)


def test_non_overlapping_entity_fields_automerge(repo, clock):
    d = R.add_decision(repo, "Use macro-F1", context="class imbalance")
    repo.commit("base")
    repo.create_branch("b")
    clock()
    repo.update_entity(d, rationale="robust to imbalance")
    repo.commit("rationale")
    clock()
    repo.checkout("b")
    repo.update_entity(d, alternatives=["accuracy", "micro-F1"])
    repo.commit("alternatives")
    clock()
    repo.checkout("main")
    res = Merger(repo).merge("b")
    assert res.status == "merged"
    data = repo.load_graph(res.commit).nodes[d].data
    assert data["rationale"] == "robust to imbalance" and data["alternatives"] == ["accuracy", "micro-F1"]


def test_release_is_immutable_and_reports_reproducibility(repo, clock):
    write(repo.worktree, "paper/main.tex", "\\documentclass{article}\n")
    repo.add(["."])
    repo.stage_entity("manuscript", {"title": "Paper", "root": "paper/main.tex", "format": "latex"}, slug="paper")
    buf = RunBuffer.create(repo, "r")
    buf.append({"t": "metric", "name": "acc", "value": 0.5})
    run = finalize_run(repo, buf, status="succeeded", command=["python", "x.py"])
    repo.commit("submission state")
    rid = create_release(repo, "acl-submission", kind="submission")
    rel = repo.get(rid, "release")
    assert rel["manuscripts"][0]["files"] == {"paper/main.tex": repo.index.get("paper/main.tex").blob}
    assert run in rel["reproducibility"]
    with pytest.raises(ImmutableError):
        create_release(repo, "acl-submission")
    assert repo.resolve("acl-submission") == rel["commit"]
    assert list_releases(repo)[0]["name"] == "acl-submission"
    rep = reproducibility_report(repo, run)
    assert rep["exact_reproducibility"] == "not demonstrated"
    assert "source code version not pinned" in rep["blockers"]


def test_timeline_orders_intellectual_history(repo, clock):
    h = R.add_hypothesis(repo, "H1")
    clock()
    R.add_decision(repo, "Drop approach X", rationale="failed twice")
    clock()
    R.set_hypothesis_status(repo, h, "abandoned", "contradicted")
    tl = R.timeline(repo)
    assert [(e["type"], e["status"]) for e in tl] == [("hypothesis", "proposed"), ("decision", "accepted"),
                                                       ("hypothesis", "abandoned")]
