"""LaTeX manuscript parser with source mapping.

A tokenizer + recursive walker (not regex scraping) that understands:

* comments (``%``, but not ``\\%``), control sequences, brace groups, optional arguments
* ``\\input`` / ``\\include`` (resolved relative to the project root, cycle-safe, and never
  allowed to escape the project directory)
* sectioning commands, labels, references, citations, bibliographies
* ``figure`` / ``table`` floats with captions, ``\\includegraphics`` and ``tabular`` cells
* math environments, inline math
* simple user macros (``\\newcommand``, ``\\renewcommand``, ``\\providecommand``, ``\\def``)
  with positional arguments; unsupported macros are reported and their arguments kept as text

Every extracted item carries ``file`` and ``line`` (1-based) for evidence linking.
"""

from __future__ import annotations

import bisect
import posixpath
import re
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from typing import Any

SECTION_LEVELS = {"part": 0, "chapter": 1, "section": 2, "subsection": 3, "subsubsection": 4, "paragraph": 5}
REF_CMDS = {"ref", "eqref", "autoref", "cref", "Cref", "pageref", "nameref", "vref", "Autoref"}
CITE_CMDS = {"cite", "citep", "citet", "parencite", "textcite", "citealp", "citealt", "citeauthor", "citeyear",
             "autocite", "footcite", "nocite"}
FORMAT_CMDS = {"textbf", "textit", "emph", "texttt", "underline", "textsc", "textrm", "textsf", "mbox", "text",
               "textnormal", "mathrm", "mathbf", "mathit", "hbox", "small", "footnotesize", "large", "Large",
               "bfseries", "itshape", "centering", "raggedright", "noindent", "textup", "uline"}
DROP_WITH_ARG = {"vspace", "hspace", "setlength", "usepackage", "documentclass", "bibliographystyle", "pagestyle",
                 "thispagestyle", "addtolength", "setcounter", "newtheorem", "graphicspath", "hypersetup",
                 "definecolor", "color", "fontsize", "renewenvironment", "newenvironment", "multirow"}
FLOAT_ENVS = {"figure", "figure*", "table", "table*", "wrapfigure", "wraptable", "subfigure", "subtable"}
MATH_ENVS = {"equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*",
             "eqnarray", "eqnarray*", "math", "displaymath"}
TABULAR_ENVS = {"tabular", "tabular*", "tabularx", "longtable", "tabulary"}
SKIP_TEXT_ENVS = MATH_ENVS | {"verbatim", "lstlisting", "minted", "comment", "tikzpicture", "algorithmic",
                              "algorithm", "thebibliography"}
ESCAPES = {"%": "%", "&": "&", "_": "_", "#": "#", "$": "$", "{": "{", "}": "}", " ": " ", ",": " ", ";": " ",
           "!": "", "/": "", "\\": "\n", "-": ""}


@dataclass
class Tok:
    kind: str  # cs | text | lbrace | rbrace | math | ws
    value: str
    pos: int
    end: int


def strip_comments(src: str) -> str:
    """Replace comments with spaces (same length) so offsets stay valid."""
    out = []
    for line in src.split("\n"):
        i = 0
        cut = None
        while i < len(line):
            c = line[i]
            if c == "\\":
                i += 2
                continue
            if c == "%":
                cut = i
                break
            i += 1
        out.append(line if cut is None else line[:cut] + " " * (len(line) - cut))
    return "\n".join(out)


def tokenize(src: str) -> list[Tok]:
    toks: list[Tok] = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        if c == "\\":
            if i + 1 < n and src[i + 1].isalpha() or (i + 1 < n and src[i + 1] == "@"):
                j = i + 1
                while j < n and (src[j].isalpha() or src[j] == "@"):
                    j += 1
                if j < n and src[j] == "*":
                    j += 1
                toks.append(Tok("cs", src[i + 1 : j], i, j))
                i = j
            elif i + 1 < n and src[i + 1] in "[]()":
                # display / inline math delimiters
                close = {"[": "\\]", "(": "\\)"}.get(src[i + 1])
                if close:
                    k = src.find(close, i + 2)
                    k = n if k == -1 else k
                    toks.append(Tok("math", src[i + 2 : k], i, min(n, k + 2)))
                    i = min(n, k + 2)
                else:
                    toks.append(Tok("text", "", i, i + 2))
                    i += 2
            else:
                ch = src[i + 1] if i + 1 < n else ""
                toks.append(Tok("cs", ch, i, i + 2))
                i += 2
        elif c == "{":
            toks.append(Tok("lbrace", c, i, i + 1))
            i += 1
        elif c == "}":
            toks.append(Tok("rbrace", c, i, i + 1))
            i += 1
        elif c == "$":
            dbl = src.startswith("$$", i)
            d = "$$" if dbl else "$"
            j = i + len(d)
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src.startswith(d, j):
                    break
                j += 1
            toks.append(Tok("math", src[i + len(d) : j], i, min(n, j + len(d))))
            i = min(n, j + len(d))
        else:
            j = i
            while j < n and src[j] not in "\\{}$":
                j += 1
            toks.append(Tok("text", src[i:j], i, j))
            i = j
    return toks


@dataclass
class Section:
    level: int
    title: str
    number: str
    file: str
    line: int
    label: str | None = None
    end_line: int | None = None
    text: str = ""
    sentences: list[dict] = field(default_factory=list)


@dataclass
class Float:
    kind: str  # figure | table
    file: str
    line: int
    end_line: int
    label: str | None = None
    caption: str = ""
    graphics: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    numbers: list[dict] = field(default_factory=list)
    section: str | None = None


@dataclass
class LatexDocument:
    root: str
    files: list[str] = field(default_factory=list)
    title: str | None = None
    abstract: str = ""
    sections: list[Section] = field(default_factory=list)
    labels: dict[str, dict] = field(default_factory=dict)
    refs: list[dict] = field(default_factory=list)
    citations: list[dict] = field(default_factory=list)
    floats: list[Float] = field(default_factory=list)
    equations: list[dict] = field(default_factory=list)
    bibliography: list[str] = field(default_factory=list)
    macros: dict[str, dict] = field(default_factory=dict)
    unknown_macros: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    sentences: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    def section_by_label(self, label: str) -> Section | None:
        return next((s for s in self.sections if s.label == label), None)


class _File:
    def __init__(self, path: str, src: str):
        self.path = path
        self.src = strip_comments(src)
        self.toks = tokenize(self.src)
        self.nl = [i for i, c in enumerate(self.src) if c == "\n"]

    def line(self, pos: int) -> int:
        return bisect.bisect_right(self.nl, pos - 1) + 1


_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\[(\\$])")


class LatexParser:
    def __init__(self, read: Callable[[str], str | None], max_depth: int = 32):
        self.read = read
        self.max_depth = max_depth
        self.doc: LatexDocument | None = None
        self._stack: list[str] = []
        self._counters = [0] * 6
        self._env: list[dict] = []
        self._cur: Section | None = None
        self._buf: list[tuple[str, str, int]] = []  # (text, file, line)
        self._known_cs = (set(SECTION_LEVELS) | REF_CMDS | CITE_CMDS | FORMAT_CMDS | DROP_WITH_ARG |
                          {"label", "caption", "includegraphics", "input", "include", "begin", "end", "bibliography",
                           "addbibresource", "newcommand", "renewcommand", "providecommand", "def", "title", "author",
                           "maketitle", "item", "footnote", "url", "href", "hline", "toprule", "midrule", "bottomrule",
                           "cline", "cmidrule", "multicolumn", "appendix", "tableofcontents", "date", "and",
                           "today", "LaTeX", "TeX", "ldots", "dots", "cdot", "times", "pm", "textasciitilde",
                           "newpage", "clearpage", "linewidth", "textwidth", "columnwidth", "DeclareMathOperator",
                           "IfFileExists", "makeatletter", "makeatother", "frac", "left", "right", "quad", "qquad",
                           "bibitem", "small", "normalsize", "resizebox", "scalebox", "subcaption", "phantom"})

    # ------------------------------------------------------------------ public
    def parse(self, root: str) -> LatexDocument:
        root = posixpath.normpath(root)
        self.doc = LatexDocument(root=root)
        self._base = posixpath.dirname(root)
        self._walk_file(root, 0)
        self._close_section(None)
        d = self.doc
        d.sentences.extend(getattr(self, "_abstract_sents", []))
        for s in d.sections:
            d.sentences.extend({**x, "section": s.number, "section_title": s.title} for x in s.sentences)
        return d

    # ------------------------------------------------------------------ files
    def _resolve(self, name: str) -> str | None:
        name = name.strip()
        if not name:
            return None
        cand = posixpath.normpath(posixpath.join(self._base, name))
        if cand.startswith("../") or cand == ".." or posixpath.isabs(cand):
            self.doc.warnings.append(f"refusing to include file outside project: {name}")  # type: ignore[union-attr]
            return None
        return cand if cand.endswith(".tex") else cand + ".tex"

    def _walk_file(self, path: str, depth: int) -> None:
        assert self.doc is not None
        if depth > self.max_depth:
            self.doc.warnings.append(f"include depth exceeded at {path}")
            return
        if path in self._stack:
            self.doc.warnings.append(f"include cycle: {' -> '.join([*self._stack, path])}")
            return
        src = self.read(path)
        if src is None and not path.endswith(".tex"):
            src = self.read(path + ".tex")
        if src is None:
            self.doc.warnings.append(f"missing included file: {path}")
            return
        if path not in self.doc.files:
            self.doc.files.append(path)
        self._stack.append(path)
        f = _File(path, src)
        self._walk(f, f.toks, 0, len(f.toks), depth)
        self._stack.pop()

    # ------------------------------------------------------------------ token helpers
    def _skip_ws(self, toks: list[Tok], i: int, end: int) -> int:
        while i < end and toks[i].kind == "text" and not toks[i].value.strip():
            i += 1
        return i

    def _group(self, toks: list[Tok], i: int, end: int) -> tuple[list[Tok], int]:
        """Read a brace group starting at toks[i] (an lbrace). Returns (inner tokens, next index)."""
        depth = 0
        j = i
        while j < end:
            k = toks[j].kind
            if k == "lbrace":
                depth += 1
            elif k == "rbrace":
                depth -= 1
                if depth == 0:
                    return toks[i + 1 : j], j + 1
            j += 1
        return toks[i + 1 : end], end

    def _arg(self, toks: list[Tok], i: int, end: int) -> tuple[list[Tok] | None, int]:
        j = self._skip_ws(toks, i, end)
        if j < end and toks[j].kind == "lbrace":
            return self._group(toks, j, end)
        if j < end and toks[j].kind == "cs":
            return [toks[j]], j + 1
        if j < end and toks[j].kind == "text" and toks[j].value.strip():
            # single-character argument (e.g. \frac12); split the text token
            t = toks[j]
            s = t.value.lstrip()
            off = len(t.value) - len(s)
            return [Tok("text", s[0], t.pos + off, t.pos + off + 1)], j + 1  # note: rest of token is lost
        return None, i

    def _opt(self, toks: list[Tok], i: int, end: int) -> tuple[str | None, int]:
        j = self._skip_ws(toks, i, end)
        if j < end and toks[j].kind == "text" and toks[j].value.lstrip().startswith("["):
            buf: list[str] = []
            depth, k = 0, j
            while k < end:
                t = toks[k]
                if t.kind == "text":
                    s = t.value if k != j else t.value.lstrip()
                    for ci, ch in enumerate(s):
                        if ch == "[":
                            depth += 1
                            if depth == 1:
                                continue
                        elif ch == "]":
                            depth -= 1
                            if depth == 0:
                                rest = s[ci + 1 :]
                                if rest:
                                    toks[k] = Tok("text", rest, t.end - len(rest), t.end)
                                    return "".join(buf), k
                                return "".join(buf), k + 1
                        buf.append(ch)
                else:
                    buf.append(t.value if t.kind != "cs" else "\\" + t.value)
                k += 1
        return None, i

    def plain(self, toks: list[Tok] | None) -> str:
        if not toks:
            return ""
        out = []
        i = 0
        while i < len(toks):
            t = toks[i]
            if t.kind == "text":
                out.append(t.value.replace("~", " "))
            elif t.kind == "math":
                out.append(f"${t.value}$")
            elif t.kind == "cs":
                name = t.value
                if name in ESCAPES:
                    out.append(ESCAPES[name])
                elif name in REF_CMDS:
                    a, i2 = self._arg(toks, i + 1, len(toks))
                    out.append(f"[{self.plain(a)}]")
                    i = i2
                    continue
                elif name in CITE_CMDS:
                    _, i2 = self._opt(toks, i + 1, len(toks))
                    _, i2 = self._opt(toks, i2, len(toks))
                    _, i2 = self._arg(toks, i2, len(toks))
                    out.append("[cite]")
                    i = i2
                    continue
                elif name in ("label", "vspace", "hspace") or name in DROP_WITH_ARG:
                    _, i2 = self._arg(toks, i + 1, len(toks))
                    i = i2
                    continue
                elif name in self.doc.macros if self.doc else False:  # type: ignore[operator]
                    expanded, i2 = self._expand(toks, i, len(toks))
                    out.append(self.plain(expanded))
                    i = i2
                    continue
                elif name in ("ldots", "dots"):
                    out.append("...")
                elif name == "times":
                    out.append("×")
                elif name == "pm":
                    out.append("±")
            i += 1
        return re.sub(r"[ \t]+", " ", "".join(out)).strip()

    def _expand(self, toks: list[Tok], i: int, end: int) -> tuple[list[Tok], int]:
        m = self.doc.macros[toks[i].value]  # type: ignore[union-attr]
        n = m["nargs"]
        j = i + 1
        args: list[list[Tok]] = []
        if m.get("default") is not None and n > 0:
            o, j = self._opt(toks, j, end)
            args.append(tokenize(o if o is not None else m["default"]))
            n -= 1
        for _ in range(n):
            a, j = self._arg(toks, j, end)
            args.append(a or [])
        body = tokenize(m["body"])
        out: list[Tok] = []
        for t in body:
            if t.kind == "text" and "#" in t.value:
                parts = re.split(r"#(\d)", t.value)
                for pi, part in enumerate(parts):
                    if pi % 2 == 0:
                        if part:
                            out.append(Tok("text", part, toks[i].pos, toks[i].end))
                    else:
                        k = int(part) - 1
                        if 0 <= k < len(args):
                            out.extend(args[k])
            else:
                out.append(Tok(t.kind, t.value, toks[i].pos, toks[i].end))
        return out, j

    # ------------------------------------------------------------------ sections / text
    def _emit(self, text: str, f: _File, pos: int) -> None:
        if not text:
            return
        if any(e["name"] in SKIP_TEXT_ENVS for e in self._env):
            return
        fl = self._float()
        if fl is not None:
            return  # float contents (captions handled separately) are not body text
        self._buf.append((text, f.path, f.line(pos)))

    def _float(self) -> dict | None:
        for e in reversed(self._env):
            if e["name"] in FLOAT_ENVS:
                return e
        return None

    def _close_section(self, f: _File | None, pos: int = 0) -> None:
        assert self.doc is not None
        text, sents = self._flush_buffer()
        if self._cur is None:
            if text.strip() and not self.doc.abstract:
                pass  # preamble / front matter text is ignored unless in abstract
            return
        self._cur.text += text
        self._cur.sentences.extend(sents)
        if f is not None:
            self._cur.end_line = f.line(pos)

    def _flush_buffer(self) -> tuple[str, list[dict]]:
        if not self._buf:
            return "", []
        full = []
        spans = []  # (start offset, file, line)
        off = 0
        for text, file, line in self._buf:
            spans.append((off, file, line))
            full.append(text)
            off += len(text)
        s = "".join(full)
        self._buf = []
        sents = []
        starts = [sp[0] for sp in spans]
        for m in re.finditer(r"[^\n]+(?:\n(?!\s*\n)[^\n]+)*", s):  # paragraphs
            para = m.group(0)
            base = m.start()
            pos = 0
            for chunk in _SENT_SPLIT.split(para):
                idx = para.find(chunk, pos)
                pos = idx + len(chunk)
                clean = re.sub(r"\s+", " ", chunk).strip()
                if len(clean) < 3:
                    continue
                k = bisect.bisect_right(starts, base + idx) - 1
                _, file, line = spans[max(k, 0)]
                # adjust line by newlines between span start and sentence start
                line += s[spans[max(k, 0)][0] : base + idx].count("\n")
                sents.append({"text": clean, "file": file, "line": line})
        return re.sub(r"[ \t]+", " ", s), sents

    def _number(self, level: int) -> str:
        lv = max(level - 2, 0) if level >= 2 else 0
        self._counters[lv] += 1
        for k in range(lv + 1, len(self._counters)):
            self._counters[k] = 0
        return ".".join(str(c) for c in self._counters[: lv + 1])

    # ------------------------------------------------------------------ main walk
    def _walk(self, f: _File, toks: list[Tok], i: int, end: int, depth: int) -> None:
        d = self.doc
        assert d is not None
        while i < end:
            t = toks[i]
            if t.kind == "text":
                self._emit(t.value.replace("~", " "), f, t.pos)
                i += 1
                continue
            if t.kind == "math":
                fl = self._float()
                if not any(e["name"] in MATH_ENVS for e in self._env) and fl is None:
                    self._emit(f"${t.value}$", f, t.pos)
                i += 1
                continue
            if t.kind in ("lbrace", "rbrace"):
                i += 1
                continue
            name = t.value
            base = name.rstrip("*")
            if name in ESCAPES:
                self._emit(ESCAPES[name], f, t.pos)
                i += 1
            elif base in SECTION_LEVELS:
                short, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                self._close_section(f, t.pos)
                level = SECTION_LEVELS[base]
                title = self.plain(arg)
                num = self._number(level) if not name.endswith("*") else ""
                sec = Section(level, title, num or title, f.path, f.line(t.pos))
                d.sections.append(sec)
                self._cur = sec
                i = j
            elif name == "label":
                arg, j = self._arg(toks, i + 1, end)
                lab = self.plain(arg)
                fl = self._float()
                env = self._env[-1]["name"] if self._env else None
                if fl is not None:
                    fl["label"] = lab
                    kind = "figure" if fl["name"].startswith(("figure", "wrapfigure", "subfigure")) else "table"
                elif env in MATH_ENVS:
                    kind = "equation"
                    self._env[-1]["label"] = lab
                elif self._cur is not None and self._cur.label is None:
                    kind = "section"
                    self._cur.label = lab
                else:
                    kind = "other"
                if lab in d.labels:
                    d.warnings.append(f"duplicate label {lab} at {f.path}:{f.line(t.pos)}")
                d.labels[lab] = {"kind": kind, "file": f.path, "line": f.line(t.pos),
                                 "section": self._cur.number if self._cur else None}
                i = j
            elif base in REF_CMDS:
                arg, j = self._arg(toks, i + 1, end)
                labs = [x.strip() for x in self.plain(arg).split(",") if x.strip()]
                for lab in labs:
                    d.refs.append({"label": lab, "cmd": base, "file": f.path, "line": f.line(t.pos),
                                   "section": self._cur.number if self._cur else None})
                self._emit(" ".join(f"[{x}]" for x in labs), f, t.pos)
                i = j
            elif base in CITE_CMDS:
                _, j = self._opt(toks, i + 1, end)
                _, j = self._opt(toks, j, end)
                arg, j = self._arg(toks, j, end)
                keys = [k.strip() for k in self.plain(arg).split(",") if k.strip()]
                d.citations.append({"keys": keys, "cmd": base, "file": f.path, "line": f.line(t.pos),
                                    "section": self._cur.number if self._cur else None})
                self._emit("[cite]", f, t.pos)
                i = j
            elif name == "caption":
                _, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                fl = self._float()
                if fl is not None:
                    fl["caption"] = self.plain(arg)
                    # labels inside the caption
                    self._walk(f, arg or [], 0, len(arg or []), depth)
                i = j
            elif name == "includegraphics":
                _, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                fl = self._float()
                path = self.plain(arg)
                if fl is not None:
                    fl["graphics"].append(path)
                else:
                    d.floats.append(Float("figure", f.path, f.line(t.pos), f.line(t.pos), graphics=[path],
                                          section=self._cur.number if self._cur else None))
                i = j
            elif name in ("input", "include", "subfile", "import"):
                arg, j = self._arg(toks, i + 1, end)
                if name == "import":
                    arg2, j = self._arg(toks, j, end)
                    target = self._resolve(posixpath.join(self.plain(arg), self.plain(arg2)))
                else:
                    target = self._resolve(self.plain(arg))
                if target:
                    self._walk_file(target, depth + 1)
                i = j
            elif name in ("bibliography", "addbibresource"):
                _, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                for b in self.plain(arg).split(","):
                    b = b.strip()
                    if b:
                        p = posixpath.normpath(posixpath.join(self._base, b if b.endswith(".bib") else b + ".bib"))
                        d.bibliography.append(p)
                i = j
            elif name in ("newcommand", "renewcommand", "providecommand", "newcommand*", "renewcommand*"):
                arg, j = self._arg(toks, i + 1, end)
                mname = (arg[0].value if arg and arg[0].kind == "cs" else self.plain(arg).lstrip("\\")) if arg else ""
                nargs_s, j = self._opt(toks, j, end)
                default, j = self._opt(toks, j, end)
                body, j = self._arg(toks, j, end)
                if mname:
                    raw = f.src[body[0].pos : body[-1].end] if body else ""
                    try:
                        nargs = int((nargs_s or "0").strip())
                    except ValueError:
                        nargs = 0
                    if name.startswith("providecommand") and mname in d.macros:
                        pass
                    else:
                        d.macros[mname] = {"nargs": nargs, "default": default, "body": raw,
                                           "file": f.path, "line": f.line(t.pos)}
                i = j
            elif name == "def":
                j = self._skip_ws(toks, i + 1, end)
                if j < end and toks[j].kind == "cs":
                    mname = toks[j].value
                    k = j + 1
                    # parameter text like #1#2 before the body
                    nargs = 0
                    while k < end and toks[k].kind == "text" and "#" in toks[k].value:
                        nargs = toks[k].value.count("#")
                        k += 1
                    body, k = self._arg(toks, k, end)
                    raw = f.src[body[0].pos : body[-1].end] if body else ""
                    d.macros[mname] = {"nargs": nargs, "default": None, "body": raw, "file": f.path,
                                       "line": f.line(t.pos)}
                    i = k
                else:
                    i = j
            elif name == "begin":
                arg, j = self._arg(toks, i + 1, end)
                env = self.plain(arg)
                entry: dict[str, Any] = {"name": env, "line": f.line(t.pos), "start": j, "label": None, "caption": "",
                         "graphics": [], "tab_start": None}
                if env in TABULAR_ENVS:
                    # skip column spec (and width for tabular*/tabularx)
                    if env in ("tabular*", "tabularx", "tabulary"):
                        _, j = self._arg(toks, j, end)
                    _, j = self._opt(toks, j, end)
                    _, j = self._arg(toks, j, end)
                    entry["tab_start"] = toks[j].pos if j < end else f.src.__len__()
                if env == "abstract":
                    self._close_section(f, t.pos)
                    self._buf = []
                self._env.append(entry)
                i = j
            elif name == "end":
                arg, j = self._arg(toks, i + 1, end)
                env = self.plain(arg)
                idx = max((k for k, e in enumerate(self._env) if e["name"] == env), default=None)
                if idx is None:
                    d.warnings.append(f"unmatched \\end{{{env}}} at {f.path}:{f.line(t.pos)}")
                    i = j
                    continue
                entry = self._env[idx]
                if env in TABULAR_ENVS and entry.get("tab_start") is not None:
                    raw = f.src[entry["tab_start"] : t.pos]
                    fl = self._float()
                    rows = parse_tabular(raw, self)
                    if fl is not None:
                        fl.setdefault("rows", []).extend(rows)
                        fl.setdefault("tab_line", f.line(entry["tab_start"]))
                    else:
                        d.floats.append(Float("table", f.path, entry["line"], f.line(t.pos), rows=rows,
                                              numbers=_numbers_in_rows(rows, f.line(entry["tab_start"])),
                                              section=self._cur.number if self._cur else None))
                if env in FLOAT_ENVS:
                    kind = "figure" if env.startswith(("figure", "wrapfigure", "subfigure")) else "table"
                    rows = entry.get("rows", [])
                    d.floats.append(Float(kind, f.path, entry["line"], f.line(t.pos), entry.get("label"),
                                          entry.get("caption", ""), entry.get("graphics", []), rows,
                                          _numbers_in_rows(rows, entry.get("tab_line", entry["line"])),
                                          self._cur.number if self._cur else None))
                if env in MATH_ENVS:
                    eq_src = f.src[toks[entry["start"]].pos if entry["start"] < end else t.pos : t.pos]
                    d.equations.append({"env": env, "label": entry.get("label"), "file": f.path,
                                        "line": entry["line"], "tex": eq_src.strip()[:2000]})
                if env == "abstract":
                    text, sents = self._flush_buffer()
                    d.abstract = re.sub(r"\s+", " ", text).strip()
                    self._abstract_sents = [{**x, "section": "abstract", "section_title": "Abstract"} for x in sents]
                del self._env[idx:]
                i = j
            elif name == "title":
                _, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                d.title = self.plain(arg)
                i = j
            elif name in DROP_WITH_ARG or name in ("author", "date", "url", "footnote"):
                _, j = self._opt(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                if name == "footnote":
                    self._emit(" (" + self.plain(arg) + ")", f, t.pos)
                elif name == "url":
                    self._emit(self.plain(arg), f, t.pos)
                i = j
            elif name == "href":
                _, j = self._arg(toks, i + 1, end)
                arg, j = self._arg(toks, j, end)
                self._emit(self.plain(arg), f, t.pos)
                i = j
            elif name in d.macros:
                expanded, j = self._expand(toks, i, end)
                self._walk(f, expanded, 0, len(expanded), depth + 1) if depth < self.max_depth else None
                i = j
            elif name in ("ldots", "dots"):
                self._emit("...", f, t.pos)
                i += 1
            elif name in ("times",):
                self._emit("×", f, t.pos)
                i += 1
            elif name == "pm":
                self._emit("±", f, t.pos)
                i += 1
            elif name in ("item",):
                _, j = self._opt(toks, i + 1, end)
                self._emit("\n", f, t.pos)
                i = j
            elif name in ("par",):
                self._emit("\n\n", f, t.pos)
                i += 1
            else:
                if base not in self._known_cs and not base.startswith("@"):
                    d.unknown_macros[base] = d.unknown_macros.get(base, 0) + 1
                i += 1  # unknown command: drop the name, keep following groups as text


def _cell_plain(raw: str, parser: LatexParser) -> str:
    toks = tokenize(raw)
    out = []
    i = 0
    while i < len(toks):
        t = toks[i]
        if t.kind == "cs" and t.value == "multicolumn":
            _, i = parser._arg(toks, i + 1, len(toks))
            _, i = parser._arg(toks, i, len(toks))
            a, i = parser._arg(toks, i, len(toks))
            out.append(parser.plain(a))
            continue
        if t.kind == "cs" and t.value == "multirow":
            _, i = parser._arg(toks, i + 1, len(toks))
            _, i = parser._arg(toks, i, len(toks))
            a, i = parser._arg(toks, i, len(toks))
            out.append(parser.plain(a))
            continue
        if t.kind == "cs" and t.value in ("hline", "toprule", "midrule", "bottomrule"):
            i += 1
            continue
        if t.kind == "cs" and t.value in ("cline", "cmidrule"):
            _, i = parser._opt(toks, i + 1, len(toks))
            # cmidrule may have (lr) trimming spec in text
            _, i = parser._arg(toks, i, len(toks))
            continue
        out.append(parser.plain([t]) if t.kind != "lbrace" else "")
        if t.kind == "lbrace":
            g, i = parser._group(toks, i, len(toks))
            out.append(parser.plain(g))
            continue
        i += 1
    return re.sub(r"\s+", " ", "".join(out)).strip()


def parse_tabular(raw: str, parser: LatexParser) -> list[list[str]]:
    rows = []
    # split on unescaped \\ ; keep line numbers approximately by counting newlines
    parts = re.split(r"(?<!\\)\\\\(?:\[[^\]]*\])?", raw)
    for part in parts:
        cells = re.split(r"(?<!\\)&", part)
        texts = [_cell_plain(c, parser) for c in cells]
        if any(x for x in texts):
            rows.append(texts)
    return rows


_NUM = re.compile(r"[-+]?\d+(?:\.\d+)?")


def _numbers_in_rows(rows: list[list[str]], line: int) -> list[dict]:
    out = []
    header = rows[0] if rows else []
    for ri, row in enumerate(rows):
        for ci, cell in enumerate(row):
            for m in _NUM.finditer(cell):
                raw = m.group(0)
                out.append({"value": float(raw), "raw": raw, "decimals": len(raw.split(".")[1]) if "." in raw else 0,
                            "row": ri, "col": ci, "row_label": row[0] if row else "",
                            "col_label": header[ci] if ci < len(header) else "", "line": line})
    return out


def parse_bibtex(src: str) -> dict[str, dict]:
    """Minimal BibTeX reader: entry type, key and brace/quote-delimited fields."""
    out: dict[str, dict] = {}
    i = 0
    while True:
        m = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,").search(src, i)
        if not m:
            break
        etype, key = m.group(1).lower(), m.group(2)
        j = m.end()
        depth = 1
        k = j
        while k < len(src) and depth:
            if src[k] == "{":
                depth += 1
            elif src[k] == "}":
                depth -= 1
            k += 1
        body = src[j : k - 1]
        fields = {}
        for fm in re.finditer(r"(\w+)\s*=\s*(\{(?:[^{}]|\{[^{}]*\})*\}|\"[^\"]*\"|\w+)", body):
            v = fm.group(2).strip()
            if v[:1] in "{\"":
                v = v[1:-1]
            fields[fm.group(1).lower()] = re.sub(r"\s+", " ", v.replace("{", "").replace("}", ""))
        if etype not in ("comment", "string", "preamble"):
            out[key] = {"type": etype, **fields}
        i = k
    return out


def parse_latex_project(root: str, read: Callable[[str], str | None]) -> LatexDocument:
    return LatexParser(read).parse(root)
