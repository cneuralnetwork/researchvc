"""Impact analysis: what may be affected when an entity changes.

Distinguishes three properties that must not be conflated:

* historical validity — an old result remains a correct record of what was run
* reproducibility     — whether the bytes/code/env to re-run it are available
* current applicability — whether it reflects the *current* version of its inputs
"""

from __future__ import annotations

from rvc_core.repo import Repository

from .state import ResearchState


def impact(repo: Repository, entity: str, rev: str | None = None) -> dict:
    st = ResearchState.load(repo, rev)
    g = st.graph
    if entity not in g.nodes:
        raise KeyError(entity)
    node = g.nodes[entity]
    desc = g.descendants(entity, include_proposed=False)
    groups: dict[str, list[dict]] = {}
    for nid, depth, via in desc:
        n = g.nodes.get(nid)
        if not n:
            continue
        pinned_old = False
        if via.type in ("USES", "DERIVED_FROM", "DEPENDS_ON", "PRODUCED_BY") and via.target == entity:
            pinned_old = bool(via.target_version and via.target_version != node.version_id)
        groups.setdefault(n.type, []).append({
            "id": nid, "title": n.title, "depth": depth, "via": via.type,
            "uses_previous_version": pinned_old,
            "current_applicability": "uses previous version" if pinned_old else "unknown/current",
            "historical_validity": "unchanged",
        })
    direct_old = [x for x in groups.get("run", []) if x["uses_previous_version"]]
    summary = []
    label = node.data.get("version_label") or f"v{node.payload['version']}"
    if direct_old:
        summary.append(f"{len(direct_old)} run(s) reference an earlier version than {node.data.get('name', entity)} {label}.")
    for t, word in (("result", "result(s)"), ("table", "table(s)"), ("figure", "figure(s)"), ("claim", "manuscript claim(s)")):
        if groups.get(t):
            summary.append(f"{len(groups[t])} {word} transitively depend on {entity}.")
    if not summary:
        summary.append("No recorded downstream dependents.")
    return {"entity": entity, "type": node.type, "current_version": node.version_id, "version_label": label,
            "affected": {k: sorted(v, key=lambda x: (x["depth"], x["id"])) for k, v in sorted(groups.items())},
            "summary": summary,
            "note": "A newer version does not invalidate earlier results; it changes their current applicability."}
