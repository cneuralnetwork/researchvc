"""S3 storage backend against a real S3-compatible server (opt-in: RVC_TEST_S3_ENDPOINT)."""

import os
import shutil

import pytest

from ..conftest import write

pytestmark = pytest.mark.skipif(not os.environ.get("RVC_TEST_S3_ENDPOINT"), reason="RVC_TEST_S3_ENDPOINT not set")


def test_push_and_clone_through_s3(tmp_path, monkeypatch, repo):
    monkeypatch.setenv("RVC_STORAGE_BACKEND", "s3")
    monkeypatch.setenv("RVC_S3_ENDPOINT", os.environ["RVC_TEST_S3_ENDPOINT"])
    monkeypatch.setenv("RVC_S3_BUCKET", os.environ.get("RVC_TEST_S3_BUCKET", "researchvc"))
    monkeypatch.setenv("RVC_S3_ACCESS_KEY", os.environ.get("RVC_TEST_S3_KEY", "any"))
    monkeypatch.setenv("RVC_S3_SECRET_KEY", os.environ.get("RVC_TEST_S3_SECRET", "any"))
    from .test_api import auth, make_project, register
    from .test_api import server as server_fixture  # noqa: F401

    gen = server_fixture.__wrapped__(tmp_path, monkeypatch)
    c = next(gen)
    try:
        from rvc_core import sync

        a = register(c, "s3@example.org")
        make_project(c, a["token"], a["organization"])
        write(repo.worktree, "data/big.bin", os.urandom(300_000))
        write(repo.worktree, "notes.md", "hello s3")
        repo.add(["."])
        repo.commit("s3 test")
        url = f"http://testserver/api/v1/sync/{a['organization']}/mlqa"
        repo.config.setdefault("remote", {})["origin"] = {"url": url}
        repo.save_config()
        os.environ["RVC_TOKEN"] = a["token"]
        assert sync.push(repo, "origin", transport=c._transport)["pushed"]
        # wipe the server's local cache: bytes must come back from S3
        shutil.rmtree(tmp_path / "storage" / "repos")
        dest = tmp_path / "clone"
        sync.clone(url, dest, token=a["token"], transport=c._transport)
        assert (dest / "data/big.bin").read_bytes() == (repo.worktree / "data/big.bin").read_bytes()
        commits = c.get(f"/api/v1/projects/{a['organization']}/mlqa/commits", headers=auth(a["token"])).json()
        assert commits["items"][0]["oid"] == repo.head_commit()
    finally:
        try:
            next(gen)
        except StopIteration:
            pass
