"""Uniform access to a research state: a commit, or the staged index (rev=None)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from rvc_core.graph import Graph
from rvc_core.objects import ManifestEntry
from rvc_core.repo import Repository
from rvc_parsers import LatexDocument, parse_manuscript
from rvc_parsers.documents import detect_manuscript_format


@dataclass
class ResearchState:
    repo: Repository
    rev: str | None  # None → staged index
    commit: str | None

    @classmethod
    def load(cls, repo: Repository, rev: str | None) -> ResearchState:
        if rev in (None, "INDEX", ":"):
            return cls(repo, None, None)
        return cls(repo, rev, repo.resolve(rev))

    @property
    def label(self) -> str:
        return self.commit[:12] if self.commit else "staged"

    @cached_property
    def manifest(self) -> dict[str, ManifestEntry]:
        if self.commit is None:
            return {p: e.to_manifest() for p, e in self.repo.index.file_map().items()}
        return self.repo.commit_manifest(self.commit)

    @cached_property
    def graph(self) -> Graph:
        return self.repo.load_index_graph() if self.commit is None else self.repo.load_commit_graph(self.commit)

    def read_text(self, path: str) -> str | None:
        e = self.manifest.get(path)
        if not e or e.kind != "file" or not e.blob or not self.repo.store.has(e.blob):
            return None
        return self.repo.store.get_bytes(e.blob).decode("utf-8", errors="replace")

    def read_bytes(self, path: str) -> bytes | None:
        e = self.manifest.get(path)
        if not e or e.kind != "file" or not e.blob or not self.repo.store.has(e.blob):
            return None
        return self.repo.store.get_bytes(e.blob)

    def manuscripts(self) -> list:
        return [n for n in self.graph.nodes.values() if n.type == "manuscript"]

    def parse_manuscript(self, root: str, fmt: str | None = None) -> LatexDocument:
        cache = self.__dict__.setdefault("_ms_cache", {})
        if root not in cache:
            cache[root] = parse_manuscript(root, self.read_text, fmt or detect_manuscript_format(root), self.read_bytes)
        return cache[root]
