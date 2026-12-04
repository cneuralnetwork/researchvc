"""Suggested research-oriented commit messages (facts deterministic; interpretation optional AI)."""

from __future__ import annotations

from rvc_core.repo import Repository

from . import prompts
from .providers import ModelGateway
from .semantic_diff import semantic_diff


def staged_facts(repo: Repository) -> dict:
    head = repo.head_commit()
    if head:
        return semantic_diff(repo, head, None)
    return semantic_diff_initial(repo)


def semantic_diff_initial(repo: Repository) -> dict:
    from .state import ResearchState

    st = ResearchState.load(repo, None)
    runs = [n for n in st.graph.nodes.values() if n.type == "run"]
    return {"from": "(empty)", "to": "staged", "files": {"added": sorted(st.manifest), "modified": [], "removed": [],
                                                          "renamed": [], "mode_changed": []},
            "runs": {"added": [{"id": n.id, "name": n.data.get("name"), "status": n.data.get("status"),
                                "metrics": {k: v.get("last") for k, v in (n.data.get("metrics") or {}).items()}}
                               for n in runs], "removed": [], "failed_added": []},
            "observations": [], "configs": [], "claims": [], "hypotheses": [], "decisions": [], "datasets": [],
            "manuscripts": [], "metric_comparisons": [], "edges": {"added": [], "removed": []}, "reviews": []}


def deterministic_message(f: dict) -> dict:
    bullets: list[str] = []
    files = f["files"]
    runs = f["runs"]["added"]
    if runs:
        ok = sum(1 for r in runs if r["status"] == "succeeded")
        bullets.append(f"Added {len(runs)} experimental run(s) ({ok} succeeded, {len(runs) - ok} not).")
    for c in f.get("configs", []):
        keys = ", ".join(ch["key"] for ch in c["changes"][:4])
        bullets.append(f"Changed configuration {c['path']}: {keys}.")
    for d in f.get("datasets", []):
        if d.get("change") == "new_version":
            bullets.append(f"Registered {d['dataset']} {d['to']} ({d['records']['old']} → {d['records']['new']} records).")
        elif d.get("change") == "added":
            bullets.append(f"Registered dataset {d['dataset']} {d.get('version')}.")
    bullets.extend(f.get("observations", []))
    for h in f.get("hypotheses", []):
        if h["change"] == "added":
            bullets.append(f"Proposed hypothesis: {h['title']}.")
    for d in f.get("decisions", []):
        if d["change"] == "added":
            bullets.append(f"Recorded decision: {d['title']}.")
    n_claims = [c for c in f.get("claims", []) if c["change"] in ("added", "modified")]
    if n_claims:
        bullets.append(f"Added/updated {len(n_claims)} claim(s).")
    for m in f.get("manuscripts", []):
        if m.get("change") == "modified":
            bullets.append(f"Updated manuscript {m['root']} ({len(m['sections']['modified'])} section(s) changed).")
    nfiles = len(files["added"]) + len(files["modified"]) + len(files["removed"])
    if nfiles:
        bullets.append(f"Files: +{len(files['added'])} ~{len(files['modified'])} -{len(files['removed'])}.")
    # subject
    if runs:
        names = sorted({r["name"] for r in runs})
        subject = f"Run {', '.join(names[:3])}{' and more' if len(names) > 3 else ''}"
    elif f.get("datasets"):
        subject = f"Update dataset {f['datasets'][0].get('dataset')}"
    elif f.get("manuscripts"):
        subject = "Revise manuscript"
    elif f.get("hypotheses"):
        subject = f"Record hypothesis: {f['hypotheses'][0]['title']}"[:72]
    elif nfiles:
        subject = f"Update {nfiles} file(s)"
    else:
        subject = "Update research state"
    seen = set()
    uniq = [b for b in bullets if not (b in seen or seen.add(b))]
    return {"subject": subject[:72], "facts": uniq, "interpretation": [], "generator": "deterministic"}


def suggest_commit_message(repo: Repository, gw: ModelGateway | None = None, use_ai: bool = False) -> dict:
    facts = staged_facts(repo)
    base = deterministic_message(facts)
    if use_ai and gw is not None and gw.available():
        slim = {k: facts[k] for k in ("observations", "runs", "configs", "datasets", "hypotheses", "decisions",
                                      "metric_comparisons") if k in facts}
        c = gw.complete("synthesis", prompts.COMMIT_SYSTEM, prompts.facts_block(slim), schema=prompts.COMMIT_SCHEMA,
                        prompt_version=prompts.COMMIT_V)
        return {"subject": c.data["subject"][:72], "facts": base["facts"], "interpretation": c.data["interpretation"],
                "generator": "ai", "model": c.model}
    return base


def format_message(m: dict) -> str:
    lines = [m["subject"], ""]
    lines += [f"- {b}" for b in m["facts"]]
    if m.get("interpretation"):
        lines += ["", "Interpretation (AI-suggested):"] + [f"- {b}" for b in m["interpretation"]]
    return "\n".join(lines).strip() + "\n"
