"""Research knowledge graph: node/edge vocabulary and traversal over a graph snapshot.

Edge direction convention: ``source --TYPE--> target`` reads "source TYPE target", e.g.
``run:abc --USES--> dataset:xyz`` and ``run:abc --SUPPORTS--> claim:q1``.

*Dependency* (what an object relies on) is derived from edges:

* forward-dependency types: the source depends on the target
* reverse-dependency types: the target depends on the source (a claim depends on the
  evidence that supports or contradicts it; a hypothesis depends on the runs that test it)

The *provenance* subgraph (``PROVENANCE_TYPES``) must be acyclic; this is enforced when
edges are staged.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

NODE_TYPES = {
    "research_question", "hypothesis", "assumption", "dataset", "dataset_split", "preprocessing",
    "methodology", "model", "code", "config", "run", "result", "metric", "figure", "table", "claim",
    "manuscript", "section", "citation", "note", "decision", "review_comment", "rebuttal", "release",
}

EDGE_TYPES = {
    "DEPENDS_ON", "DERIVED_FROM", "PRODUCED_BY", "USES", "EVALUATES", "SUPPORTS", "CONTRADICTS",
    "REFERENCES", "SUPERSEDES", "INVALIDATES", "IMPLEMENTS", "TESTS", "RESPONDS_TO", "COMPARES_WITH",
    "BELONGS_TO",
}

PROVENANCE_TYPES = {"DEPENDS_ON", "DERIVED_FROM", "PRODUCED_BY", "USES"}
FORWARD_DEP = PROVENANCE_TYPES | {"EVALUATES", "IMPLEMENTS", "REFERENCES"}
REVERSE_DEP = {"SUPPORTS", "CONTRADICTS", "TESTS"}
EVIDENCE_TYPES = {"SUPPORTS", "CONTRADICTS"}


def edge_key(edge_type: str, source: str, target: str) -> str:
    return f"{edge_type}|{source}|{target}"


def split_edge_key(key: str) -> tuple[str, str, str]:
    t, s, d = key.split("|", 2)
    return t, s, d


@dataclass
class Edge:
    key: str
    id: str
    type: str
    source: str
    target: str
    source_version: str | None
    target_version: str | None
    payload: dict


@dataclass
class Node:
    id: str
    type: str
    version_id: str
    payload: dict  # the full entity-version payload

    @property
    def data(self) -> dict:
        return self.payload["data"]

    @property
    def title(self) -> str:
        d = self.data
        return str(d.get("title") or d.get("name") or d.get("text") or self.id)


@dataclass
class Graph:
    nodes: dict[str, Node] = field(default_factory=dict)
    edges: dict[str, Edge] = field(default_factory=dict)
    _out: dict[str, list[Edge]] = field(default_factory=dict)
    _in: dict[str, list[Edge]] = field(default_factory=dict)

    def add_node(self, n: Node) -> None:
        self.nodes[n.id] = n

    def add_edge(self, e: Edge) -> None:
        self.edges[e.key] = e
        self._out.setdefault(e.source, []).append(e)
        self._in.setdefault(e.target, []).append(e)

    def out_edges(self, nid: str, types: Iterable[str] | None = None) -> list[Edge]:
        es = self._out.get(nid, [])
        if types is None:
            return list(es)
        ts = set(types)
        return [e for e in es if e.type in ts]

    def in_edges(self, nid: str, types: Iterable[str] | None = None) -> list[Edge]:
        es = self._in.get(nid, [])
        if types is None:
            return list(es)
        ts = set(types)
        return [e for e in es if e.type in ts]

    # ---------------------------------------------------------------- dependency view
    def dependencies(self, nid: str, include_proposed: bool = False) -> list[tuple[str, Edge]]:
        """Direct dependencies of ``nid`` as (node, edge) pairs."""
        out = []
        for e in self.out_edges(nid, FORWARD_DEP):
            if _active(e, include_proposed):
                out.append((e.target, e))
        for e in self.in_edges(nid, REVERSE_DEP):
            if _active(e, include_proposed):
                out.append((e.source, e))
        return out

    def dependents(self, nid: str, include_proposed: bool = False) -> list[tuple[str, Edge]]:
        out = []
        for e in self.in_edges(nid, FORWARD_DEP):
            if _active(e, include_proposed):
                out.append((e.source, e))
        for e in self.out_edges(nid, REVERSE_DEP):
            if _active(e, include_proposed):
                out.append((e.target, e))
        return out

    def _bfs(self, start: str, step: Callable[[str], list[tuple[str, Edge]]], max_depth: int | None):
        seen = {start: 0}
        order: list[tuple[str, int, Edge]] = []
        q = deque([start])
        while q:
            cur = q.popleft()
            d = seen[cur]
            if max_depth is not None and d >= max_depth:
                continue
            for nxt, e in sorted(step(cur), key=lambda x: (x[0], x[1].key)):
                if nxt not in seen:
                    seen[nxt] = d + 1
                    order.append((nxt, d + 1, e))
                    q.append(nxt)
        return order

    def ancestors(self, nid: str, max_depth: int | None = None, include_proposed: bool = False):
        """Everything ``nid`` transitively depends on: [(node, depth, via_edge)]."""
        return self._bfs(nid, lambda n: self.dependencies(n, include_proposed), max_depth)

    def descendants(self, nid: str, max_depth: int | None = None, include_proposed: bool = False):
        """Everything that transitively depends on ``nid``."""
        return self._bfs(nid, lambda n: self.dependents(n, include_proposed), max_depth)

    def dependency_paths(self, src: str, dst: str, limit: int = 10, max_len: int = 12) -> list[list[str]]:
        """All simple dependency paths src → … → dst (src depends on dst), shortest first."""
        paths: list[list[str]] = []
        q: deque[list[str]] = deque([[src]])
        while q and len(paths) < limit:
            path = q.popleft()
            if len(path) > max_len:
                continue
            last = path[-1]
            for nxt, _ in sorted(self.dependencies(last), key=lambda x: x[0]):
                if nxt in path:
                    continue
                np_ = [*path, nxt]
                if nxt == dst:
                    paths.append(np_)
                else:
                    q.append(np_)
        return paths

    def evidence_for(self, claim_id: str) -> dict[str, list[Edge]]:
        sup = [e for e in self.in_edges(claim_id, {"SUPPORTS"}) if e.payload["review_status"] != "rejected"]
        con = [e for e in self.in_edges(claim_id, {"CONTRADICTS"}) if e.payload["review_status"] != "rejected"]
        return {"supports": sup, "contradicts": con}

    def contradictions(self) -> list[Edge]:
        return [e for e in self.edges.values() if e.type == "CONTRADICTS" and e.payload["review_status"] != "rejected"]

    def orphans(self, types: Iterable[str] | None = None) -> list[str]:
        ts = set(types) if types else None
        return sorted(
            n for n, node in self.nodes.items()
            if (ts is None or node.type in ts) and not self._out.get(n) and not self._in.get(n)
        )

    def stale_edges(self) -> list[Edge]:
        """Dependency edges pinned to a version of the *depended-upon* entity that is no
        longer current (e.g. a run that USES dataset v1 after dataset v2 was registered, or a
        claim SUPPORTED by an older version of a run/result)."""
        out = []
        for e in self.edges.values():
            if e.type in FORWARD_DEP:
                dep, pinned = self.nodes.get(e.target), e.target_version
            elif e.type in REVERSE_DEP:
                dep, pinned = self.nodes.get(e.source), e.source_version
            else:
                continue
            if dep and pinned and pinned != dep.version_id:
                out.append(e)
        return sorted(out, key=lambda e: e.key)

    def subgraph(self, center: str, depth: int = 1, node_types: set[str] | None = None,
                 edge_types: set[str] | None = None) -> tuple[list[str], list[Edge]]:
        seen = {center}
        frontier = {center}
        for _ in range(depth):
            nxt = set()
            for n in frontier:
                for e in self._out.get(n, []) + self._in.get(n, []):
                    if edge_types and e.type not in edge_types:
                        continue
                    other = e.target if e.source == n else e.source
                    if node_types and other in self.nodes and self.nodes[other].type not in node_types:
                        continue
                    if other not in seen:
                        seen.add(other)
                        nxt.add(other)
            frontier = nxt
        edges = [e for e in self.edges.values() if e.source in seen and e.target in seen
                 and (not edge_types or e.type in edge_types)]
        return sorted(seen), sorted(edges, key=lambda e: e.key)

    def would_create_provenance_cycle(self, source: str, target: str) -> bool:
        """True if adding a provenance edge source→target closes a cycle."""
        if source == target:
            return True
        stack = [target]
        seen = set()
        while stack:
            cur = stack.pop()
            if cur == source:
                return True
            if cur in seen:
                continue
            seen.add(cur)
            for e in self._out.get(cur, []):
                if e.type in PROVENANCE_TYPES and e.payload["review_status"] != "rejected":
                    stack.append(e.target)
        return False


def _active(e: Edge, include_proposed: bool) -> bool:
    rs = e.payload["review_status"]
    return rs == "accepted" or (include_proposed and rs == "proposed")
