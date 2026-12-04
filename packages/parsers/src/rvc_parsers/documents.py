"""Markdown, plain-text, notebook and PDF parsers producing the same document shape as LaTeX."""

from __future__ import annotations

import io
import json
import re
from collections.abc import Callable

from .latex import Float, LatexDocument, Section, parse_bibtex, parse_latex_project

_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[(])")
_NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")


def _sentences(text: str, file: str, first_line: int) -> list[dict]:
    out = []
    lines = text.split("\n")
    buf: list[tuple[str, int]] = []

    def flush():
        if not buf:
            return
        para = " ".join(t for t, _ in buf)
        start_line = buf[0][1]
        for s in _SENT_SPLIT.split(para):
            s = s.strip()
            if len(s) >= 3:
                # best-effort line: find first line containing the sentence's first words
                probe = s[:30]
                ln = next((ln for t, ln in buf if probe[:15] and probe[:15] in t), start_line)
                out.append({"text": s, "file": file, "line": ln})
        buf.clear()

    for i, line in enumerate(lines):
        if not line.strip():
            flush()
        else:
            buf.append((line.strip(), first_line + i))
    flush()
    return out


def parse_markdown(text: str, path: str) -> LatexDocument:
    doc = LatexDocument(root=path, files=[path])
    lines = text.split("\n")
    cur: Section | None = None
    body: list[str] = []
    body_start = 1
    counters = [0] * 6
    in_code = False
    tables: list[tuple[int, list[str]]] = []

    def close(end_line: int):
        nonlocal body
        if cur is not None:
            txt = "\n".join(body)
            cur.text = txt
            cur.sentences = _sentences(_strip_md(txt), path, body_start)
            cur.end_line = end_line
        body = []

    for i, line in enumerate(lines, start=1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if m:
            close(i - 1)
            level = len(m.group(1)) + 1
            lv = max(level - 2, 0)
            counters[lv] += 1
            for k in range(lv + 1, 6):
                counters[k] = 0
            num = ".".join(str(c) for c in counters[: lv + 1])
            title = m.group(2)
            if level == 2 and doc.title is None and not doc.sections:
                doc.title = title
            lab = re.search(r"\{#([\w:-]+)\}", title)
            cur = Section(level, re.sub(r"\s*\{#[\w:-]+\}", "", title), num, path, i,
                          label=lab.group(1) if lab else None)
            doc.sections.append(cur)
            body_start = i + 1
            continue
        if line.strip().startswith("|") and line.count("|") >= 2:
            if tables and tables[-1][0] + len(tables[-1][1]) == i:
                tables[-1][1].append(line)
            else:
                tables.append((i, [line]))
        for im in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)", line):
            doc.floats.append(Float("figure", path, i, i, caption=im.group(1), graphics=[im.group(2)],
                                    section=cur.number if cur else None))
        for cm in re.finditer(r"\[@([\w:-]+)(?:;\s*@([\w:-]+))*\]", line):
            doc.citations.append({"keys": [k for k in cm.groups() if k], "cmd": "pandoc", "file": path, "line": i,
                                  "section": cur.number if cur else None})
        body.append(line)
    close(len(lines))
    for start, rows in tables:
        cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows
                 if not re.match(r"^\s*\|?\s*:?-{2,}", r)]
        nums = []
        for ri, row in enumerate(cells):
            for ci, c in enumerate(row):
                for m in _NUM.finditer(c):
                    raw = m.group(0)
                    nums.append({"value": float(raw), "raw": raw, "decimals": len(raw.split(".")[1]) if "." in raw else 0,
                                 "row": ri, "col": ci, "row_label": row[0], "col_label": cells[0][ci] if ci < len(cells[0]) else "",
                                 "line": start + ri})
        doc.floats.append(Float("table", path, start, start + len(rows) - 1, rows=cells, numbers=nums))
    for s in doc.sections:
        doc.sentences.extend({**x, "section": s.number, "section_title": s.title} for x in s.sentences)
    if not doc.sections:
        doc.sentences = [{**x, "section": "", "section_title": ""} for x in _sentences(_strip_md(text), path, 1)]
    return doc


def _strip_md(t: str) -> str:
    t = re.sub(r"`([^`]*)`", r"\1", t)
    t = re.sub(r"\*\*([^*]+)\*\*|__([^_]+)__", lambda m: m.group(1) or m.group(2), t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)
    return t


def parse_text(text: str, path: str) -> LatexDocument:
    doc = LatexDocument(root=path, files=[path])
    doc.sentences = [{**x, "section": "", "section_title": ""} for x in _sentences(text, path, 1)]
    return doc


def parse_notebook(raw: str, path: str) -> dict:
    """Return cells (source, outputs as text) and any numeric values printed in outputs."""
    try:
        nb = json.loads(raw)
    except json.JSONDecodeError as e:
        return {"error": f"invalid notebook JSON: {e}", "cells": []}
    cells = []
    for i, c in enumerate(nb.get("cells", [])):
        src = "".join(c.get("source", [])) if isinstance(c.get("source"), list) else c.get("source", "")
        outs = []
        for o in c.get("outputs", []) or []:
            if "text" in o:
                outs.append("".join(o["text"]) if isinstance(o["text"], list) else o["text"])
            elif "data" in o and "text/plain" in o["data"]:
                tp = o["data"]["text/plain"]
                outs.append("".join(tp) if isinstance(tp, list) else tp)
            elif o.get("output_type") == "error":
                outs.append(f"{o.get('ename')}: {o.get('evalue')}")
        has_image = any("image/png" in (o.get("data") or {}) for o in c.get("outputs", []) or [])
        cells.append({"index": i, "type": c.get("cell_type"), "source": src, "outputs": outs,
                      "execution_count": c.get("execution_count"), "has_image": has_image})
    metrics = {}
    for c in cells:
        for o in c["outputs"]:
            for m in re.finditer(r"\b([A-Za-z_][\w./-]{1,40})\s*[:=]\s*([-+]?\d+(?:\.\d+)?)", o):
                metrics[m.group(1)] = float(m.group(2))
    kernel = (nb.get("metadata", {}).get("kernelspec") or {}).get("name")
    lang = (nb.get("metadata", {}).get("language_info") or {}).get("version")
    return {"cells": cells, "metrics": metrics, "kernel": kernel, "language_version": lang}


def diff_notebooks(a: dict, b: dict) -> dict:
    """Cell-level notebook comparison ignoring execution counts."""
    import difflib

    sa = [c["source"] for c in a.get("cells", [])]
    sb = [c["source"] for c in b.get("cells", [])]
    sm = difflib.SequenceMatcher(None, sa, sb, autojunk=False)
    ops = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            ops.append({"op": tag, "old_cells": list(range(i1, i2)), "new_cells": list(range(j1, j2))})
    changed_outputs = []
    for tag, i1, i2, j1, _j2 in sm.get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1):
                if a["cells"][i1 + k]["outputs"] != b["cells"][j1 + k]["outputs"]:
                    changed_outputs.append(j1 + k)
    md = {}
    for k in sorted(set(a.get("metrics", {})) | set(b.get("metrics", {}))):
        x, y = a.get("metrics", {}).get(k), b.get("metrics", {}).get(k)
        if x != y:
            md[k] = {"old": x, "new": y, "delta": (y - x) if x is not None and y is not None else None}
    return {"source_changes": ops, "output_changes": changed_outputs, "metric_changes": md}


def parse_pdf_bytes(data: bytes, path: str) -> LatexDocument:
    try:
        from pypdf import PdfReader  # type: ignore[import-not-found]
    except ImportError:
        doc = LatexDocument(root=path, files=[path])
        doc.warnings.append("PDF text extraction requires `pip install pypdf`")
        return doc
    reader = PdfReader(io.BytesIO(data))
    doc = LatexDocument(root=path, files=[path])
    for pi, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        for s in _sentences(text, path, 1):
            doc.sentences.append({**s, "line": pi, "page": pi, "section": "", "section_title": ""})
    return doc


def parse_manuscript(root: str, read: Callable[[str], str | None], fmt: str | None = None,
                     read_bytes: Callable[[str], bytes | None] | None = None) -> LatexDocument:
    fmt = fmt or detect_manuscript_format(root)
    if fmt == "latex":
        doc = parse_latex_project(root, read)
        return doc
    if fmt == "pdf" and read_bytes:
        data = read_bytes(root)
        return parse_pdf_bytes(data or b"", root)
    src = read(root)
    if src is None:
        d = LatexDocument(root=root)
        d.warnings.append(f"missing manuscript file {root}")
        return d
    if fmt == "markdown":
        return parse_markdown(src, root)
    if fmt == "notebook":
        nb = parse_notebook(src, root)
        md = "\n\n".join(c["source"] for c in nb["cells"] if c["type"] == "markdown")
        return parse_markdown(md, root)
    return parse_text(src, root)


def detect_manuscript_format(path: str) -> str:
    low = path.lower()
    if low.endswith(".tex"):
        return "latex"
    if low.endswith((".md", ".markdown")):
        return "markdown"
    if low.endswith(".ipynb"):
        return "notebook"
    if low.endswith(".pdf"):
        return "pdf"
    return "text"


__all__ = ["parse_markdown", "parse_text", "parse_notebook", "diff_notebooks", "parse_manuscript",
           "parse_bibtex", "detect_manuscript_format", "parse_pdf_bytes"]
