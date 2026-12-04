"""Semantic diff between two research states.

All facts (counts, metric deltas, dataset changes, claim value changes) are computed
deterministically from structured data. An optional model *narration* explains the facts
and is returned separately, labelled as AI interpretation.
"""

from __future__ import annotations

import statistics
from typing import Any

from rvc_core.datasets import diff_dataset_versions
from rvc_core.diff import diff_manifests, diff_structured, is_probably_text, load_structured
from rvc_core.repo import Repository

from . import prompts
from .manuscripts import diff_documents
from .providers import ModelGateway
from .state import ResearchState

CONFIG_EXT = (".json", ".yaml", ".yml", ".toml")


def _run_key(n) -> str:
    return n.data.get("group") or n.data.get("name") or n.id


def _group_stats(nodes) -> dict:
    out: dict[str, list[float]] = {}
    for n in nodes:
        for m, v in (n.data.get("metrics") or {}).items():
            val = v.get("last")
            if isinstance(val, (int, float)):
                out.setdefault(m, []).append(val)
    res = {}
    for m, vals in out.items():
        res[m] = {"n": len(vals), "mean": statistics.fmean(vals),
                  "std": statistics.stdev(vals) if len(vals) > 1 else None}
    return res


def semantic_diff(repo: Repository, a: str | None, b: str | None) -> dict[str, Any]:
    A, B = ResearchState.load(repo, a), ResearchState.load(repo, b)
    md = diff_manifests(A.manifest, B.manifest)
    ga, gb = A.graph, B.graph
    out: dict[str, Any] = {"from": A.label, "to": B.label, "files": md.to_dict()}

    # ---- configs (key level)
    cfg_changes = []
    for p in md.modified:
        if p.lower().endswith(CONFIG_EXT):
            ba, bb = A.read_bytes(p), B.read_bytes(p)
            if ba is not None and bb is not None and is_probably_text(ba) and is_probably_text(bb):
                x, y = load_structured(p, ba), load_structured(p, bb)
                if isinstance(x, dict) and isinstance(y, dict):
                    cfg_changes.append({"path": p, "changes": diff_structured(x, y)})
    out["configs"] = cfg_changes

    # ---- entities by type
    def by_type(g, t):
        return {k: n for k, n in g.nodes.items() if n.type == t}

    # datasets
    ds = []
    for k, n in by_type(gb, "dataset").items():
        old = ga.nodes.get(k)
        if old is None:
            ds.append({"dataset": n.data.get("name"), "change": "added", "version": n.data.get("version_label"),
                       "records": n.data.get("records")})
        elif old.version_id != n.version_id:
            d = diff_dataset_versions(repo, old.version_id, n.version_id)
            stale_runs = [e.source for e in gb.in_edges(k, {"USES"}) if e.target_version != n.version_id]
            d["runs_on_previous_versions"] = sorted(stale_runs)
            ds.append({"change": "new_version", **d})
    for k, n in by_type(ga, "dataset").items():
        if k not in gb.nodes:
            ds.append({"dataset": n.data.get("name"), "change": "removed"})
    out["datasets"] = ds

    # runs
    ra, rb = by_type(ga, "run"), by_type(gb, "run")
    added_runs = [rb[k] for k in sorted(set(rb) - set(ra))]
    out["runs"] = {
        "added": [{"id": n.id, "name": n.data.get("name"), "status": n.data.get("status"),
                   "metrics": {m: v.get("last") for m, v in (n.data.get("metrics") or {}).items()}} for n in added_runs],
        "removed": sorted(set(ra) - set(rb)),
        "failed_added": [n.id for n in added_runs if n.data.get("status") != "succeeded"],
    }
    # metric comparison by run group/name: old state's runs vs new state's runs
    groups_a: dict[str, list] = {}
    groups_b: dict[str, list] = {}
    for n in ra.values():
        if n.data.get("status") == "succeeded":
            groups_a.setdefault(_run_key(n), []).append(n)
    for n in rb.values():
        if n.data.get("status") == "succeeded":
            groups_b.setdefault(_run_key(n), []).append(n)
    comparisons = []
    for g in sorted(set(groups_a) & set(groups_b)):
        if {n.id for n in groups_a[g]} == {n.id for n in groups_b[g]}:
            continue
        sa, sb = _group_stats(groups_a[g]), _group_stats(groups_b[g])
        for m in sorted(set(sa) & set(sb)):
            x, y = sa[m], sb[m]
            comp = {"group": g, "metric": m, "old_mean": x["mean"], "new_mean": y["mean"],
                    "delta": y["mean"] - x["mean"], "old_n": x["n"], "new_n": y["n"],
                    "old_std": x["std"], "new_std": y["std"]}
            spread = max(s for s in (x["std"] or 0, y["std"] or 0))
            comp["within_observed_variance"] = bool(spread) and abs(comp["delta"]) <= spread
            comp["note"] = ("no significance test performed" if x["n"] > 1 and y["n"] > 1
                            else "single run per side; variance unknown")
            comparisons.append(comp)
    out["metric_comparisons"] = comparisons

    # claims
    ca, cb = by_type(ga, "claim"), by_type(gb, "claim")
    claim_changes = []
    for k in sorted(set(ca) | set(cb)):
        x, y = ca.get(k), cb.get(k)
        if x is None:
            claim_changes.append({"claim": k, "change": "added", "text": y.data.get("text")})
        elif y is None:
            claim_changes.append({"claim": k, "change": "removed", "text": x.data.get("text")})
        elif x.version_id != y.version_id:
            c = {"claim": k, "change": "modified", "old": x.data.get("text"), "new": y.data.get("text"),
                 "field_changes": [d for d in diff_structured(x.data, y.data) if not d["key"].startswith("numbers")]}
            claim_changes.append(c)
    for k in sorted(set(cb)):
        eva = {e.source for e in ga.evidence_for(k)["supports"]} if k in ga.nodes else set()
        evb = {e.source for e in gb.evidence_for(k)["supports"]}
        if eva != evb:
            claim_changes.append({"claim": k, "change": "evidence", "added": sorted(evb - eva), "removed": sorted(eva - evb)})
    out["claims"] = claim_changes

    # hypotheses / decisions / reviews
    def status_changes(t):
        res = []
        xa, xb = by_type(ga, t), by_type(gb, t)
        for k in sorted(set(xa) | set(xb)):
            x, y = xa.get(k), xb.get(k)
            if x is None:
                res.append({"id": k, "change": "added", "title": y.title, "status": y.data.get("status")})
            elif y is None:
                res.append({"id": k, "change": "removed", "title": x.title})
            elif x.data.get("status") != y.data.get("status"):
                res.append({"id": k, "change": "status", "title": y.title, "old": x.data.get("status"),
                            "new": y.data.get("status")})
        return res

    out["hypotheses"] = status_changes("hypothesis")
    out["decisions"] = status_changes("decision")
    out["reviews"] = status_changes("review_comment")
    out["edges"] = {"added": sorted(set(gb.edges) - set(ga.edges)), "removed": sorted(set(ga.edges) - set(gb.edges))}

    # manuscripts
    ms = []
    for k, n in by_type(gb, "manuscript").items():
        root = str(n.data.get("root"))
        try:
            db = B.parse_manuscript(root, n.data.get("format"))
            old = ga.nodes.get(k)
            da = A.parse_manuscript(str(old.data.get("root")), old.data.get("format")) if old else None
        except Exception as e:  # noqa: BLE001
            ms.append({"manuscript": k, "error": str(e)})
            continue
        if da is None:
            ms.append({"manuscript": k, "change": "added", "sections": len(db.sections)})
            continue
        files = set(da.files) | set(db.files)
        if not any(p in md.added or p in md.modified or p in md.removed for p in files):
            continue
        ms.append({"manuscript": k, "root": root, "change": "modified", **diff_documents(da, db)})
    out["manuscripts"] = ms

    out["observations"] = _observations(out, gb)
    return out


def _observations(d: dict, gb) -> list[str]:
    """Deterministic, rule-based observations derived from the facts above."""
    obs = []
    for ds in d["datasets"]:
        if ds.get("change") == "new_version":
            r = ds["records"]
            obs.append(f"Dataset {ds['dataset']} changed {ds['from']} → {ds['to']}: {r['old']} → {r['new']} records "
                       f"({r['delta']:+d}).")
            if ds.get("runs_on_previous_versions"):
                obs.append(f"{len(ds['runs_on_previous_versions'])} run(s) still reference an earlier version of "
                           f"{ds['dataset']}.")
                claims = set()
                for rid in ds["runs_on_previous_versions"]:
                    for n, _, _ in gb.descendants(rid):
                        if gb.nodes.get(n) and gb.nodes[n].type == "claim":
                            claims.add(n)
                if claims:
                    obs.append(f"{len(claims)} claim(s) depend on results from the earlier dataset version; verify "
                               "comparability before updating the manuscript.")
    for c in d["metric_comparisons"]:
        pts = c["delta"] * (100 if abs(c["old_mean"]) <= 1 and abs(c["new_mean"]) <= 1 else 1)
        unit = " percentage points" if abs(c["old_mean"]) <= 1 else ""
        tail = " (within observed variance)" if c["within_observed_variance"] else ""
        obs.append(f"{c['group']}: {c['metric']} {c['old_mean']:.4g} → {c['new_mean']:.4g} ({pts:+.2f}{unit}){tail}.")
    if d["runs"]["failed_added"]:
        obs.append(f"{len(d['runs']['failed_added'])} new run(s) did not succeed; they are kept as negative results.")
    for m in d["manuscripts"]:
        if m.get("change") == "modified":
            nc = len(m.get("numeric_changes", []))
            if nc:
                obs.append(f"Manuscript {m['root']}: {nc} numeric change(s) in prose or tables.")
            if m["citations"]["added"] or m["citations"]["removed"]:
                obs.append(f"Citations: +{len(m['citations']['added'])} / -{len(m['citations']['removed'])}.")
    for h in d["hypotheses"]:
        if h["change"] == "status":
            obs.append(f"Hypothesis '{h['title']}' moved {h['old']} → {h['new']}.")
    return obs


def narrate(gw: ModelGateway, facts: dict) -> dict:
    """AI interpretation of deterministic facts. Numbers not present in the facts are flagged."""
    import json
    import re

    c = gw.complete("synthesis", prompts.NARRATE_SYSTEM, prompts.facts_block(facts), schema=prompts.NARRATE_SCHEMA,
                    prompt_version=prompts.NARRATE_V)
    blob = json.dumps(facts, default=str)
    text = json.dumps(c.data)
    fact_nums = {float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", blob)}
    unsupported = sorted({x for x in re.findall(r"(?<![\w.])-?\d+\.\d+", text) if float(x) not in fact_nums
                          and round(float(x) / 100, 6) not in {round(v, 6) for v in fact_nums}
                          and round(float(x) * 100, 6) not in {round(v * 1, 6) for v in fact_nums}})
    return {"interpretation": c.data, "model": c.model, "prompt_version": prompts.NARRATE_V,
            "unsupported_numbers": unsupported, "label": "AI-generated interpretation — verify against the facts"}


def render(d: dict) -> str:
    lines = [f"Semantic diff {d['from']} → {d['to']}", ""]
    f = d["files"]
    lines.append(f"Files: +{len(f['added'])} ~{len(f['modified'])} -{len(f['removed'])} "
                 f"renamed {len(f['renamed'])}")
    if d["observations"]:
        lines += ["", "Scientific changes detected:"] + [f"  • {o}" for o in d["observations"]]
    if d["runs"]["added"]:
        lines += ["", "Runs added:"]
        for r in d["runs"]["added"]:
            ms = ", ".join(f"{k}={v:.4g}" for k, v in list(r["metrics"].items())[:4] if isinstance(v, (int, float)))
            lines.append(f"  {r['status']:<11} {r['name']} ({r['id']}) {ms}")
    for c in d["configs"]:
        lines += ["", f"Config {c['path']}:"]
        for ch in c["changes"][:20]:
            lines.append(f"  {ch['key']}: {ch.get('old', '∅')} → {ch.get('new', '∅')}")
    for c in d["claims"]:
        if c["change"] == "modified":
            lines += ["", f"Claim {c['claim']} changed:", f"  - {c['old']}", f"  + {c['new']}"]
        elif c["change"] == "evidence":
            lines.append(f"Claim {c['claim']} evidence: +{c['added']} -{c['removed']}")
        else:
            lines.append(f"Claim {c['change']}: {c['text']}")
    for m in d["manuscripts"]:
        if m.get("change") == "modified":
            s = m["sections"]
            lines += ["", f"Manuscript {m['root']}: sections +{len(s['added'])} -{len(s['removed'])} "
                          f"~{len(s['modified'])}"]
            for nc in m["numeric_changes"][:10]:
                if "table" in nc:
                    lines.append(f"  Table {nc['table']} {nc['row']}/{nc['col']}: {nc['old']} → {nc['new']}")
                else:
                    lines.append(f"  {nc['file']}:{nc['line']} numbers {nc['old_numbers']} → {nc['new_numbers']}")
    if d["datasets"]:
        lines.append("")
        for ds in d["datasets"]:
            if ds.get("change") == "new_version":
                bk = ds.get("by_key") or ds.get("by_content") or {}
                lines.append(f"Dataset {ds['dataset']} {ds['from']}→{ds['to']}: +{bk.get('added', 0)} "
                             f"-{bk.get('removed', 0)} ~{bk.get('modified', 0)} records; schema "
                             f"+{ds['schema']['added_fields']} -{ds['schema']['removed_fields']}")
            else:
                lines.append(f"Dataset {ds.get('dataset')} {ds['change']}")
    return "\n".join(lines)
