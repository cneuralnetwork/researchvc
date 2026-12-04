"""Domain API for first-class research objects.

All functions *stage* changes in the index; they become history on the next commit.
"""

from __future__ import annotations

import re
from typing import Any

from .errors import ValidationError
from .repo import Repository

HYPOTHESIS_STATES = ["proposed", "investigating", "supported", "contradicted", "inconclusive", "abandoned",
                     "superseded"]
CLAIM_CATEGORIES = ["quantitative", "comparative", "methodological", "novelty", "causal", "generalization",
                    "limitation", "hypothesis", "conclusion", "other"]
CLAIM_STATUSES = ["asserted", "supported", "disputed", "retracted"]
DECISION_STATES = ["proposed", "accepted", "superseded", "reverted"]
REVIEW_STATES = ["open", "addressed", "wontfix", "deferred"]

_NUM_RE = re.compile(r"(?<![\w.])[-+]?\d+(?:\.\d+)?(?:\s?%)?")


def _check(value: str, allowed: list[str], what: str) -> None:
    if value not in allowed:
        raise ValidationError(f"{what} must be one of {', '.join(allowed)}; got {value!r}")


# ---------------------------------------------------------------------------- hypotheses


def add_hypothesis(repo: Repository, statement: str, *, title: str | None = None, rationale: str = "",
                   status: str = "proposed", question: str | None = None) -> str:
    _check(status, HYPOTHESIS_STATES, "status")
    eid, _ = repo.stage_entity("hypothesis", {
        "title": title or statement[:80], "statement": statement, "status": status, "rationale": rationale,
        "status_history": [{"status": status, "at": repo.now(), "reason": "created"}],
    })
    if question:
        repo.stage_edge("BELONGS_TO", eid, question)
    return eid


def set_hypothesis_status(repo: Repository, eid: str, status: str, reason: str = "") -> str:
    _check(status, HYPOTHESIS_STATES, "status")
    cur = repo.entity_head(eid)
    if not cur or cur["entity_type"] != "hypothesis":
        raise ValidationError(f"{eid} is not a hypothesis")
    hist = list(cur["data"].get("status_history", []))
    hist.append({"status": status, "at": repo.now(), "reason": reason})
    return repo.update_entity(eid, status=status, status_history=hist)


def link_run_to_hypothesis(repo: Repository, run_id: str, hyp_id: str, outcome: str = "tests") -> str:
    """outcome: tests | supports | contradicts."""
    et = {"tests": "TESTS", "supports": "SUPPORTS", "contradicts": "CONTRADICTS"}[outcome]
    return repo.stage_edge(et, run_id, hyp_id)


# ---------------------------------------------------------------------------- claims


def extract_numbers(text: str) -> list[dict]:
    out = []
    for m in _NUM_RE.finditer(text):
        raw = m.group(0)
        pct = raw.strip().endswith("%")
        num = raw.replace("%", "").strip()
        try:
            v = float(num)
        except ValueError:
            continue
        decimals = len(num.split(".")[1]) if "." in num else 0
        out.append({"raw": raw.strip(), "value": v, "decimals": decimals, "percent": pct})
    return out


def add_claim(repo: Repository, text: str, *, category: str = "other", source: dict | None = None,
              values: list[dict] | None = None, status: str = "asserted", origin: str = "declared",
              extraction: dict | None = None) -> str:
    """Register a scientific claim.

    ``source`` locates the claim: {"path": ..., "line": ..., "quote": ...}. ``values`` binds
    numbers in the claim to evidence: [{"quoted": 71.2, "decimals": 1, "scale": 100,
    "run": "run:..", "metric": "accuracy"}]. A claim is an *assertion*; it is never treated
    as verified merely because it is registered.
    """
    _check(category, CLAIM_CATEGORIES, "category")
    _check(status, CLAIM_STATUSES, "status")
    data: dict[str, Any] = {
        "text": text, "category": category, "status": status, "source": source or {}, "values": values or [],
        "origin": origin, "numbers": extract_numbers(text),
    }
    if extraction:
        data["extraction"] = extraction
    eid, _ = repo.stage_entity("claim", data)
    return eid


def link_evidence(repo: Repository, claim_id: str, evidence_id: str, *, relation: str = "supports",
                  metric: str | None = None, quoted_value: float | None = None, scale: float = 1.0,
                  decimals: int | None = None, origin: str = "declared", confidence: float | None = None,
                  model: str | None = None, prompt_version: str | None = None, created_by: str | None = None,
                  note: str = "") -> str:
    """Attach evidence (run/result/figure/table/dataset/note/citation) to a claim."""
    et = {"supports": "SUPPORTS", "contradicts": "CONTRADICTS"}.get(relation)
    if not et:
        raise ValidationError("relation must be supports or contradicts")
    ev: list[dict] = []
    if metric:
        ev.append({"kind": "metric", "entity": evidence_id, "metric": metric})
    eid = repo.stage_edge(et, evidence_id, claim_id, origin=origin, evidence=ev, confidence=confidence, model=model,
                          prompt_version=prompt_version, created_by=created_by, note=note)
    if metric and quoted_value is not None:
        cur = repo.entity_head(claim_id)
        assert cur
        vals = [v for v in cur["data"].get("values", []) if not (v.get("run") == evidence_id and v.get("metric") == metric)]
        vals.append({"quoted": quoted_value, "scale": scale, "decimals": decimals, "run": evidence_id, "metric": metric})
        repo.update_entity(claim_id, values=vals)
        # re-pin edge to the new claim version
        eid = repo.stage_edge(et, evidence_id, claim_id, origin=origin, evidence=ev, confidence=confidence,
                              model=model, prompt_version=prompt_version, created_by=created_by, note=note)
    return eid


# ---------------------------------------------------------------------------- notes / decisions


def add_note(repo: Repository, body: str, *, title: str | None = None, tags: list[str] | None = None,
             about: list[str] | None = None) -> str:
    eid, _ = repo.stage_entity("note", {"title": title or body.strip().splitlines()[0][:80] if body.strip() else "note",
                                        "body": body, "tags": sorted(set(tags or []))})
    for a in about or []:
        repo.stage_edge("REFERENCES", eid, a)
    return eid


def add_decision(repo: Repository, title: str, *, context: str = "", alternatives: list[str] | None = None,
                 rationale: str = "", status: str = "accepted", evidence: list[str] | None = None,
                 supersedes: str | None = None, related: list[str] | None = None) -> str:
    _check(status, DECISION_STATES, "status")
    eid, _ = repo.stage_entity("decision", {
        "title": title, "context": context, "alternatives": alternatives or [], "rationale": rationale,
        "status": status, "decided_at": repo.now(),
    })
    for ev in evidence or []:
        repo.stage_edge("SUPPORTS", ev, eid)
    for r in related or []:
        repo.stage_edge("REFERENCES", eid, r)
    if supersedes:
        repo.stage_edge("SUPERSEDES", eid, supersedes)
        repo.update_entity(supersedes, status="superseded")
        # re-pin after updating target version
        repo.stage_edge("SUPERSEDES", eid, supersedes)
    return eid


# ---------------------------------------------------------------------------- reviews


def add_review_comment(repo: Repository, text: str, *, reviewer: str, release: str | None = None,
                       section: str | None = None, severity: str = "major", about: list[str] | None = None) -> str:
    eid, _ = repo.stage_entity("review_comment", {
        "text": text, "reviewer": reviewer, "release": release, "section": section, "severity": severity,
        "status": "open",
    })
    for a in about or []:
        repo.stage_edge("REFERENCES", eid, a)
    return eid


def add_rebuttal(repo: Repository, comment_id: str, text: str, *, status: str = "addressed",
                 changes: list[str] | None = None, commits: list[str] | None = None) -> str:
    _check(status, REVIEW_STATES, "status")
    eid, _ = repo.stage_entity("rebuttal", {"text": text, "comment": comment_id, "commits": commits or [],
                                            "status": status})
    repo.update_entity(comment_id, status=status)
    repo.stage_edge("RESPONDS_TO", eid, comment_id)
    for c in changes or []:
        repo.stage_edge("REFERENCES", eid, c)
    return eid


# ---------------------------------------------------------------------------- generic


def add_entity(repo: Repository, entity_type: str, data: dict, slug: str | None = None) -> str:
    eid, _ = repo.stage_entity(entity_type, data, slug=slug)
    return eid


def timeline(repo: Repository, rev: str | None = None, types: set[str] | None = None) -> list[dict]:
    """Chronological intellectual history: every version of decisions/hypotheses/claims/notes."""
    types = types or {"decision", "hypothesis", "note", "claim", "review_comment", "rebuttal", "release"}
    g = repo.load_graph(rev)
    events = []
    for n in g.nodes.values():
        if n.type not in types:
            continue
        for v in repo.entity_history(n.id, rev):
            d = v["data"]
            events.append({"at": v["created_at"], "entity": n.id, "type": n.type, "version": v["version"],
                           "title": d.get("title") or d.get("text", "")[:100], "status": d.get("status"),
                           "author": v["author"].get("name")})
    return sorted(events, key=lambda e: (e["at"], e["entity"], e["version"]))
