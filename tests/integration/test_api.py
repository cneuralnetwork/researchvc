import hashlib
import hmac
import json
import os

import pytest

from ..conftest import write


@pytest.fixture
def server(tmp_path, monkeypatch):
    db = os.environ.get("RVC_TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/api.db"
    monkeypatch.setenv("RVC_DATABASE_URL", db)
    monkeypatch.setenv("RVC_STORAGE_PATH", str(tmp_path / "storage"))
    monkeypatch.setenv("RVC_INLINE_JOBS", "true")
    monkeypatch.setenv("RVC_SECRET_KEY", "test-secret-key-0123456789abcdef")
    monkeypatch.setenv("RVC_RATE_LIMIT_PER_MINUTE", "100000")
    monkeypatch.setenv("RVC_AUTH_RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("RVC_JWT_SECRET", "jwt-secret-for-tests")
    monkeypatch.setenv("RVC_AUTH_MODE", "both")
    from rvc_api import config, security
    from rvc_api import db as dbm

    config.get_settings.cache_clear()
    dbm.reset_engine()
    security._limiter = None
    from fastapi.testclient import TestClient

    from rvc_api.app import create_app
    from rvc_api.db import Base, engine

    if db.startswith("postgresql"):
        Base.metadata.drop_all(engine())
    app = create_app(create_tables=True)
    with TestClient(app) as c:
        yield c
    dbm.reset_engine()
    config.get_settings.cache_clear()


def register(c, email, name="R"):
    r = c.post("/api/v1/auth/register", json={"email": email, "name": name, "password": "correct horse battery"})
    assert r.status_code == 201, r.text
    return r.json()


def auth(tok):
    return {"Authorization": f"Bearer {tok}"}


def make_project(c, tok, org, slug="mlqa"):
    r = c.post(f"/api/v1/organizations/{org}/projects", json={"slug": slug, "name": "MLQA"}, headers=auth(tok))
    assert r.status_code == 201, r.text
    return r.json()


def _jsonl(rows):
    return "".join(json.dumps(r) + "\n" for r in rows)


@pytest.fixture
def local(repo, clock):
    from rvc_core import research as R
    from rvc_core.datasets import register_dataset
    from rvc_core.runs import RunBuffer, finalize_run
    from rvc_intel.manuscripts import register_manuscript

    write(repo.worktree, "data/test.jsonl", _jsonl([{"id": i} for i in range(5)]))
    register_dataset(repo, ["data/test.jsonl"], name="mlqa", key="id")
    b = RunBuffer.create(repo, "method")
    b.append({"t": "dataset", "ref": "mlqa"})
    b.append({"t": "config", "values": {"seed": 1}})
    b.append({"t": "metric", "name": "accuracy", "value": 0.738})
    run = finalize_run(repo, b, status="succeeded", command=["python", "train.py"])
    write(repo.worktree, "paper/main.tex", "\\section{Results}\nWe reach 71.2\\% accuracy on Bengali.\n")
    register_manuscript(repo, "paper/main.tex")
    claim = R.add_claim(repo, "We reach 71.2% accuracy on Bengali.", category="quantitative",
                        source={"path": "paper/main.tex", "line": 2})
    R.link_evidence(repo, claim, run, metric="accuracy", quoted_value=71.2, scale=100, decimals=1)
    repo.commit("results")
    return {"repo": repo, "run": run, "claim": claim}


def _remote(repo, c, url, tok):
    repo.config.setdefault("remote", {})["origin"] = {"url": url}
    repo.save_config()
    os.environ["RVC_TOKEN"] = tok


def test_auth_and_csrf(server):
    c = server
    u = register(c, "alice@example.org", "Alice")
    assert c.get("/api/v1/auth/me", headers=auth(u["token"])).json()["user"]["email"] == "alice@example.org"
    assert c.post("/api/v1/auth/login", json={"email": "alice@example.org", "password": "wrong password!"}).status_code == 401
    # cookie session: unsafe request without CSRF header is rejected
    c.cookies.set("rvc_session", u["token"])
    r = c.post("/api/v1/organizations", json={"slug": "lab", "name": "Lab"})
    assert r.status_code == 403 and r.json()["error"] == "csrf_failed"
    c.cookies.set("rvc_csrf", "abc")
    r = c.post("/api/v1/organizations", json={"slug": "lab", "name": "Lab"}, headers={"X-RVC-CSRF": "abc"})
    assert r.status_code == 201
    c.cookies.clear()
    assert c.get("/api/v1/projects").status_code == 401


def test_jwt_auth(server):
    import base64
    import time

    def b64(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()

    h, p = b64({"alg": "HS256", "typ": "JWT"}), b64({"sub": "ext-1", "email": "jwt@example.org", "aud": "authenticated",
                                                       "exp": time.time() + 60})
    sig = base64.urlsafe_b64encode(hmac.new(b"jwt-secret-for-tests", f"{h}.{p}".encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
    r = server.get("/api/v1/auth/me", headers=auth(f"{h}.{p}.{sig}"))
    assert r.status_code == 200 and r.json()["user"]["email"] == "jwt@example.org"
    assert server.get("/api/v1/auth/me", headers=auth(f"{h}.{p}.{sig[:-2]}AA")).status_code == 401


def test_tenant_isolation_and_roles(server):
    c = server
    a = register(c, "a@example.org")
    b = register(c, "b@example.org")
    make_project(c, a["token"], a["organization"])
    url = f"/api/v1/projects/{a['organization']}/mlqa"
    assert c.get(url, headers=auth(a["token"])).status_code == 200
    r = c.get(url, headers=auth(b["token"]))
    assert r.status_code == 404  # no existence leak
    assert c.get(f"/api/v1/sync/{a['organization']}/mlqa/refs", headers=auth(b["token"])).status_code == 404
    # add b as viewer → can read, cannot push
    assert c.post(f"{url}/members", json={"email": "b@example.org", "role": "viewer"},
                  headers=auth(a["token"])).status_code == 201
    assert c.get(url, headers=auth(b["token"])).status_code == 200
    r = c.post(f"/api/v1/sync/{a['organization']}/mlqa/objects/missing", json={"ids": []}, headers=auth(b["token"]))
    assert r.status_code == 403
    # read-only token cannot write even for the owner
    t = c.post("/api/v1/auth/tokens", json={"name": "ro", "scopes": ["read"]}, headers=auth(a["token"])).json()["token"]
    assert c.post(f"/api/v1/sync/{a['organization']}/mlqa/objects/missing", json={"ids": []},
                  headers=auth(t)).status_code == 403
    tid = [x for x in c.get("/api/v1/auth/tokens", headers=auth(a["token"])).json() if x["name"] == "ro"][0]["id"]
    c.delete(f"/api/v1/auth/tokens/{tid}", headers=auth(a["token"]))
    assert c.get(url, headers=auth(t)).status_code == 401


def test_push_index_audit_clone_roundtrip(server, local, tmp_path):
    from rvc_core import sync

    c = server
    a = register(c, "owner@example.org")
    org = a["organization"]
    make_project(c, a["token"], org)
    repo = local["repo"]
    url = f"http://testserver/api/v1/sync/{org}/mlqa"
    _remote(repo, c, url, a["token"])
    tr = c._transport
    res = sync.push(repo, "origin", transport=tr)
    assert res["pushed"] and not res["rejected"], res
    assert repo.refs.read("refs/remotes/origin/main") == repo.head_commit()
    # second push: nothing to do
    assert sync.push(repo, "origin", transport=tr)["pushed"] == []
    H = auth(a["token"])
    base = f"/api/v1/projects/{org}/mlqa"
    commits = c.get(f"{base}/commits", headers=H).json()["items"]
    assert commits[0]["oid"] == repo.head_commit() and commits[0]["n_experiments"] == 1
    exps = c.get(f"{base}/experiments", headers=H).json()
    assert exps[0]["metrics"]["accuracy"] == 0.738
    # audit ran inline after ingest and found the stale 71.2 vs 0.738
    f = c.get(f"{base}/audits", headers=H).json()["findings"]
    stale = [x for x in f if x["code"] == "stale_metric"]
    assert stale and stale[0]["severity"] == "error"
    claims = c.get(f"{base}/claims", headers=H).json()
    assert claims[0]["findings"] == ["stale_metric"]
    ent = c.get(f"{base}/entities/{local['claim']}", headers=H).json()
    assert ent["evidence_chain"][0]["evidence"]["id"] == local["run"]
    # graph neighborhood via recursive SQL equals in-memory traversal
    nb = c.get(f"{base}/graph/neighborhood", params={"entity": local["claim"], "depth": 3,
                                                     "direction": "dependencies"}, headers=H).json()
    assert nb["via"] == "sql" and {n["id"] for n in nb["nodes"]} == {local["claim"], local["run"], "dataset:mlqa"}
    ms = c.get(f"{base}/manuscripts", headers=H).json()
    doc = c.get(f"{base}/manuscripts/{ms[0]['id']}", headers=H).json()
    assert doc["sections"][0]["title"] == "Results" and doc["findings"]
    # clone into a clean directory and verify the restored state is identical
    dest = tmp_path / "clone"
    out = sync.clone(url, dest, token=a["token"], transport=tr)
    from rvc_core.repo import Repository

    cl = Repository(dest)
    assert cl.head_commit() == repo.head_commit()
    assert {p: e.blob for p, e in cl.index.file_map().items()} == {p: e.blob for p, e in repo.index.file_map().items()}
    assert (dest / "paper/main.tex").read_text() == (repo.worktree / "paper/main.tex").read_text()
    assert cl.load_graph("HEAD").nodes.keys() == repo.load_graph("HEAD").nodes.keys()
    from rvc_core.maintenance import fsck

    assert fsck(cl).ok and out["objects_received"] > 0


def test_non_fast_forward_and_cas(server, local, clock):
    from rvc_core import sync
    from rvc_core.errors import RemoteError

    c = server
    a = register(c, "o@example.org")
    org = a["organization"]
    make_project(c, a["token"], org)
    repo = local["repo"]
    url = f"http://testserver/api/v1/sync/{org}/mlqa"
    _remote(repo, c, url, a["token"])
    tr = c._transport
    sync.push(repo, "origin", transport=tr)
    first = repo.head_commit()
    # rewrite history locally: new root commit on main
    clock()
    write(repo.worktree, "x.txt", "x")
    repo.add(["x.txt"])
    repo.commit("ahead")
    cl = sync.RemoteClient(url, a["token"], transport=tr)
    # stale CAS: claim the remote is at a different value
    r = cl.update_refs([{"ref": "refs/heads/main", "old": "0" * 64, "new": first, "force": False}])
    assert r["rejected"][0]["reason"].startswith("stale")
    # non-fast-forward: point remote main to a commit that is not a descendant
    orphan = repo.put("commit", {**repo.read_commit(first).to_payload(), "parents": [], "message": "other\n"})
    sync.push(repo, "origin", transport=tr)
    cl.send_pack([(orphan, repo.store.get_bytes(orphan))])
    r = cl.update_refs([{"ref": "refs/heads/main", "old": repo.head_commit(), "new": orphan, "force": False}])
    assert r["rejected"][0]["reason"] == "non-fast-forward"
    # incomplete history is refused
    from rvc_core.objects import Commit

    fake = repo.put("commit", Commit(["a" * 64], repo.read_commit(first).manifest, repo.read_commit(first).graph_snapshot,
                                     {"name": "x", "email": ""}, "2026-01-01T00:00:00Z", "m\n").to_payload())
    cl.send_pack([(fake, repo.store.get_bytes(fake))])
    r = cl.update_refs([{"ref": "refs/heads/evil", "old": None, "new": fake}])
    assert "incomplete history" in r["rejected"][0]["reason"]
    # corrupt pack rejected
    with pytest.raises(RemoteError):
        from rvc_core.sync import PACK_MAGIC

        cl._req("POST", "/objects/pack", content=PACK_MAGIC + b"a" * 64 + (5).to_bytes(8, "big") + b"hello")


def test_resumable_large_upload(server, repo, monkeypatch):
    from rvc_core import sync

    c = server
    a = register(c, "big@example.org")
    make_project(c, a["token"], a["organization"])
    monkeypatch.setattr(sync, "LARGE_OBJECT", 1000)
    monkeypatch.setattr(sync, "CHUNK", 4096)
    write(repo.worktree, "ckpt.bin", os.urandom(20000))
    repo.add(["ckpt.bin"])
    repo.commit("checkpoint")
    url = f"http://testserver/api/v1/sync/{a['organization']}/mlqa"
    _remote(repo, c, url, a["token"])
    oid = repo.index.get("ckpt.bin").blob
    cl = sync.RemoteClient(url, a["token"], transport=c._transport)
    # simulate an interrupted upload: send one chunk, then resume
    up = cl._req("POST", "/uploads", json={"object_id": oid, "size": 20000}).json()
    data = repo.store.get_bytes(oid)
    cl._req("PUT", f"/uploads/{up['upload_id']}", params={"offset": 0}, content=data[:4096])
    again = cl._req("POST", "/uploads", json={"object_id": oid, "size": 20000}).json()
    assert again["offset"] == 4096 and again["upload_id"] == up["upload_id"]
    res = sync.push(repo, "origin", transport=c._transport)
    assert res["pushed"]
    assert cl.missing([oid]) == []


def test_webhook_signature(server):
    c = server
    a = register(c, "gh@example.org")
    make_project(c, a["token"], a["organization"])
    r = c.post(f"/api/v1/projects/{a['organization']}/mlqa/integrations", json={"kind": "github",
               "config": {"repository": "lab/code"}}, headers=auth(a["token"])).json()
    body = json.dumps({"ref": "refs/heads/main", "repository": {"full_name": "lab/code"},
                       "commits": [{"id": "abc", "message": "fix"}]}).encode()
    sig = "sha256=" + hmac.new(r["webhook_secret"].encode(), body, hashlib.sha256).hexdigest()
    url = r["webhook_url"]
    assert c.post(url, content=body, headers={"X-Hub-Signature-256": "sha256=00", "X-GitHub-Event": "push"}).status_code == 401
    ok = c.post(url, content=body, headers={"X-Hub-Signature-256": sig, "X-GitHub-Event": "push",
                                            "X-GitHub-Delivery": "d1"})
    assert ok.status_code == 200 and ok.json()["accepted"]
    dup = c.post(url, content=body, headers={"X-Hub-Signature-256": sig, "X-GitHub-Event": "push",
                                             "X-GitHub-Delivery": "d1"})
    assert dup.json() == {"duplicate": True}


def test_web_mutation_preview_apply_and_editor_snapshot(server, local):
    from rvc_core import sync

    c = server
    a = register(c, "w@example.org")
    org = a["organization"]
    make_project(c, a["token"], org)
    repo = local["repo"]
    _remote(repo, c, f"http://testserver/api/v1/sync/{org}/mlqa", a["token"])
    sync.push(repo, "origin", transport=c._transport)
    H = auth(a["token"])
    base = f"/api/v1/projects/{org}/mlqa"
    body = {"ops": [{"op": "add_entity", "type": "review_comment",
                     "data": {"text": "Please report variance over seeds.", "reviewer": "R2"}}],
            "message": "Record reviewer 2 comment"}
    pv = c.post(f"{base}/mutations/preview", json=body, headers=H).json()
    assert pv["changes"][0]["op"] == "add_entity"
    head_before = c.get(f"{base}", headers=H).json()["refs"]["refs/heads/main"]
    assert head_before == pv["expected_head"]
    ap = c.post(f"{base}/mutations/apply", json={**body, "expected_head": pv["expected_head"]}, headers=H).json()
    assert ap["commit"] != head_before
    # stale preview fails
    r = c.post(f"{base}/mutations/apply", json={**body, "expected_head": pv["expected_head"]}, headers=H)
    assert r.status_code == 409
    f = c.get(f"{base}/audits", headers=H).json()["findings"]
    assert any(x["code"] == "unresolved_review" for x in f)
    # editor snapshot (Lattedit integration)
    head = c.get(f"{base}", headers=H).json()["refs"]["refs/heads/main"]
    snap = c.post(f"{base}/editor/snapshots", json={"files": {"paper/main.tex": "\\section{Results}\nWe reach 73.8\\% accuracy on Bengali.\n"},
                                                    "message": "Update Bengali number", "expected_head": head}, headers=H)
    assert snap.status_code == 200, snap.text
    ann = c.get(f"{base}/editor/annotations", params={"path": "paper/main.tex"}, headers=H).json()
    assert ann["claims"][0]["id"] == local["claim"]
    # the local researcher pulls the web commits
    res = sync.pull(repo, "origin", transport=c._transport)
    assert res["merge"]["status"] == "fast_forward"
    assert "73.8" in (repo.worktree / "paper/main.tex").read_text()
