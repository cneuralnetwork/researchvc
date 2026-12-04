"""Conversational research history with hybrid retrieval and citation validation.

Retrieval combines: structured intents (failed runs, evidence of a claim, when something
was introduced), BM25 keyword search, embedding similarity (offline hash embeddings by
default), one-hop graph expansion, and commit-history search. Every source returned is a
real internal object (entity id, commit id, or file:line).

With AI available, the model answers using only numbered sources; cited ids are validated
and uncited/unknown references are stripped. Without AI, a deterministic answer lists the
retrieved evidence.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Any

from rvc_core.repo import Repository

from . import prompts
from .providers import ModelGateway, cosine
from .state import ResearchState

_TOK = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
STOP = set("the a an of to in on for and or is are was were be been what which who when why how did do does we our "
           "this that with by from it its as at have has had can could would should about so far than".split())


def toks(s: str) -> list[str]:
    return [t for t in _TOK.findall(s.lower()) if t not in STOP]


@dataclass
class Doc:
    id: str
    kind: str
    title: str
    text: str
    ref: dict


def entity_text(n) -> str:
    d = n.data
    parts = [n.type.replace("_", " "), str(d.get("title") or d.get("name") or ""), str(d.get("text") or ""),
             str(d.get("statement") or ""), str(d.get("rationale") or ""), str(d.get("context") or ""),
             str(d.get("body") or ""), str(d.get("status") or "")]
    if n.type == "run":
        parts.append(" ".join(f"{k} {v.get('last')}" for k, v in (d.get("metrics") or {}).items()))
        parts.append(" ".join(f"{k}" for k in (d.get("config") or {})))
        parts.append(" ".join(d.get("notes") or []))
    if n.type == "decision":
        parts.append(" ".join(d.get("alternatives") or []))
    if n.type == "dataset":
        parts.append(f"{d.get('version_label')} {d.get('records')} records")
    return " ".join(p for p in parts if p)


def build_corpus(repo: Repository, st: ResearchState, max_commits: int = 500) -> list[Doc]:
    docs = []
    for n in st.graph.nodes.values():
        docs.append(Doc(n.id, n.type, n.title[:120], entity_text(n), {"entity": n.id, "version": n.version_id}))
    head = st.commit or repo.head_commit()
    if head:
        for c in repo.iter_ancestry(head, limit=max_commits):
            cm = repo.read_commit(c)
            docs.append(Doc(f"commit:{c[:12]}", "commit", cm.message.strip().splitlines()[0][:120],
                            f"commit {cm.message} {cm.author.get('name')} {cm.created_at}",
                            {"commit": c, "created_at": cm.created_at}))
    for m in st.manuscripts():
        try:
            doc = st.parse_manuscript(m.data["root"], m.data.get("format"))
        except Exception:  # noqa: BLE001,S112 — an unparseable manuscript is skipped for retrieval
            continue
        for s in doc.sentences:
            docs.append(Doc(f"{s['file']}:{s['line']}", "manuscript", f"{s.get('section_title') or ''}"[:80],
                            s["text"], {"path": s["file"], "line": s["line"], "manuscript": m.id}))
    return docs


class Retriever:
    def __init__(self, docs: list[Doc], gw: ModelGateway | None = None):
        self.docs = docs
        self.gw = gw
        self.tf = [Counter(toks(d.title + " " + d.text)) for d in docs]
        self.len = [sum(t.values()) for t in self.tf]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 1
        df: Counter = Counter()
        for t in self.tf:
            df.update(t.keys())
        n = len(docs)
        self.idf = {k: math.log(1 + (n - v + 0.5) / (v + 0.5)) for k, v in df.items()}
        self._emb: list[list[float]] | None = None

    def bm25(self, q: str) -> list[float]:
        qt = toks(q)
        out = []
        for tf, ln in zip(self.tf, self.len, strict=False):
            s = 0.0
            for t in qt:
                f = tf.get(t, 0)
                if f:
                    s += self.idf.get(t, 0) * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * ln / self.avg))
            out.append(s)
        return out

    def dense(self, q: str) -> list[float]:
        if not self.gw:
            from .providers import hash_embedding

            if self._emb is None:
                self._emb = [hash_embedding(d.title + " " + d.text) for d in self.docs]
            qv = hash_embedding(q)
        else:
            if self._emb is None:
                self._emb, _ = self.gw.embed([d.title + " " + d.text for d in self.docs])
            qv = self.gw.embed([q])[0][0]
        return [cosine(qv, v) for v in self._emb]

    def search(self, q: str, k: int = 8) -> list[tuple[Doc, float]]:
        b = self.bm25(q)
        mb = max(b) or 1.0
        d = self.dense(q)
        scores = [0.65 * (x / mb) + 0.35 * max(y, 0) for x, y in zip(b, d, strict=False)]
        order = sorted(range(len(self.docs)), key=lambda i: -scores[i])
        return [(self.docs[i], scores[i]) for i in order[:k] if scores[i] > 0.05]


def structured_hits(q: str, st: ResearchState, repo: Repository) -> tuple[list[Doc], list[str]]:
    """Intent-driven lookups answered exactly from structured data."""
    ql = q.lower()
    g = st.graph
    out: list[Doc] = []
    facts: list[str] = []
    if re.search(r"\bfail(ed|ures?)?\b|negative result|didn'?t work|abandon", ql):
        runs = [n for n in g.nodes.values() if n.type == "run" and n.data.get("status") != "succeeded"]
        for n in runs:
            out.append(Doc(n.id, "run", n.title, entity_text(n), {"entity": n.id}))
        facts.append(f"{len(runs)} run(s) did not succeed: " + ", ".join(f"{n.data.get('name')} ({n.data.get('status')})"
                                                                         for n in runs[:15]))
        hyps = [n for n in g.nodes.values() if n.type == "hypothesis" and n.data.get("status") in
                ("abandoned", "contradicted", "superseded")]
        for n in hyps:
            out.append(Doc(n.id, "hypothesis", n.title, entity_text(n), {"entity": n.id}))
        if hyps:
            facts.append(f"{len(hyps)} hypothesis/es abandoned, contradicted or superseded.")
    if re.search(r"\b(support|evidence|produced|which experiment|which run|where .* come from)\b", ql):
        for n in g.nodes.values():
            if n.type in ("claim", "table", "figure", "result") and any(t in ql for t in toks(n.title) if len(t) > 3):
                for e in g.evidence_for(n.id)["supports"] + g.out_edges(n.id, {"PRODUCED_BY", "DERIVED_FROM"}):
                    other = e.source if e.target == n.id else e.target
                    on = g.nodes.get(other)
                    if on:
                        out.append(Doc(on.id, on.type, on.title, entity_text(on), {"entity": on.id}))
                        facts.append(f"{n.id} ← {e.type} — {on.id}")
    m = re.search(r"when (?:did|was) (?:we )?(?:introduce|add|create|register)\w*\s+(.*)", ql)
    if m:
        target = set(toks(m.group(1)))
        for n in g.nodes.values():
            if target & set(toks(n.title + " " + n.type)):
                first = n.payload
                hist = repo.entity_history(n.id, st.commit and st.commit)
                if hist:
                    first = hist[-1]
                out.append(Doc(n.id, n.type, n.title, entity_text(n), {"entity": n.id}))
                facts.append(f"{n.id} first version created at {first['created_at']} by {first['author'].get('name')}")
    return out, facts


def ask(repo: Repository, question: str, rev: str | None = "HEAD", gw: ModelGateway | None = None,
        use_ai: bool = True, k: int = 8) -> dict:
    if rev == "HEAD" and not repo.head_commit():
        rev = None
    st = ResearchState.load(repo, rev)
    docs = build_corpus(repo, st)
    retr = Retriever(docs, gw if (gw and gw.cfg.embedding_provider == "same" and gw.available()) else None)
    hits = retr.search(question, k)
    sdocs, facts = structured_hits(question, st, repo)
    seen: set[str] = set()
    sources: list[Doc] = []
    for d in sdocs + [h for h, _ in hits]:
        if d.id not in seen:
            seen.add(d.id)
            sources.append(d)
    # one-hop graph expansion for entity hits
    for d in list(sources[:4]):
        if d.kind not in ("commit", "manuscript") and d.id in st.graph.nodes:
            for nid, e in st.graph.dependencies(d.id)[:3]:
                n = st.graph.nodes.get(nid)
                if n and nid not in seen:
                    seen.add(nid)
                    sources.append(Doc(nid, n.type, n.title, entity_text(n), {"entity": nid, "via": e.type}))
    sources = sources[: k + 4]
    numbered: list[dict[str, Any]] = [{"sid": f"S{i + 1}", "id": d.id, "kind": d.kind, "title": d.title, "snippet": d.text[:400],
                 "ref": d.ref} for i, d in enumerate(sources)]
    result = {"question": question, "state": st.label, "sources": numbered, "structured_facts": facts}
    if not numbered:
        result.update(answer="The recorded research history contains nothing relevant to this question.",
                      mode="retrieval", confidence="insufficient")
        return result
    if use_ai and gw is not None and gw.available():
        listing = "\n\n".join(f"[{s['sid']}] ({s['kind']} {s['id']}) {s['title']}\n{s['snippet']}" for s in numbered)
        user = (f"QUESTION: {question}\n\n" + ("STRUCTURED FACTS:\n" + "\n".join(facts) + "\n\n" if facts else "")
                + prompts.wrap("research-history", listing))
        c = gw.complete("synthesis", prompts.ASK_SYSTEM, user, schema=prompts.ASK_SCHEMA, prompt_version=prompts.ASK_V)
        valid = {s["sid"] for s in numbered}
        cited = [x for x in c.data.get("cited", []) if x in valid]
        answer = re.sub(r"\[(S\d+)\]", lambda m: m.group(0) if m.group(1) in valid else "[unverified]", c.data["answer"])
        result.update(answer=answer, cited=cited, mode="ai", model=c.model, confidence=c.data.get("confidence"),
                      label="AI-generated answer grounded in the listed sources")
        return result
    lines = []
    if facts:
        lines += facts
    lines += [f"[{s['sid']}] {s['kind']} {s['id']}: {s['title'] or s['snippet'][:120]}" for s in numbered[:k]]
    result.update(answer="\n".join(lines), mode="retrieval",
                  confidence="n/a (no model configured — showing retrieved records)")
    return result
