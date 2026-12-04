"""Research audit.

Three tiers, always reported separately:

* ``deterministic`` — exact checks on structured data (a failing check is a fact about the
  repository, e.g. "the manuscript says 71.2 but the linked run's metric is 0.738")
* ``heuristic``     — rule-of-thumb warnings (e.g. universal wording with little evidence)
* ``ai``            — model-generated observations (opt-in, require review)

Findings are prompts for a researcher to look — never verdicts of misconduct. Each finding
has a stable id (hash of code + subject) so its resolution status persists across runs in
``.rvc/audit_state.json`` (workflow state, not history).
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, field

from rvc_core.datasets import split_overlap
from rvc_core.repo import Repository

from . import prompts
from .claims import _matches
from .providers import ModelGateway
from .state import ResearchState

SEVERITY_ORDER = {"error": 0, "warning": 1, "info": 2}
UNIVERSAL = re.compile(r"\b(all|always|every|consistently|universally|any|never|significantly|"
                       r"state[- ]of[- ]the[- ]art|across (?:all|languages|tasks|domains))\b", re.I)


@dataclass
class Finding:
    code: str
    severity: str
    tier: str
    title: str
    explanation: str
    subject: str
    evidence: list[dict] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    suggestion: str = ""
    model: str | None = None
    status: str = "open"

    @property
    def id(self) -> str:
        return hashlib.sha256(f"{self.code}|{self.subject}".encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        return {"id": self.id, **asdict(self)}


def _fmt(v: float, dec: int) -> str:
    return f"{v:.{dec}f}"


class Auditor:
    def __init__(self, repo: Repository, rev: str | None = None):
        self.repo = repo
        self.st = ResearchState.load(repo, rev)
        self.g = self.st.graph
        self.findings: list[Finding] = []

    def add(self, **kw) -> None:
        self.findings.append(Finding(**kw))

    # ------------------------------------------------------------------ helpers
    def _metric(self, run_id: str, metric: str) -> float | None:
        n = self.g.nodes.get(run_id)
        if not n:
            return None
        if n.type == "run":
            return (n.data.get("metrics") or {}).get(metric, {}).get("last")
        if n.type == "result":
            return (n.data.get("values") or {}).get(metric)
        return None

    def _docs(self):
        out = []
        for m in self.st.manuscripts():
            try:
                out.append((m, self.st.parse_manuscript(m.data["root"], m.data.get("format"))))
            except Exception as e:  # noqa: BLE001 — a broken manuscript must not stop the audit
                self.add(code="manuscript_unparseable", severity="warning", tier="deterministic",
                         title="Manuscript could not be parsed", explanation=str(e), subject=m.id, entities=[m.id])
        return out

    # ------------------------------------------------------------------ deterministic checks
    def check_claim_values(self) -> None:
        docs = {d.root: d for _, d in self._docs()}
        for c in self._claims():
            for v in c.data.get("values", []):
                run, metric = v.get("run"), v.get("metric")
                if not run or not metric or v.get("quoted") is None:
                    continue
                actual = self._metric(run, metric)
                if actual is None:
                    self.add(code="evidence_metric_missing", severity="warning", tier="deterministic",
                             title="Linked evidence no longer provides the metric",
                             explanation=f"Claim cites {metric} from {run}, which is not in the current research state.",
                             subject=f"{c.id}|{run}|{metric}", entities=[c.id, run])
                    continue
                dec = v.get("decimals")
                if dec is None:
                    dec = len(str(v["quoted"]).split(".")[1]) if "." in str(v["quoted"]) else 0
                scale = v.get("scale") or 1
                expected = round(actual * scale, dec)
                if abs(expected - v["quoted"]) > 10 ** (-dec) / 2 + 1e-9:
                    src = c.data.get("source", {})
                    self.add(code="stale_metric", severity="error", tier="deterministic",
                             title="Manuscript number does not match its evidence",
                             explanation=(f"The claim states {v['quoted']} but {run} reports {metric} = {actual}"
                                          f" (→ {_fmt(expected, dec)} at the manuscript's precision)."),
                             subject=f"{c.id}|{run}|{metric}", entities=[c.id, run],
                             evidence=[{"kind": "claim", "ref": c.id, "path": src.get("path"), "line": src.get("line"),
                                        "value": v["quoted"]},
                                       {"kind": "metric", "ref": run, "metric": metric, "value": actual}],
                             suggestion=f"Update the manuscript to {_fmt(expected, dec)} or link the run that produced "
                                        f"{v['quoted']}.")
            # claim text drift: the quoted value no longer appears at its source
            src = c.data.get("source") or {}
            path = src.get("path")
            if path and c.data.get("values"):
                doc = next((d for root, d in docs.items() if path in d.files), None)
                text = self.st.read_text(path)
                if text is None:
                    self.add(code="claim_source_missing", severity="warning", tier="deterministic",
                             title="Claim source file no longer exists", explanation=f"{path} is not in this state.",
                             subject=c.id, entities=[c.id])
                elif doc is not None:
                    raws = [str(v["quoted"]) for v in c.data["values"] if v.get("quoted") is not None]
                    sents = [s for s in doc.sentences if s["file"] == path]
                    if raws and not any(all(r in s["text"] for r in raws) for s in sents):
                        self.add(code="claim_text_changed", severity="warning", tier="deterministic",
                                 title="Registered claim no longer appears in the manuscript",
                                 explanation=f"No sentence in {path} still contains {', '.join(raws)}; the claim "
                                             "registry may be out of date with the text.",
                                 subject=c.id, entities=[c.id],
                                 evidence=[{"kind": "claim", "ref": c.id, "path": path, "line": src.get("line")}])

    def check_inconsistent_numbers(self) -> None:
        seen: dict[tuple[str, str], list[tuple[str, float]]] = {}
        for c in self._claims():
            for v in c.data.get("values", []):
                if v.get("run") and v.get("metric") and v.get("quoted") is not None:
                    seen.setdefault((v["run"], v["metric"]), []).append((c.id, v["quoted"]))
        for (run, metric), items in seen.items():
            vals = {q for _, q in items}
            if len(vals) > 1:
                self.add(code="inconsistent_values", severity="error", tier="deterministic",
                         title="Same result quoted with different values",
                         explanation=f"{metric} of {run} is quoted as {sorted(vals)} in different claims.",
                         subject=f"{run}|{metric}", entities=[run] + [c for c, _ in items],
                         evidence=[{"kind": "claim", "ref": c, "value": q} for c, q in items])

    def check_evidence_presence(self) -> None:
        for c in self._claims():
            ev = self.g.evidence_for(c.id)
            if not ev["supports"] and not ev["contradicts"] and c.data.get("status") != "retracted":
                sev = "warning" if c.data.get("category") in ("quantitative", "comparative", "causal",
                                                               "generalization") else "info"
                src = c.data.get("source") or {}
                self.add(code="claim_without_evidence", severity=sev, tier="deterministic",
                         title="Claim has no linked evidence",
                         explanation=f"\"{c.data.get('text', '')[:140]}\" is not linked to any run, result, figure, "
                                     "table, dataset or reference.",
                         subject=c.id, entities=[c.id],
                         evidence=[{"kind": "claim", "ref": c.id, "path": src.get("path"), "line": src.get("line")}],
                         suggestion=f"rvc claim link {c.id} <run> --metric <name>")
            for e in ev["supports"]:
                src = self.g.nodes.get(e.source)
                if src and src.type == "run" and src.data.get("status") != "succeeded":
                    self.add(code="evidence_from_unsuccessful_run", severity="warning", tier="deterministic",
                             title="Claim supported by a run that did not succeed",
                             explanation=f"{src.id} has status {src.data.get('status')}.",
                             subject=f"{c.id}|{src.id}", entities=[c.id, src.id])
            if ev["contradicts"] and c.data.get("status") in ("asserted", "supported"):
                self.add(code="contradicting_evidence", severity="warning", tier="deterministic",
                         title="Claim has contradicting evidence",
                         explanation=f"{len(ev['contradicts'])} item(s) are linked as contradicting this claim "
                                     f"while its status is '{c.data.get('status')}'.",
                         subject=c.id, entities=[c.id, *[e.source for e in ev["contradicts"]]])

    def check_dataset_currency(self) -> None:
        for e in self.g.stale_edges():
            if e.type != "USES":
                continue
            ds = self.g.nodes.get(e.target)
            run = self.g.nodes.get(e.source)
            if not ds or not run:
                continue
            used = self.repo.get(e.target_version, "entity")["data"] if e.target_version and \
                self.repo.store.has(e.target_version) else {}
            dependents = [n for n, _, _ in self.g.descendants(run.id) if self.g.nodes.get(n) and
                          self.g.nodes[n].type in ("claim", "table", "figure", "result")]
            sev = "warning" if dependents else "info"
            self.add(code="outdated_dataset", severity=sev, tier="deterministic",
                     title="Result derived from an older dataset version",
                     explanation=(f"{run.id} used {ds.data.get('name')} {used.get('version_label', '?')} "
                                  f"({used.get('records')} records); current is {ds.data.get('version_label')} "
                                  f"({ds.data.get('records')} records). This does not invalidate the run — it may "
                                  "no longer reflect current data."),
                     subject=f"{run.id}|{ds.id}|{e.target_version}", entities=[run.id, ds.id, *dependents],
                     evidence=[{"kind": "edge", "ref": e.key, "pinned_version": e.target_version,
                                "current_version": ds.version_id}],
                     suggestion="Re-run on the current dataset version or state the version used.")

    def check_comparability(self) -> None:
        for c in self._claims():
            runs = [e.source for e in self.g.evidence_for(c.id)["supports"]
                    if self.g.nodes.get(e.source) and self.g.nodes[e.source].type == "run"]
            if len(runs) < 2:
                continue
            versions: dict[str, set[str]] = {}
            for r in runs:
                for e in self.g.out_edges(r, {"USES"}):
                    versions.setdefault(e.target, set()).add(e.target_version or "")
            mixed = {d: v for d, v in versions.items() if len(v) > 1}
            if mixed:
                self.add(code="incomparable_baselines", severity="warning", tier="deterministic",
                         title="Compared runs used different dataset versions",
                         explanation=f"Evidence for this claim spans versions of {', '.join(mixed)}; the comparison "
                                     "may not be like-for-like.", subject=c.id, entities=[c.id, *runs])
            evals = {}
            for r in runs:
                cfg = self.g.nodes[r].data.get("config") or {}
                flat = json.dumps({k: v for k, v in _flatten(cfg).items() if re.search(r"eval|metric|split|test", k)},
                                  sort_keys=True)
                evals[r] = flat
            if len(set(evals.values())) > 1:
                self.add(code="evaluation_changed", severity="warning", tier="deterministic",
                         title="Evaluation settings differ between compared runs",
                         explanation="Evaluation-related configuration keys differ across the runs supporting this claim.",
                         subject=f"eval|{c.id}", entities=[c.id, *runs],
                         evidence=[{"kind": "config", "ref": r, "eval_config": json.loads(v)} for r, v in evals.items()])

    def check_runs(self) -> None:
        for n in self.g.nodes.values():
            if n.type != "run":
                continue
            d = n.data
            used_by_claims = any(self.g.nodes.get(e.target) and self.g.nodes[e.target].type == "claim"
                                 for e in self.g.out_edges(n.id, {"SUPPORTS", "CONTRADICTS"}))
            if not d.get("seeds"):
                self.add(code="missing_seed", severity="warning" if used_by_claims else "info", tier="deterministic",
                         title="Run has no recorded random seed", explanation=f"{n.id} ({d.get('name')})",
                         subject=n.id, entities=[n.id])
            if not d.get("config"):
                self.add(code="missing_config", severity="warning" if used_by_claims else "info", tier="deterministic",
                         title="Run has no recorded configuration", explanation=f"{n.id} ({d.get('name')})",
                         subject=n.id, entities=[n.id])
            for o in d.get("outputs", []):
                if o.get("blob") and not self.repo.store.has(o["blob"]):
                    self.add(code="artifact_unavailable", severity="warning", tier="deterministic",
                             title="Run output bytes unavailable locally",
                             explanation=f"{o['path']} ({o['blob'][:12]}) is not in the object store "
                                         "(fetch it from the remote).", subject=f"{n.id}|{o['path']}", entities=[n.id])
        for n in self.g.nodes.values():
            if n.type == "dataset" and n.data.get("kind") == "external" and not n.data.get("immutable"):
                self.add(code="mutable_dataset_reference", severity="warning", tier="deterministic",
                         title="Dataset referenced by a mutable location",
                         explanation=f"{n.data.get('name')} points to {n.data.get('uri')} without a commit revision "
                                     "or digest; its contents can change silently.", subject=n.id, entities=[n.id])
            if n.type == "dataset" and len(n.data.get("splits") or {}) > 1 and n.data.get("record_index_blob"):
                ov = split_overlap(self.repo, n.version_id)
                if ov["total_overlapping_contents"]:
                    self.add(code="split_overlap", severity="error", tier="deterministic",
                             title="Identical examples appear in multiple splits",
                             explanation=f"{ov['total_overlapping_contents']} record contents occur in more than one "
                                         f"split of {n.data.get('name')} {n.data.get('version_label')}: {ov['overlaps']}.",
                             subject=f"{n.id}|{n.version_id}", entities=[n.id], evidence=[{"kind": "overlap", **ov}])

    def check_manuscripts(self) -> None:
        for m, doc in self._docs():
            for r in doc.refs:
                if r["label"] not in doc.labels:
                    self.add(code="dangling_reference", severity="error", tier="deterministic",
                             title="Reference to a label that does not exist",
                             explanation=f"\\{r['cmd']}{{{r['label']}}} has no matching \\label (deleted figure/table/section?).",
                             subject=f"{m.id}|{r['label']}|{r['file']}:{r['line']}", entities=[m.id],
                             evidence=[{"kind": "source", "path": r["file"], "line": r["line"]}])
            for f in doc.floats:
                for gpath in f.graphics:
                    base = gpath if "/" in gpath else gpath
                    root_dir = doc.root.rsplit("/", 1)[0] if "/" in doc.root else ""
                    cands = [p for p in (f"{root_dir}/{base}" if root_dir else base,)]
                    exts = ["", ".pdf", ".png", ".jpg", ".eps", ".svg"]
                    if not any(c + e in self.st.manifest for c in cands for e in exts):
                        self.add(code="missing_figure_file", severity="error", tier="deterministic",
                                 title="Figure file referenced by the manuscript is not tracked",
                                 explanation=f"\\includegraphics{{{gpath}}} at {f.file}:{f.line} does not resolve "
                                             "to a tracked file.", subject=f"{m.id}|{gpath}", entities=[m.id],
                                 evidence=[{"kind": "source", "path": f.file, "line": f.line}])
            for w in doc.warnings:
                if w.startswith("missing included file"):
                    self.add(code="missing_include", severity="error", tier="deterministic", title="Missing \\input file",
                             explanation=w, subject=f"{m.id}|{w}", entities=[m.id])
            # numbers in prose that disagree with the same row/column of a table in the same doc
            for f in doc.floats:
                if f.kind != "table" or not f.label:
                    continue
                cells = {(n["row_label"].lower(), n["col_label"].lower()): n for n in f.numbers}
                for s in doc.sentences:
                    if f"[{f.label}]" not in s["text"]:
                        continue
                    low = s["text"].lower()
                    for (row, col), cell in cells.items():
                        if row and col and row in low and col in low:
                            nums = re.findall(r"(?<![\w.])\d+\.\d+", s["text"])
                            same_prec = [x for x in nums if len(x.split(".")[1]) == cell["decimals"]]
                            if same_prec and cell["raw"] not in same_prec and len(same_prec) == 1:
                                self.add(code="text_table_mismatch", severity="warning", tier="deterministic",
                                         title="Prose number differs from the referenced table",
                                         explanation=f"Text says {same_prec[0]} for {row}/{col}; table {f.label} "
                                                     f"says {cell['raw']}.",
                                         subject=f"{m.id}|{f.label}|{row}|{col}|{s['line']}", entities=[m.id],
                                         evidence=[{"kind": "source", "path": s["file"], "line": s["line"]},
                                                   {"kind": "table", "label": f.label, "line": cell["line"]}])

    def check_reviews(self) -> None:
        for n in self.g.nodes.values():
            if n.type == "review_comment" and n.data.get("status", "open") == "open":
                self.add(code="unresolved_review", severity="warning", tier="deterministic",
                         title="Reviewer comment not yet addressed",
                         explanation=f"{n.data.get('reviewer')}: \"{n.data.get('text', '')[:140]}\"",
                         subject=n.id, entities=[n.id])
            if n.type == "hypothesis" and n.data.get("status") == "supported":
                con = [e for e in self.g.in_edges(n.id, {"CONTRADICTS"})]
                if con:
                    self.add(code="hypothesis_status_conflict", severity="warning", tier="deterministic",
                             title="Hypothesis marked supported despite contradicting evidence",
                             explanation=f"{len(con)} contradicting link(s).", subject=n.id,
                             entities=[n.id, *[e.source for e in con]])

    # ------------------------------------------------------------------ heuristic
    def check_overgeneralization(self) -> None:
        for c in self._claims():
            text = c.data.get("text", "")
            if not UNIVERSAL.search(text):
                continue
            runs = [e.source for e in self.g.evidence_for(c.id)["supports"]]
            seeds = set()
            for r in runs:
                n = self.g.nodes.get(r)
                if n and n.type == "run":
                    seeds.add(json.dumps(n.data.get("seeds"), sort_keys=True))
            if len(runs) < 3:
                self.add(code="possible_overgeneralization", severity="info", tier="heuristic",
                         title="Broad wording with limited linked evidence",
                         explanation=f"The claim uses universal or significance language but has {len(runs)} linked "
                                     f"evidence item(s){' from a single seed' if len(seeds) == 1 else ''}. "
                                     "Consider qualifying the statement or adding evidence.",
                         subject=c.id, entities=[c.id, *runs])
            if re.search(r"\bsignificant(ly)?\b", text, re.I) and not re.search(r"\bp\s*[<=]|\bt-test|\bbootstrap|"
                                                                                 r"\bconfidence interval", text, re.I):
                self.add(code="significance_without_test", severity="info", tier="heuristic",
                         title="'Significant' without a stated statistical test",
                         explanation="No statistical procedure is mentioned in the claim.", subject=f"sig|{c.id}",
                         entities=[c.id])

    # ------------------------------------------------------------------ ai tier
    def check_ai(self, gw: ModelGateway) -> None:
        claims = self._claims()[:80]
        if len(claims) < 2:
            return
        listing = "\n".join(f"{c.id}: {c.data.get('text', '')} (evidence: "
                            f"{len(self.g.evidence_for(c.id)['supports'])} supporting)" for c in claims)
        res = gw.complete("synthesis", prompts.AUDIT_SYSTEM, prompts.wrap("claims", listing),
                          schema=prompts.AUDIT_SCHEMA, prompt_version=prompts.AUDIT_V)
        valid = {c.id for c in claims}
        for it in res.data.get("issues", []):
            ids = [x for x in it.get("claims", []) if x in valid]
            if not ids:
                continue  # model referenced nothing real → dropped
            self.add(code=f"ai_{it['kind']}", severity="info", tier="ai",
                     title=f"Possible {it['kind']} (AI-generated, needs review)", explanation=it["explanation"],
                     subject="|".join(sorted(ids)), entities=ids, model=res.model,
                     evidence=[{"kind": "claim", "ref": i} for i in ids])

    # ------------------------------------------------------------------ run
    def _claims(self):
        return sorted((n for n in self.g.nodes.values() if n.type == "claim"), key=lambda n: n.id)

    def run(self, gw: ModelGateway | None = None, use_ai: bool = False) -> list[Finding]:
        for chk in (self.check_claim_values, self.check_inconsistent_numbers, self.check_evidence_presence,
                    self.check_dataset_currency, self.check_comparability, self.check_runs, self.check_manuscripts,
                    self.check_reviews, self.check_overgeneralization):
            chk()
        if use_ai and gw is not None:
            self.check_ai(gw)
        uniq: dict[str, Finding] = {}
        for f in self.findings:
            uniq.setdefault(f.id, f)
        state = load_state(self.repo)
        for f in uniq.values():
            f.status = state.get(f.id, {}).get("status", "open")
        return sorted(uniq.values(), key=lambda f: (SEVERITY_ORDER[f.severity], f.tier, f.code, f.subject))


def _flatten(d: dict, pre: str = "") -> dict:
    out = {}
    for k, v in d.items():
        key = f"{pre}.{k}" if pre else str(k)
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        else:
            out[key] = v
    return out


def load_state(repo: Repository) -> dict:
    p = repo.dir / "audit_state.json"
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def set_status(repo: Repository, finding_id: str, status: str, note: str = "") -> None:
    if status not in ("open", "resolved", "dismissed", "acknowledged"):
        raise ValueError("status must be open, resolved, dismissed or acknowledged")
    st = load_state(repo)
    st[finding_id] = {"status": status, "note": note, "by": repo.author()["name"], "at": repo.now()}
    p = repo.dir / "audit_state.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1, sort_keys=True))
    tmp.replace(p)


def run_audit(repo: Repository, rev: str | None = None, gw: ModelGateway | None = None,
              use_ai: bool = False) -> list[Finding]:
    return Auditor(repo, rev).run(gw, use_ai)


__all__ = ["Finding", "Auditor", "run_audit", "set_status", "load_state", "_matches"]
