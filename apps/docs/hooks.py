"""MkDocs hooks for the ResearchVC docs theme.

* config.extra.git: branch + short commit shown on the landing page
* config.extra.cli_commands: command list for the CLI reference sidebar (scripts/gen_docs.py)
* page.meta.section / kicker defaults, serif accent on the title (front matter `accent`), badges
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

HERE = Path(__file__).parent


def _git(*args: str) -> str | None:
    try:
        r = subprocess.run(["git", *args], cwd=HERE, capture_output=True, text=True, timeout=5, check=False)
    except OSError:
        return None
    return r.stdout.strip() or None if r.returncode == 0 else None


def on_config(config, **kwargs):
    extra = config["extra"]
    branch = os.environ.get("VERCEL_GIT_COMMIT_REF") or _git("rev-parse", "--abbrev-ref", "HEAD")
    extra["git"] = {"branch": branch if branch and branch != "HEAD" else "main",
                    "sha": _git("rev-parse", "--short=7", "HEAD") or ""}
    data = HERE / "data" / "cli.json"
    extra["cli_commands"] = json.loads(data.read_text()) if data.exists() else []
    return config


def _section(page, nav) -> str:
    if page.url.startswith("reference/cli/"):
        return "Reference"
    for anc in reversed(page.ancestors):
        return anc.title
    return ""


def on_page_context(context, page, config, nav, **kwargs):
    page.meta.setdefault("section", _section(page, nav))
    if "kicker" not in page.meta and page.meta["section"]:
        page.meta["kicker"] = f"{page.meta['section'].upper()} · {page.title.upper()}"
    return context


_H1 = re.compile(r"<h1([^>]*)>(.*?)</h1>", re.S)


def on_page_content(html, page, config, files, **kwargs):
    accent = page.meta.get("accent")
    badges = page.meta.get("badges") or []
    if accent:
        lead = re.match(r"^[,.:;]*", accent).group(0)  # punctuation stays in the sans part: "Quickstart, in …"
        rest = accent[len(lead):].strip()

        def h1(m):
            title = re.sub(r'<a class="headerlink".*?</a>', "", m.group(2)).strip()
            return f'<h1{m.group(1)}>{title}{lead} <span class="serif">{rest}</span></h1>'

        html = _H1.sub(h1, html, count=1)
    if badges:
        spans = "".join(f'<span class="{"ok" if str(b).startswith("✓") else ""}">{b}</span>' for b in badges)
        # badges go right after the lead paragraph that follows the title
        html = re.sub(r"(</h1>\s*<p>.*?</p>)", lambda m: m.group(1) + f'<div class="badges">{spans}</div>', html,
                      count=1, flags=re.S)
    return html
