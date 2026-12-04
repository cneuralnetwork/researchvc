"""Scientific claim extraction and evidence suggestion.

Two extractors share one output shape:

* ``heuristic`` — deterministic cue-phrase + number classifier; always available offline
* ``model`` — LLM extraction with JSON-schema output; every returned quote must be an exact
  substring of an input sentence or it is discarded (no hallucinated claims)

Extracted claims are *candidates* (annotations) until a researcher accepts them.
"""

from __future__ import annotations

import hashlib
import re

from rvc_core.repo import Repository
from rvc_core.research import extract_numbers

from . import prompts
from .providers import ModelGateway
from .state import ResearchState

CUES = [
    ("comparative", re.compile(r"\b(outperform\w*|better than|worse than|higher than|lower than|compared (?:to|with)|"
                               r"improv\w+ (?:over|upon|by)|surpass\w*|beats?|exceed\w*|gains? of)\b", re.I)),
    ("causal", re.compile(r"\b(because|due to|leads? to|caus\w+|results? in|driven by|attribut\w+ to)\b", re.I)),
    ("novelty", re.compile(r"\b(first to|novel|we (?:propose|introduce|present)|new (?:method|approach|benchmark))\b", re.I)),
    ("generalization", re.compile(r"\b(generali[sz]\w*|across all|consistently|in all|universal\w*|robust(?:ly)? across)\b", re.I)),
    ("limitation", re.compile(r"\b(limitation\w*|fails? to|does not|do not|cannot|only (?:on|for)|restricted to)\b", re.I)),
    ("hypothesis", re.compile(r"\b(we hypothesi[sz]e|we conjecture|we expect|we posit)\b", re.I)),
    ("conclusion", re.compile(r"\b(we conclude|in conclusion|in summary|overall,|these results (?:show|suggest|indicate))\b", re.I)),
    ("methodological", re.compile(r"\b(we (?:use|train|fine-tune|evaluate|apply|adopt)|our method|is trained|is evaluated)\b", re.I)),
]
METRIC_WORDS = re.compile(r"\b(accuracy|f1|bleu|rouge|em\b|exact match|precision|recall|auc|loss|perplexity|"
                          r"score|error|points?|pp|%|percent)\b", re.I)


def _cid(path: str, line: int, text: str) -> str:
    return hashlib.sha256(f"{path}:{line}:{text}".encode()).hexdigest()[:16]


def classify(sentence: str) -> tuple[str, float] | None:
    nums = [n for n in extract_numbers(sentence) if not (1900 <= n["value"] <= 2100 and n["decimals"] == 0)]
    has_metric = bool(METRIC_WORDS.search(sentence))
    hits = [(cat, rx) for cat, rx in CUES if rx.search(sentence)]
    if nums and has_metric:
        cat = "comparative" if any(c == "comparative" for c, _ in hits) else "quantitative"
        return cat, 0.8 if cat == "comparative" else 0.75
    if hits:
        cat = hits[0][0]
        return cat, 0.55 if cat != "methodological" else 0.4
    return None


def heuristic_extract(doc, min_confidence: float = 0.5) -> list[dict]:
    out = []
    for s in doc.sentences:
        text = s["text"]
        if len(text) < 20 or text.count("$") > 4:
            continue
        r = classify(text)
        if not r or r[1] < min_confidence:
            continue
        cat, conf = r
        out.append({"candidate_id": _cid(s["file"], s["line"], text), "text": text, "category": cat,
                    "confidence": conf, "source": {"path": s["file"], "line": s["line"], "section": s.get("section"),
                                                   "section_title": s.get("section_title"), "quote": text},
                    "numbers": extract_numbers(text), "extractor": "heuristic", "model": None,
                    "prompt_version": None})
    return out


def model_extract(gw: ModelGateway, doc, batch: int = 60) -> list[dict]:
    out = []
    sents = doc.sentences
    for start in range(0, len(sents), batch):
        chunk = sents[start : start + batch]
        listing = "\n".join(f"[{i}] {s['text']}" for i, s in enumerate(chunk))
        c = gw.complete("extraction", prompts.CLAIMS_SYSTEM, prompts.wrap(doc.root, listing),
                        schema=prompts.CLAIMS_SCHEMA, prompt_version=prompts.CLAIMS_V)
        for item in c.data.get("claims", []):
            sid = item.get("sentence_id")
            if not isinstance(sid, int) or not 0 <= sid < len(chunk):
                continue
            s = chunk[sid]
            quote = item.get("quote", "").strip()
            if not quote or quote not in s["text"]:
                continue  # unsupported by the source text → drop
            out.append({"candidate_id": _cid(s["file"], s["line"], quote), "text": quote, "category": item["category"],
                        "confidence": max(0.0, min(1.0, float(item.get("confidence", 0.5)))),
                        "source": {"path": s["file"], "line": s["line"], "section": s.get("section"),
                                   "section_title": s.get("section_title"), "quote": s["text"]},
                        "numbers": extract_numbers(quote), "extractor": "model", "model": c.model,
                        "prompt_version": prompts.CLAIMS_V})
    return out


def extract_claims(repo: Repository, manuscript: str | None = None, rev: str | None = None,
                   use_model: bool = False, gw: ModelGateway | None = None) -> list[dict]:
    from .manuscripts import find_manuscript

    st = ResearchState.load(repo, rev)
    node = find_manuscript(st, manuscript)
    doc = st.parse_manuscript(node.data["root"], node.data.get("format"))
    cands = model_extract(gw, doc) if use_model and gw else heuristic_extract(doc)
    known = {(n.data.get("source", {}).get("path"), n.data.get("text")) for n in st.graph.nodes.values()
             if n.type == "claim"}
    for c in cands:
        c["manuscript"] = node.id
        c["already_registered"] = (c["source"]["path"], c["text"]) in known
    return cands


# ----------------------------------------------------------------------------- evidence suggestion


def _matches(quoted: dict, value: float) -> tuple[bool, float]:
    """Does a number as written in text match a metric value (allowing ×100 for percentages)?"""
    q, dec = quoted["value"], quoted["decimals"]
    for scale in (1, 100):
        v = round(value * scale, dec)
        if abs(v - q) < 10 ** (-dec) / 2 + 1e-9:
            return True, scale
    return False, 1


def suggest_evidence(st: ResearchState, claim_text: str, limit: int = 5) -> list[dict]:
    """Deterministically match numbers in a claim to run metrics and result values."""
    nums = [n for n in extract_numbers(claim_text) if n["decimals"] > 0 or n["percent"]]
    words = set(re.findall(r"[a-z]{4,}", claim_text.lower()))
    out = []
    for n in st.graph.nodes.values():
        if n.type == "run":
            metrics = {k: v.get("last") for k, v in (n.data.get("metrics") or {}).items()}
        elif n.type == "result":
            metrics = n.data.get("values") or {}
        else:
            continue
        for mname, mval in metrics.items():
            if not isinstance(mval, (int, float)):
                continue
            for q in nums:
                ok, scale = _matches(q, mval)
                if ok:
                    ctx = words & set(re.findall(r"[a-z]{4,}", f"{n.data.get('name', '')} {mname} "
                                                              f"{' '.join(map(str, (n.data.get('config') or {}).keys()))}".lower()))
                    conf = min(0.95, 0.6 + 0.1 * len(ctx) + (0.1 if q["decimals"] >= 2 else 0))
                    out.append({"entity": n.id, "metric": mname, "metric_value": mval, "quoted": q["value"],
                                "decimals": q["decimals"], "scale": scale, "confidence": round(conf, 2),
                                "reason": f"{q['raw']} matches {mname}={mval} (×{scale})"
                                          + (f"; shared terms: {', '.join(sorted(ctx))}" if ctx else "")})
    out.sort(key=lambda x: (-x["confidence"], x["entity"], x["metric"]))
    return out[:limit]
