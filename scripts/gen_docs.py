#!/usr/bin/env python
"""Regenerate the generated reference docs: docs/api/openapi.json, docs/api/README.md, docs/cli-reference.md.

    uv run python scripts/gen_docs.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
HELP_COLUMNS = "80"  # fits the docs site's content column without horizontal scrolling


def openapi() -> None:
    os.environ.setdefault("RVC_DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/openapi.db")
    from rvc_api.app import create_app

    spec = create_app().openapi()
    (DOCS / "api" / "openapi.json").write_text(json.dumps(spec, indent=1, sort_keys=True) + "\n")
    lines = ["# REST API endpoints", "",
             "Generated from the server's OpenAPI schema (`scripts/gen_docs.py`). Browse it interactively in the "
             "[API explorer](explorer.md); a running server serves the live schema at `/api/v1/openapi.json`.", "",
             "| Method | Path | Summary | Tag |", "|---|---|---|---|"]
    for path in sorted(spec["paths"]):
        for method, op in sorted(spec["paths"][path].items()):
            lines.append(f"| {method.upper()} | `{path}` | {op.get('summary', '')} | {', '.join(op.get('tags', []))} |")
    (DOCS / "api" / "README.md").write_text("\n".join(lines) + "\n")


def cli_reference() -> None:
    from typer.main import get_command

    from rvc_cli.main import app
    from rvc_core import errors as E

    rvc = str(Path(sys.executable).parent / "rvc")
    env = {**os.environ, "TERM": "dumb", "COLUMNS": HELP_COLUMNS, "NO_COLOR": "1"}
    out = ["# CLI reference", "",
           "Generated from the CLI's own help (`scripts/gen_docs.py`). Every command accepts `--json` anywhere on "
           "the line for machine-readable output. Errors are reported as "
           "`{\"error\": <code>, \"message\": ..., \"hint\": ...}` with a stable exit code:", "",
           "| Exit code | Error |", "|---|---|"]
    classes = {c for c in vars(E).values() if isinstance(c, type) and issubclass(c, E.RvcError)}
    for c in sorted(classes, key=lambda c: c.exit_code):
        out.append(f"| {c.exit_code} | `{c.code}` |")
    out.append("")

    def walk(cmd, words: list[str]) -> None:
        r = subprocess.run([rvc, *words, "--help"], capture_output=True, text=True, env=env, check=False)
        text = "\n".join(line.rstrip() for line in r.stdout.strip().splitlines())
        out.append(f"## `rvc {' '.join(words)}`\n\n```text\n{text}\n```\n")
        if hasattr(cmd, "commands"):
            for name in sorted(cmd.commands):
                walk(cmd.commands[name], [*words, name])

    root = get_command(app)
    for name in sorted(root.commands):  # type: ignore[attr-defined]
        walk(root.commands[name], [name])
    (DOCS / "cli-reference.md").write_text(re.sub(r"\x1b\[[0-9;]*m", "", "\n".join(out)))


if __name__ == "__main__":
    openapi()
    cli_reference()
    print("regenerated docs/api/openapi.json, docs/api/README.md, docs/cli-reference.md")
