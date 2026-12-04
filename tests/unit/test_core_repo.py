import threading

import pytest

from rvc_core.errors import (
    DirtyWorkingTree,
    ImmutableError,
    InvalidRevision,
    NothingToCommit,
    RefConflict,
    ValidationError,
)
from rvc_core.ignore import IgnoreMatcher
from rvc_core.maintenance import fsck, gc
from rvc_core.merge import Merger, abort_merge, load_conflicts, resolve_conflict
from rvc_core.repo import Repository

from ..conftest import write


def test_init_layout(repo):
    d = repo.dir
    for sub in ("objects", "refs/heads", "refs/tags", "refs/remotes", "logs", "locks", "cache", "staging"):
        assert (d / sub).is_dir()
    assert (d / "HEAD").read_text() == "ref: refs/heads/main\n"
    assert (repo.worktree / ".rvcignore").exists()
    with pytest.raises(ValidationError):
        Repository.init(repo.worktree)


def test_ignore_semantics(tmp_path):
    (tmp_path / ".rvcignore").write_text("data/raw/\n*.ckpt\n!keep.ckpt\n/build\nlogs/**/debug.txt\n")
    m = IgnoreMatcher(tmp_path)
    assert m.is_ignored("data/raw/x.csv")
    assert not m.is_ignored("data/raw2/x.csv")
    assert m.is_ignored("model.ckpt") and not m.is_ignored("keep.ckpt")
    assert m.is_ignored("build", is_dir=True) and not m.is_ignored("src/build", is_dir=True)
    assert m.is_ignored("logs/a/b/debug.txt") and m.is_ignored("logs/debug.txt")
    # defaults protect secrets
    assert m.is_ignored(".env") and m.is_ignored("keys/server.pem") and m.is_ignored(".env.local")
    assert not m.is_ignored(".env.example")


def test_add_commit_log_status(repo, clock):
    write(repo.worktree, "paper/main.tex", "\\section{Intro}\nHello\n")
    write(repo.worktree, "src/train.py", "print(1)\n")
    write(repo.worktree, ".env", "OPENAI_API_KEY=sk-secret\n")
    r = repo.add(["."])
    assert sorted(r["added"]) == [".rvcignore", "paper/main.tex", "src/train.py"]
    st = repo.status()
    assert ".env" not in st.untracked and st.staged_added == [".rvcignore", "paper/main.tex", "src/train.py"]
    c1 = repo.commit("first")
    assert repo.head_commit() == c1
    assert repo.status().is_dirty is False
    with pytest.raises(NothingToCommit):
        repo.commit("again")
    clock()
    write(repo.worktree, "src/train.py", "print(2)\n")
    assert repo.status().modified == ["src/train.py"]
    repo.add(["src"])
    c2 = repo.commit("second")
    assert list(repo.iter_ancestry(c2)) == [c2, c1]
    assert repo.resolve("HEAD~1") == c1 == repo.resolve("HEAD^")
    assert repo.resolve(c2[:10]) == c2
    with pytest.raises(InvalidRevision):
        repo.resolve("HEAD~5")
    logs = repo.refs.reflog("refs/heads/main")
    assert [x["new"] for x in logs] == [c1, c2]


def test_commit_is_immutable_and_deterministic(tmp_path, monkeypatch):
    monkeypatch.setenv("RVC_FIXED_TIME", "2026-02-02T00:00:00Z")
    ids = []
    for name in ("a", "b"):
        root = tmp_path / name
        root.mkdir()
        monkeypatch.chdir(root)
        r = Repository.init(root, project_name="same")
        write(root, "x.txt", "same content\n")
        r.add(["."])
        ids.append(r.commit("same message"))
        r.close()
    assert ids[0] == ids[1]


def test_large_file_threshold(repo):
    repo.config_set("core.large_file_threshold", 10)
    write(repo.worktree, "big.bin", b"\0" * 100)
    r = repo.add(["big.bin"])
    assert r["added"] == [] and "large_file_threshold" in r["skipped"][0]["reason"]
    r = repo.add(["big.bin"], allow_large=True)
    assert r["added"] == ["big.bin"]


def test_branching_checkout_and_dirty_detection(repo, clock):
    write(repo.worktree, "a.txt", "base\n")
    repo.add(["."])
    c1 = repo.commit("base")
    repo.create_branch("exp/alt")
    clock()
    repo.checkout("exp/alt")
    assert repo.current_branch() == "exp/alt"
    write(repo.worktree, "b.txt", "alt only\n")
    repo.add(["."])
    c2 = repo.commit("alt work")
    repo.checkout("main")
    assert not (repo.worktree / "b.txt").exists()
    assert repo.head_commit() == c1
    write(repo.worktree, "a.txt", "dirty\n")
    with pytest.raises(DirtyWorkingTree):
        repo.checkout("exp/alt")
    repo.checkout("exp/alt", force=True)
    assert (repo.worktree / "a.txt").read_text() == "base\n"
    assert (repo.worktree / "b.txt").exists()
    # detached
    repo.checkout(c1, detach=True)
    assert repo.current_branch() is None and repo.head_commit() == c1
    repo.checkout("main")
    # untracked file would be clobbered
    write(repo.worktree, "b.txt", "untracked\n")
    with pytest.raises(DirtyWorkingTree):
        repo.checkout("exp/alt")
    (repo.worktree / "b.txt").unlink()
    # deleting an unmerged branch needs force
    with pytest.raises(ValidationError):
        repo.delete_branch("exp/alt")
    repo.delete_branch("exp/alt", force=True)
    assert repo.store.has(c2)  # history kept until gc + reflog expiry


def test_tags_are_immutable(repo):
    write(repo.worktree, "a.txt", "x\n")
    repo.add(["."])
    c = repo.commit("x")
    t = repo.create_tag("v1", message="first submission")
    assert repo.resolve("v1") == c and t != c
    with pytest.raises(ImmutableError):
        repo.create_tag("v1")


def test_ref_compare_and_swap(repo):
    write(repo.worktree, "a.txt", "x\n")
    repo.add(["."])
    c = repo.commit("x")
    with pytest.raises(RefConflict):
        repo.refs.update("refs/heads/main", c, expected_old="0" * 64)
    with pytest.raises(RefConflict):
        repo.refs.update("refs/heads/main", c, expected_old=None)


def test_concurrent_ref_updates_only_one_wins(repo, clock):
    write(repo.worktree, "a.txt", "x\n")
    repo.add(["."])
    base = repo.commit("x")
    ids = []
    for i in range(8):
        ids.append(repo.store.put_bytes(f"fake {i}".encode()))
    wins, losses = [], []

    def attempt(new):
        try:
            repo.refs.update("refs/heads/race", new, expected_old=None)
            wins.append(new)
        except RefConflict:
            losses.append(new)

    ts = [threading.Thread(target=attempt, args=(n,)) for n in ids]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(wins) == 1 and len(losses) == 7
    assert repo.refs.read("refs/heads/race") == wins[0]
    assert base


def test_three_way_text_merge_clean(repo, clock):
    write(repo.worktree, "paper.tex", "line1\nline2\nline3\nline4\nline5\n")
    repo.add(["."])
    repo.commit("base")
    repo.create_branch("feature")
    clock()
    write(repo.worktree, "paper.tex", "LINE1\nline2\nline3\nline4\nline5\n")
    repo.add(["."])
    repo.commit("ours edits top")
    clock()
    repo.checkout("feature")
    write(repo.worktree, "paper.tex", "line1\nline2\nline3\nline4\nLINE5\n")
    write(repo.worktree, "new.txt", "theirs\n")
    repo.add(["."])
    repo.commit("theirs edits bottom")
    clock()
    repo.checkout("main")
    res = Merger(repo).merge("feature")
    assert res.status == "merged", res
    assert (repo.worktree / "paper.tex").read_text() == "LINE1\nline2\nline3\nline4\nLINE5\n"
    assert (repo.worktree / "new.txt").exists()
    assert len(repo.read_commit(res.commit).parents) == 2
    assert not repo.status().is_dirty


def test_three_way_conflict_resolution_and_abort(repo, clock):
    write(repo.worktree, "configs/train.json", '{"lr": 0.001, "epochs": 3}\n')
    write(repo.worktree, "notes.md", "a\nb\nc\n")
    repo.add(["."])
    repo.commit("base")
    repo.create_branch("other")
    clock()
    write(repo.worktree, "configs/train.json", '{"lr": 0.01, "epochs": 3}\n')
    write(repo.worktree, "notes.md", "a\nOURS\nc\n")
    repo.add(["."])
    repo.commit("ours")
    clock()
    repo.checkout("other")
    write(repo.worktree, "configs/train.json", '{"lr": 0.002, "epochs": 5}\n')
    write(repo.worktree, "notes.md", "a\nTHEIRS\nc\n")
    repo.add(["."])
    repo.commit("theirs")
    clock()
    repo.checkout("main")
    head = repo.head_commit()
    res = Merger(repo).merge("other")
    assert res.status == "conflicts"
    kinds = {c.target: c.kind for c in res.conflicts}
    assert kinds == {"configs/train.json": "configuration", "notes.md": "text"}
    assert "<<<<<<< main" in (repo.worktree / "notes.md").read_text()
    with pytest.raises(ValidationError):
        repo.commit("try")
    abort_merge(repo)
    assert repo.head_commit() == head and (repo.worktree / "notes.md").read_text() == "a\nOURS\nc\n"
    # redo and resolve
    res = Merger(repo).merge("other")
    resolve_conflict(repo, "configs/train.json", "theirs")
    write(repo.worktree, "notes.md", "a\nBOTH\nc\n")
    resolve_conflict(repo, "notes.md", "manual")
    assert load_conflicts(repo) == []
    mc = repo.commit("merge other")
    assert repo.read_commit(mc).parents == [head, repo.resolve("other")]
    assert '"epochs": 5' in (repo.worktree / "configs/train.json").read_text()


def test_json_config_key_level_automerge(repo, clock):
    write(repo.worktree, "cfg.json", '{"lr": 0.001, "epochs": 3, "seed": 1}\n')
    repo.add(["."])
    repo.commit("base")
    repo.create_branch("b")
    clock()
    write(repo.worktree, "cfg.json", '{"lr": 0.01, "epochs": 3, "seed": 1}\n')
    repo.add(["."])
    repo.commit("lr")
    clock()
    repo.checkout("b")
    write(repo.worktree, "cfg.json", '{"lr": 0.001, "epochs": 9, "seed": 1}\n')
    repo.add(["."])
    repo.commit("epochs")
    clock()
    repo.checkout("main")
    res = Merger(repo).merge("b")
    assert res.status == "merged" and "cfg.json" in res.auto_merged
    import json

    assert json.loads((repo.worktree / "cfg.json").read_text()) == {"lr": 0.01, "epochs": 9, "seed": 1}


def test_fast_forward_and_up_to_date(repo, clock):
    write(repo.worktree, "a", "1\n")
    repo.add(["."])
    repo.commit("1")
    repo.create_branch("ff")
    repo.checkout("ff")
    clock()
    write(repo.worktree, "a", "2\n")
    repo.add(["."])
    c2 = repo.commit("2")
    repo.checkout("main")
    assert Merger(repo).merge("ff").status == "fast_forward"
    assert repo.head_commit() == c2
    assert Merger(repo).merge("ff").status == "up_to_date"


def test_fsck_and_gc(repo, clock, monkeypatch):
    write(repo.worktree, "a.txt", "keep\n")
    repo.add(["."])
    repo.commit("keep")
    orphan = repo.store.put_bytes(b"orphan data")
    assert fsck(repo).ok
    # grace period protects young objects
    assert gc(repo)["deleted"] == 0
    assert gc(repo, grace_seconds=0)["deleted"] == 1
    assert not repo.store.has(orphan)
    assert fsck(repo).ok
    # corrupt a reachable blob
    blob = repo.index.get("a.txt").blob
    p = repo.store.path_for(blob)
    p.chmod(0o644)
    p.write_bytes(b"Rtampered")
    rep = fsck(repo)
    assert not rep.ok and blob in rep.corrupt


def test_restore_paths_from_history(repo, clock):
    write(repo.worktree, "paper/main.tex", "v1\n")
    repo.add(["."])
    c1 = repo.commit("v1")
    clock()
    write(repo.worktree, "paper/main.tex", "v2\n")
    repo.add(["."])
    repo.commit("v2")
    repo.restore(["paper/main.tex"], source=c1)
    assert (repo.worktree / "paper/main.tex").read_text() == "v1\n"
    assert repo.status().staged_modified == ["paper/main.tex"]


def test_rm_safety(repo):
    write(repo.worktree, "a.txt", "x\n")
    repo.add(["."])
    repo.commit("x")
    write(repo.worktree, "a.txt", "changed\n")
    with pytest.raises(DirtyWorkingTree):
        repo.rm(["a.txt"])
    repo.rm(["a.txt"], cached=True)
    assert (repo.worktree / "a.txt").exists()
    assert repo.status().staged_deleted == ["a.txt"]
