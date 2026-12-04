"""`.rvcignore` matching with Git-like semantics.

Supported: blank lines and ``#`` comments, ``!`` negation, trailing ``/`` (directories
only), leading ``/`` or an inner ``/`` anchors to the ignore file's directory, ``*``, ``?``,
``[...]`` and ``**`` (any number of directories). Last matching rule wins. As in Git, a file
inside an ignored directory cannot be re-included.

A built-in default list always applies first so that secrets and caches are not tracked by
accident; users can re-include with ``!pattern``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATTERNS = [
    ".rvc/", ".git/", ".hg/", ".svn/",
    # secrets / credentials
    ".env", ".env.*", "!.env.example", "*.pem", "*.key", "id_rsa*", "id_ed25519*", ".netrc", ".pypirc",
    "credentials.json", "*credentials*.json", "service-account*.json", "*.p12", "*.pfx", ".aws/", ".ssh/",
    # caches / temp
    "__pycache__/", "*.pyc", ".ipynb_checkpoints/", ".DS_Store", "Thumbs.db", "*.swp", "*~",
    "node_modules/", ".venv/", "venv/", ".mypy_cache/", ".pytest_cache/", ".ruff_cache/", ".rvc-tmp-*",
    # experiment tracker local state (referenced via integrations instead)
    "wandb/", "mlruns/",
]


def _translate(pat: str) -> str:
    i, n, out = 0, len(pat), []
    while i < n:
        c = pat[i]
        if c == "*":
            if i + 1 < n and pat[i + 1] == "*":
                # '**/' → zero or more dirs; '/**' → everything below; lone '**' → anything
                if i + 2 < n and pat[i + 2] == "/":
                    out.append("(?:.*/)?")
                    i += 3
                    continue
                out.append(".*")
                i += 2
                continue
            out.append("[^/]*")
        elif c == "?":
            out.append("[^/]")
        elif c == "[":
            j = pat.find("]", i + 1)
            if j == -1:
                out.append(re.escape(c))
            else:
                body = pat[i + 1 : j]
                if body.startswith("!"):
                    body = "^" + body[1:]
                out.append("[" + body.replace("\\", "\\\\") + "]")
                i = j
        elif c == "\\" and i + 1 < n:
            out.append(re.escape(pat[i + 1]))
            i += 1
        else:
            out.append(re.escape(c))
        i += 1
    return "".join(out)


@dataclass
class Rule:
    negate: bool
    dir_only: bool
    regex: re.Pattern
    base: str  # directory (repo-relative, '' for root) the rule is relative to
    source: str


def parse_rules(text: str, base: str = "") -> list[Rule]:
    rules = []
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.startswith("#"):
            continue
        negate = line.startswith("!")
        if negate:
            line = line[1:]
        dir_only = line.endswith("/")
        line = line.rstrip("/")
        if not line:
            continue
        anchored = "/" in line
        line = line.lstrip("/")
        body = _translate(line)
        rx = ("^" + body if anchored else "^(?:.*/)?" + body) + "$"
        rules.append(Rule(negate, dir_only, re.compile(rx), base, raw))
    return rules


class IgnoreMatcher:
    def __init__(self, root: Path, use_defaults: bool = True):
        self.root = root
        self.rules: list[Rule] = parse_rules("\n".join(DEFAULT_PATTERNS)) if use_defaults else []
        f = root / ".rvcignore"
        if f.exists():
            self.rules.extend(parse_rules(f.read_text(encoding="utf-8", errors="replace")))

    def _match(self, rel: str, is_dir: bool) -> bool | None:
        result = None
        for r in self.rules:
            if r.dir_only and not is_dir:
                continue
            sub = rel
            if r.base:
                if not rel.startswith(r.base + "/"):
                    continue
                sub = rel[len(r.base) + 1 :]
            if r.regex.match(sub):
                result = not r.negate
        return result

    def is_ignored(self, rel: str, is_dir: bool = False) -> bool:
        """``rel`` is a repo-relative POSIX path. Parent directories are checked too."""
        parts = rel.split("/")
        for i in range(1, len(parts)):
            if self._match("/".join(parts[:i]), True):
                return True
        return bool(self._match(rel, is_dir))
