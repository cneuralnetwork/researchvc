import os
from pathlib import Path

import pytest

os.environ.setdefault("RVC_NO_FSYNC", "1")
os.environ.setdefault("RVC_AUTHOR_NAME", "Test Researcher")
os.environ.setdefault("RVC_AUTHOR_EMAIL", "test@example.org")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    from rvc_core.repo import Repository

    monkeypatch.chdir(tmp_path)
    r = Repository.init(tmp_path, project_name="test")
    yield r
    r.close()


@pytest.fixture
def clock(monkeypatch):
    """Monotonic fake clock so commit ordering is deterministic."""
    state = {"t": 0}

    def tick():
        state["t"] += 1
        ts = f"2026-01-01T00:{state['t'] // 60:02d}:{state['t'] % 60:02d}Z"
        monkeypatch.setenv("RVC_FIXED_TIME", ts)
        return ts

    tick()
    return tick


def write(root: Path, rel: str, content: str | bytes) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(content, str):
        p.write_text(content)
    else:
        p.write_bytes(content)
    return p
