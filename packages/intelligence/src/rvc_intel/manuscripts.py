"""Manuscripts as first-class versioned objects: registration, history and comparison."""

from __future__ import annotations

import difflib
import re

from rvc_core.errors import ValidationError
from rvc_core.repo import Repository
from rvc_parsers import LatexDocument
from rvc_parsers.documents import detect_manuscript_format

from .state import ResearchState


def register_manuscript(repo: Repository, root: str, *, title: str | None = None, venue: str | None = None) -> str:
    rel = repo.rel(root)
    if not (repo.worktree / rel).is_file():
        raise ValidationError(f"manuscript root {root} not found")
    fmt = detect_manuscript_format(rel)
    base = rel.rsplit("/", 1)[0] if "/" in rel else ""
    repo.add([base or rel])
    st = ResearchState.load(repo, None)
    doc = st.parse_manuscript(rel, fmt)
    for eid, (t, vid) in repo.index.entities().items():
        if t == "manuscript" and repo.get(vid, "entity")["data"].get("root") == rel:
            repo.update_entity(eid, title=title or doc.title or rel, venue=venue, format=fmt)
            return eid
    eid, _ = repo.stage_entity("manuscript", {"title": title or doc.title or rel, "root": rel, "format": fmt,
                                              "venue": venue}, slug=(title or rel.rsplit("/", 1)[-1].rsplit(".", 1)[0]))
    return eid


def find_manuscript(st: ResearchState, ref: str | None):
    ms = st.manuscripts()
    if not ms:
        raise ValidationError("no manuscript registered", hint="rvc manuscript add paper/main.tex")
    if ref is None:
        return ms[0]
    for n in ms:
        if n.id == ref or n.data.get("root") == ref or n.id.split(":", 1)[1] == ref:
            return n
    raise ValidationError(f"manuscript {ref!r} not found")


def manuscript_files(doc: LatexDocument) -> list[str]:
    return list(doc.files) + list(doc.bibliography)


def manuscript_history(repo: Repository, ref: str | None = None, start: str = "HEAD", limit: int = 200) -> list[dict]:
    """Commits in which any file of the manuscript changed (newest first)."""
    out = []
    prev_sig = None
    prev_c = None
    commits = list(repo.iter_ancestry(repo.resolve(start), first_parent=True, limit=limit))
    for c in reversed(commits):
        st = ResearchState.load(repo, c)
        try:
            node = find_manuscript(st, ref)
        except ValidationError:
            continue
        doc = st.parse_manuscript(node.data["root"], node.data.get("format"))
        sig = tuple((p, st.manifest[p].blob if p in st.manifest else None) for p in manuscript_files(doc))
        if sig != prev_sig:
            cm = repo.read_commit(c)
            out.append({"commit": c, "parent_with_change": prev_c, "message": cm.message.strip().splitlines()[0],
                        "created_at": cm.created_at, "author": cm.author.get("name"), "sections": len(doc.sections),
                        "files": len(doc.files)})
            prev_sig = sig
            prev_c = c
    return list(reversed(out))


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _numbers(s: str) -> list[str]:
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?", s)


def diff_documents(a: LatexDocument, b: LatexDocument) -> dict:
    """Section, sentence, citation, float and numeric differences between two manuscript versions."""
    def key(s):
        return s.label or s.title.lower()

    sa = {key(s): s for s in a.sections}
    sb = {key(s): s for s in b.sections}
    sections: dict[str, list[dict]] = {"added": [], "removed": [], "modified": [], "renamed": []}
    for k in sb:
        if k not in sa:
            sections["added"].append({"title": sb[k].title, "number": sb[k].number, "file": sb[k].file,
                                      "line": sb[k].line})
    for k in sa:
        if k not in sb:
            sections["removed"].append({"title": sa[k].title, "number": sa[k].number})
    sentence_changes: list[dict] = []
    numeric_changes = []
    for k in sa:
        if k not in sb:
            continue
        x, y = sa[k], sb[k]
        if x.title != y.title:
            sections["renamed"].append({"old": x.title, "new": y.title})
        old = [_norm(s["text"]) for s in x.sentences]
        new = [_norm(s["text"]) for s in y.sentences]
        if old == new:
            continue
        sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
        changes = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                continue
            o, n = old[i1:i2], new[j1:j2]
            for idx in range(max(len(o), len(n))):
                os_ = o[idx] if idx < len(o) else None
                ns_ = n[idx] if idx < len(n) else None
                line = y.sentences[j1 + idx]["line"] if ns_ is not None else None
                ch = {"op": "modified" if os_ and ns_ else ("added" if ns_ else "removed"), "old": os_, "new": ns_,
                      "file": y.file, "line": line}
                if os_ and ns_:
                    ch["similarity"] = round(difflib.SequenceMatcher(None, os_, ns_).ratio(), 3)
                    on, nn = _numbers(os_), _numbers(ns_)
                    if on != nn:
                        numeric_changes.append({"section": y.title, "old_numbers": on, "new_numbers": nn,
                                                "old": os_, "new": ns_, "file": y.file, "line": line})
                changes.append(ch)
        sections["modified"].append({"title": y.title, "number": y.number, "changes": len(changes)})
        sentence_changes.extend({"section": y.title, **c} for c in changes)
    ca = {k for c in a.citations for k in c["keys"]}
    cb = {k for c in b.citations for k in c["keys"]}
    fa = {(f.kind, f.label or f.caption): f for f in a.floats}
    fb = {(f.kind, f.label or f.caption): f for f in b.floats}
    floats: dict[str, list[dict]] = {"added": [{"kind": k[0], "label": k[1]} for k in fb if k not in fa],
              "removed": [{"kind": k[0], "label": k[1]} for k in fa if k not in fb], "modified": []}
    for k in fa:
        if k in fb:
            fx, fy = fa[k], fb[k]
            if fx.caption != fy.caption or fx.rows != fy.rows or fx.graphics != fy.graphics:
                cells: list[dict] = []
                cell_map = {(c["row_label"], c["col_label"]): c["value"] for c in fx.numbers}
                for num in fy.numbers:
                    ov = cell_map.get((num["row_label"], num["col_label"]))
                    if ov is not None and ov != num["value"]:
                        cells.append({"row": num["row_label"], "col": num["col_label"], "old": ov,
                                      "new": num["value"], "delta": round(num["value"] - ov, 6)})
                floats["modified"].append({"kind": k[0], "label": k[1], "caption_changed": fx.caption != fy.caption,
                                           "cell_changes": cells, "graphics_changed": fx.graphics != fy.graphics})
                numeric_changes.extend({"table": k[1], **c} for c in cells)
    return {
        "title": {"old": a.title, "new": b.title} if a.title != b.title else None,
        "abstract_changed": _norm(a.abstract) != _norm(b.abstract),
        "sections": sections, "sentences": sentence_changes,
        "citations": {"added": sorted(cb - ca), "removed": sorted(ca - cb)},
        "floats": floats, "numeric_changes": numeric_changes,
        "labels": {"added": sorted(set(b.labels) - set(a.labels)), "removed": sorted(set(a.labels) - set(b.labels))},
    }


def source_diff(st_a: ResearchState, st_b: ResearchState, files: list[str]) -> str:
    from rvc_core.diff import unified_text_diff

    out = []
    for p in files:
        x, y = st_a.read_text(p) or "", st_b.read_text(p) or ""
        if x != y:
            out.append(unified_text_diff(x, y, p, p))
    return "".join(out)
