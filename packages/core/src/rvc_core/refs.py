"""References (branches, tags, remotes), HEAD, locking and reflogs.

Every reference update is a compare-and-swap performed under an exclusive ``<ref>.lock``
file (``O_CREAT|O_EXCL``). The new value is written to the lock file, fsynced, and moved
into place with ``os.replace``; readers therefore see either the old or the new value.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .canonical import is_hash
from .errors import LockError, RefConflict, ValidationError
from .objects import utcnow_iso

_REF_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
ZERO = None  # sentinel for "ref must not exist"


def validate_ref_name(name: str) -> None:
    """Branch/tag names: slash-separated components, Git-like restrictions."""
    if not name or name.startswith("/") or name.endswith("/") or "//" in name:
        raise ValidationError(f"invalid ref name {name!r}")
    for comp in name.split("/"):
        if not _REF_COMPONENT.match(comp) or comp.endswith(".lock") or ".." in comp or comp.endswith("."):
            raise ValidationError(f"invalid ref name {name!r}")
    if name == "HEAD":
        raise ValidationError("HEAD is reserved")


@contextmanager
def file_lock(path: Path, timeout: float = 10.0, stale_after: float = 600.0):
    """Exclusive lock using an O_EXCL lock file. Stale locks (dead pid, old) are reclaimed."""
    deadline = time.monotonic() + timeout
    path.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
            os.write(fd, f"{os.getpid()}\n".encode())
            break
        except FileExistsError:
            if _lock_is_stale(path, stale_after):
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
                continue
            if time.monotonic() > deadline:
                raise LockError(f"could not acquire lock {path}", hint="another rvc process may be running; "
                                "remove the lock file if you are sure it is not") from None
            time.sleep(0.02)
    try:
        yield fd
    finally:
        os.close(fd)
        try:
            path.unlink()
        except FileNotFoundError:
            pass


def _lock_is_stale(path: Path, stale_after: float) -> bool:
    try:
        content = path.read_text().strip()
        age = time.time() - path.stat().st_mtime
    except (FileNotFoundError, OSError):
        return False
    try:
        pid = int(content)
    except ValueError:
        return age > stale_after
    if pid == os.getpid():
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return age > stale_after


class RefStore:
    def __init__(self, rvc_dir: Path, fsync: bool = True):
        self.dir = rvc_dir
        self.fsync = fsync

    # ---------------------------------------------------------------- raw access
    def _path(self, full: str) -> Path:
        if full == "HEAD":
            return self.dir / "HEAD"
        if not full.startswith("refs/"):
            raise ValidationError(f"not a full ref name: {full}")
        validate_ref_name(full[5:])
        return self.dir / full

    def read(self, full: str) -> str | None:
        try:
            v = self._path(full).read_text().strip()
        except FileNotFoundError:
            return None
        return v or None

    def head(self) -> tuple[str | None, str | None]:
        """Return (symbolic_ref or None, commit id or None)."""
        raw = self.read("HEAD")
        if raw is None:
            return None, None
        if raw.startswith("ref: "):
            ref = raw[5:]
            return ref, self.read(ref)
        return None, raw

    def set_head_symbolic(self, ref: str, msg: str = "") -> None:
        self._atomic_write(self.dir / "HEAD", f"ref: {ref}\n", lock=self.dir / "HEAD.lock", reflog=("HEAD", msg))

    def set_head_detached(self, commit: str, msg: str = "") -> None:
        if not is_hash(commit):
            raise ValidationError("detached HEAD requires a commit id")
        self._atomic_write(self.dir / "HEAD", f"{commit}\n", lock=self.dir / "HEAD.lock", reflog=("HEAD", msg))

    def _atomic_write(self, path: Path, content: str, lock: Path, reflog: tuple[str, str] | None = None) -> None:
        with file_lock(lock):
            old = None
            if path.exists():
                old = path.read_text().strip()
            tmp = path.with_name(path.name + ".tmp")
            with open(tmp, "w") as f:
                f.write(content)
                f.flush()
                if self.fsync:
                    os.fsync(f.fileno())
            os.replace(tmp, path)
            if reflog:
                self._append_log(reflog[0], old, content.strip(), reflog[1])

    def update(self, full: str, new: str | None, expected_old: str | None | object = ..., msg: str = "") -> None:
        """Atomically set ``full`` to ``new`` (None deletes) if its value equals ``expected_old``.

        Pass ``expected_old=None`` to require that the ref does not exist yet. Omit it to
        skip the check (only used by internal maintenance).
        """
        if new is not None and not is_hash(new):
            raise ValidationError(f"ref value must be an object id: {new!r}")
        path = self._path(full)
        lock = path.with_name(path.name + ".lock")
        with file_lock(lock):
            cur = self.read(full)
            if expected_old is not ... and cur != expected_old:
                raise RefConflict(
                    f"ref {full} moved: expected {expected_old or '(absent)'} found {cur or '(absent)'}",
                    details={"ref": full, "expected": expected_old, "actual": cur},
                )
            if new is None:
                path.unlink(missing_ok=True)
                self._prune_empty_dirs(path.parent)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(path.name + ".tmp")
                with open(tmp, "w") as f:
                    f.write(new + "\n")
                    f.flush()
                    if self.fsync:
                        os.fsync(f.fileno())
                os.replace(tmp, path)
            self._append_log(full, cur, new, msg)

    def _prune_empty_dirs(self, d: Path) -> None:
        stop = {self.dir / "refs", self.dir / "refs" / "heads", self.dir / "refs" / "tags",
                self.dir / "refs" / "remotes"}
        while d not in stop and d.is_relative_to(self.dir / "refs"):
            try:
                d.rmdir()
            except OSError:
                return
            d = d.parent

    # ---------------------------------------------------------------- reflog
    def _append_log(self, ref: str, old: str | None, new: str | None, msg: str) -> None:
        log = self.dir / "logs" / ref
        log.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": utcnow_iso(), "old": old, "new": new, "msg": msg}
        with open(log, "a") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")

    def reflog(self, ref: str) -> list[dict]:
        log = self.dir / "logs" / ref
        if not log.exists():
            return []
        out = []
        for line in log.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                continue  # torn final line after a crash is ignored
        return out

    # ---------------------------------------------------------------- listing
    def list(self, prefix: str = "refs/") -> Iterator[tuple[str, str]]:
        base = self.dir / prefix
        if not base.exists():
            return
        for p in sorted(base.rglob("*")):
            if p.is_file() and not p.name.endswith((".lock", ".tmp")):
                rel = p.relative_to(self.dir).as_posix()
                v = p.read_text().strip()
                if is_hash(v):
                    yield rel, v
