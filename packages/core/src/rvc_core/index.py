"""The staging index (``.rvc/index.db``).

The index holds the *complete* next research state:

* ``files``     — path → blob (or external reference) plus a stat cache
* ``entities``  — entity id → entity-version object id (staged research graph nodes)
* ``edges``     — edge key → edge object id
* ``meta``      — e.g. the commit the index was last synchronized with

All mutations go through short SQLite transactions, so a crash never leaves a half-written
index.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from .objects import ManifestEntry

SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
  path TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  blob TEXT,
  size INTEGER,
  mode TEXT NOT NULL DEFAULT 'f',
  uri TEXT,
  digest TEXT,
  mtime_ns INTEGER NOT NULL DEFAULT 0,
  ino INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS entities (
  entity_id TEXT PRIMARY KEY,
  entity_type TEXT NOT NULL,
  version_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS edges (
  edge_key TEXT PRIMARY KEY,
  edge_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""


@dataclass
class IndexEntry:
    path: str
    kind: str
    blob: str | None
    size: int | None
    mode: str
    uri: str | None
    digest: str | None
    mtime_ns: int
    ino: int

    def to_manifest(self) -> ManifestEntry:
        return ManifestEntry(self.path, self.kind, self.blob, self.size, self.mode, self.uri, self.digest)


class Index:
    def __init__(self, path: Path):
        self.path = path
        self.conn = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=NORMAL")
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def tx(self):
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")

    # ---------------------------------------------------------------- files
    def get(self, path: str) -> IndexEntry | None:
        r = self.conn.execute("SELECT * FROM files WHERE path=?", (path,)).fetchone()
        return IndexEntry(*r) if r else None

    def files(self) -> Iterator[IndexEntry]:
        for r in self.conn.execute("SELECT * FROM files ORDER BY path"):
            yield IndexEntry(*r)

    def file_map(self) -> dict[str, IndexEntry]:
        return {e.path: e for e in self.files()}

    def upsert(self, e: IndexEntry, conn=None) -> None:
        (conn or self.conn).execute(
            "INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?,?,?,?)",
            (e.path, e.kind, e.blob, e.size, e.mode, e.uri, e.digest, e.mtime_ns, e.ino),
        )

    def remove(self, path: str, conn=None) -> None:
        (conn or self.conn).execute("DELETE FROM files WHERE path=?", (path,))

    def update_stat(self, path: str, mtime_ns: int, ino: int) -> None:
        self.conn.execute("UPDATE files SET mtime_ns=?, ino=? WHERE path=?", (mtime_ns, ino, path))

    # ---------------------------------------------------------------- graph
    def entities(self) -> dict[str, tuple[str, str]]:
        return {r[0]: (r[1], r[2]) for r in self.conn.execute("SELECT * FROM entities ORDER BY entity_id")}

    def entity_version(self, eid: str) -> str | None:
        r = self.conn.execute("SELECT version_id FROM entities WHERE entity_id=?", (eid,)).fetchone()
        return r[0] if r else None

    def set_entity(self, eid: str, etype: str, vid: str, conn=None) -> None:
        (conn or self.conn).execute("INSERT OR REPLACE INTO entities VALUES (?,?,?)", (eid, etype, vid))

    def remove_entity(self, eid: str, conn=None) -> None:
        (conn or self.conn).execute("DELETE FROM entities WHERE entity_id=?", (eid,))

    def edges(self) -> dict[str, str]:
        return {r[0]: r[1] for r in self.conn.execute("SELECT * FROM edges ORDER BY edge_key")}

    def set_edge(self, key: str, eid: str, conn=None) -> None:
        (conn or self.conn).execute("INSERT OR REPLACE INTO edges VALUES (?,?)", (key, eid))

    def remove_edge(self, key: str, conn=None) -> None:
        (conn or self.conn).execute("DELETE FROM edges WHERE edge_key=?", (key,))

    # ---------------------------------------------------------------- meta
    def meta(self, key: str) -> str | None:
        r = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r[0] if r else None

    def set_meta(self, key: str, value: str | None, conn=None) -> None:
        c = conn or self.conn
        if value is None:
            c.execute("DELETE FROM meta WHERE key=?", (key,))
        else:
            c.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))

    def replace_all(self, entries: list[IndexEntry], entities: dict[str, tuple[str, str]],
                    edges: dict[str, str]) -> None:
        with self.tx() as c:
            c.execute("DELETE FROM files")
            c.execute("DELETE FROM entities")
            c.execute("DELETE FROM edges")
            for e in entries:
                self.upsert(e, c)
            for eid, (t, v) in entities.items():
                self.set_entity(eid, t, v, c)
            for k, v in edges.items():
                self.set_edge(k, v, c)
