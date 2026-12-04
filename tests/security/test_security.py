"""Security tests: traversal, unsafe archives, malicious objects, secret leakage, injection, SSRF-ish inputs."""

import io
import json
import os
import tarfile

import pytest

from rvc_core.bundle import import_bundle
from rvc_core.canonical import envelope
from rvc_core.envcapture import capture_env, redact, redact_argv
from rvc_core.errors import CorruptObject, ValidationError
from rvc_core.objects import validate
from rvc_core.sync import decode_pack, encode_pack, validate_object_bytes
from rvc_parsers import parse_latex_project

from ..conftest import write
from ..integration.test_api import auth, make_project, register, server  # noqa: F401  (fixture)


def test_manifest_with_traversal_is_rejected_on_read():
    bad = {"entries": [{"path": "../../etc/passwd", "kind": "file", "blob": "a" * 64, "size": 1, "mode": "f"}]}
    with pytest.raises(ValidationError):
        validate("manifest", bad)
    bad["entries"][0]["path"] = ".rvc/HEAD"
    with pytest.raises(ValidationError):
        validate("manifest", bad)


def test_pack_rejects_mismatched_hash_and_malicious_objects():
    with pytest.raises(CorruptObject):
        list(decode_pack(encode_pack([("a" * 64, b"not matching")])))
    evil = envelope("manifest", 1, {"entries": [{"path": "/abs", "kind": "file", "blob": "a" * 64, "size": 1, "mode": "f"}]})
    with pytest.raises(ValidationError):
        validate_object_bytes(evil)
    with pytest.raises(CorruptObject):
        list(decode_pack(b"RVCPACK1" + b"a" * 64 + (2**40).to_bytes(8, "big")))


def test_bundle_import_never_extracts_paths(repo, tmp_path):
    p = tmp_path / "evil.rvcbundle"
    with tarfile.open(p, "w") as t:
        data = json.dumps({"format": "rvc-bundle/1", "refs": {}, "head": None}).encode()
        ti = tarfile.TarInfo("bundle.json")
        ti.size = len(data)
        t.addfile(ti, io.BytesIO(data))
        payload = b"owned"
        ti = tarfile.TarInfo("../../escaped.txt")
        ti.size = len(payload)
        t.addfile(ti, io.BytesIO(payload))
        ti = tarfile.TarInfo("objects/../../x")
        ti.size = len(payload)
        t.addfile(ti, io.BytesIO(payload))
    with pytest.raises(CorruptObject):
        import_bundle(p)
    assert not (tmp_path.parent / "escaped.txt").exists()


def test_checkout_refuses_symlinked_parent_escape(repo, tmp_path):
    outside = tmp_path.parent / "outside-target"
    outside.mkdir(exist_ok=True)
    os.symlink(outside, repo.worktree / "link")
    with pytest.raises(ValidationError):
        repo.abspath("link/file.txt")


def test_latex_include_cannot_escape_project():
    files = {"paper/main.tex": "\\input{../../../../etc/passwd}\\section{A}"}
    read_paths = []

    def read(p):
        read_paths.append(p)
        return files.get(p)

    doc = parse_latex_project("paper/main.tex", read)
    assert all(not p.startswith("..") and "etc/passwd" not in p for p in read_paths)
    assert any("outside project" in w for w in doc.warnings)


def test_secret_redaction():
    text = ("OPENAI_API_KEY=sk-proj-abcdefghijklmnop123456 token: ghp_abcdefghijklmnopqrstuvwxyz0123 "
            "https://user:pass@host/x hf_abcdefghijklmnopqrstuvwxyz AKIAABCDEFGHIJKLMNOP")
    out = redact(text)
    for s in ("abcdefghijklmnop123456", "ghp_abcdefghijklmnopqrstuvwxyz0123", "user:pass", "hf_abcdefghijklmnopqrstu",
              "AKIAABCDEFGHIJKLMNOP"):
        assert s not in out
    assert redact_argv(["train.py", "--api-key", "supersecret", "--lr", "0.1"]) == \
        ["train.py", "--api-key", "***REDACTED***", "--lr", "0.1"]


def test_env_capture_is_allowlisted(monkeypatch):
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "x")
    monkeypatch.setenv("DATABASE_URL", "postgres://u:p@h/db")
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES", "0,1")
    env = capture_env(extra_allow=["MY_TOKEN"])
    monkeypatch.setenv("MY_TOKEN", "t")
    env2 = capture_env(extra_allow=["MY_TOKEN"])
    env.pop("VIRTUAL_ENV_NAME", None)  # basename of the venv only, never its path
    assert env == {"CUDA_VISIBLE_DEVICES": "0,1"} and "MY_TOKEN" not in env2


def test_default_ignore_blocks_credentials(repo):
    write(repo.worktree, ".env", "KEY=1")
    write(repo.worktree, "keys/id_rsa", "x")
    write(repo.worktree, "gcp/service-account-prod.json", "{}")
    write(repo.worktree, "src/a.py", "print(1)")
    res = repo.add(["."])
    assert set(res["added"]) == {".rvcignore", "src/a.py"}


def test_config_refuses_api_keys(repo, tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    r = subprocess.run([str(Path(sys.executable).parent / "rvc"), "--json", "config", "set", "ai.api_key", "sk-x"],
                       cwd=repo.worktree, capture_output=True, text=True)
    assert r.returncode != 0 and "not stored in repository config" in r.stdout


def test_sql_injection_and_xss_inputs_are_inert(server):  # noqa: F811
    c = server
    a = register(c, "sec@example.org")
    make_project(c, a["token"], a["organization"])
    base = f"/api/v1/projects/{a['organization']}/mlqa"
    r = c.get(f"{base}/search", params={"q": "' OR 1=1; DROP TABLE users; --"}, headers=auth(a["token"]))
    assert r.status_code == 200 and r.json() == {"items": []}
    r = c.post(f"{base}/comments", json={"subject": "x", "body": "<script>alert(1)</script>"}, headers=auth(a["token"]))
    assert r.status_code == 201 and r.json()["body"] == "<script>alert(1)</script>"  # stored as data; UI escapes
    assert c.get("/api/v1/auth/me", headers=auth(a["token"])).status_code == 200  # users table intact
    # bad slugs, path-y names and oversized inputs are rejected
    assert c.post(f"/api/v1/organizations/{a['organization']}/projects", json={"slug": "../x", "name": "x"},
                  headers=auth(a["token"])).status_code == 422
    r = c.post(f"/api/v1/sync/{a['organization']}/mlqa/refs/update",
               json={"updates": [{"ref": "refs/heads/../../x", "old": None, "new": "a" * 64}]}, headers=auth(a["token"]))
    assert r.status_code == 422
    r = c.post(f"/api/v1/sync/{a['organization']}/mlqa/refs/update",
               json={"updates": [{"ref": "HEAD", "old": None, "new": "a" * 64}]}, headers=auth(a["token"]))
    assert r.status_code == 422


def test_signed_urls(server):  # noqa: F811
    from rvc_api.storage import sign

    c = server
    exp, sig = sign("repo-x", "a" * 64, ttl=60)
    assert c.get(f"/api/v1/blobs/repo-x/{'a' * 64}", params={"exp": exp, "sig": "0" * 64}).status_code == 403
    assert c.get(f"/api/v1/blobs/repo-y/{'a' * 64}", params={"exp": exp, "sig": sig}).status_code == 403
    exp2, sig2 = sign("repo-x", "a" * 64, ttl=-10)
    assert c.get(f"/api/v1/blobs/repo-x/{'a' * 64}", params={"exp": exp2, "sig": sig2}).status_code == 403


def test_rate_limiting(server, monkeypatch):  # noqa: F811
    from rvc_api import security

    monkeypatch.setattr(security.get_settings(), "auth_rate_limit_per_minute", 3)
    codes = [server.post("/api/v1/auth/login", json={"email": "nobody@example.org", "password": "x" * 10}).status_code
             for _ in range(6)]
    assert codes[:3] == [401, 401, 401] and 429 in codes[3:]


def test_project_scoped_token_cannot_reach_other_projects(server):  # noqa: F811
    c = server
    a = register(c, "scope@example.org")
    p1 = make_project(c, a["token"], a["organization"], "one")
    make_project(c, a["token"], a["organization"], "two")
    tok = c.post("/api/v1/auth/tokens", json={"name": "ci", "scopes": ["read", "write"], "project_id": p1["id"]},
                 headers=auth(a["token"])).json()["token"]
    assert c.get(f"/api/v1/projects/{a['organization']}/one", headers=auth(tok)).status_code == 200
    assert c.get(f"/api/v1/projects/{a['organization']}/two", headers=auth(tok)).status_code == 404
    assert c.post("/api/v1/auth/tokens", json={"name": "x", "scopes": ["read"]}, headers=auth(tok)).status_code == 403


def test_branch_protection_blocks_force_push_and_delete(server, repo, clock):  # noqa: F811
    from rvc_core import sync

    c = server
    a = register(c, "bp@example.org")
    org = a["organization"]
    make_project(c, a["token"], org)
    c.post(f"/api/v1/projects/{org}/mlqa/branch-protections", json={"pattern": "main"}, headers=auth(a["token"]))
    write(repo.worktree, "a.txt", "1")
    repo.add(["a.txt"])
    first = repo.commit("one")
    url = f"http://testserver/api/v1/sync/{org}/mlqa"
    repo.config.setdefault("remote", {})["origin"] = {"url": url}
    repo.save_config()
    os.environ["RVC_TOKEN"] = a["token"]
    sync.push(repo, "origin", transport=c._transport)
    cl = sync.RemoteClient(url, a["token"], transport=c._transport)
    r = cl.update_refs([{"ref": "refs/heads/main", "old": first, "new": None}])
    assert "cannot be deleted" in r["rejected"][0]["reason"]
    clock()
    other = repo.put("commit", {**repo.read_commit(first).to_payload(), "message": "rewrite\n",
                                "created_at": os.environ["RVC_FIXED_TIME"]})
    cl.send_pack([(other, repo.store.get_bytes(other))])
    r = cl.update_refs([{"ref": "refs/heads/main", "old": first, "new": other, "force": True}])
    assert "force-push not allowed" in r["rejected"][0]["reason"]
