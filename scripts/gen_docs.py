#!/usr/bin/env python
"""Regenerate generated docs from the code:

* docs/api/openapi.json, docs/api/README.md            (REST API)
* docs/reference/cli/*.md + apps/docs/data/cli.json    (one page per CLI command)

    uv run python scripts/gen_docs.py
"""

from __future__ import annotations

import html
import json
import os
import shutil
import tempfile
import typing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CLI_DIR = DOCS / "reference" / "cli"
DATA = ROOT / "apps" / "docs" / "data" / "cli.json"

# Curated, runnable examples (taken from the quickstart and the e2e workflow).
EXAMPLES: dict[str, str] = {
    "init": "$ rvc init\nInitialized empty ResearchVC repository in ~/study/.rvc",
    "add": "$ rvc add paper/ configs/",
    "status": "$ rvc status",
    "commit": '$ rvc commit -m "Baseline on eval"\n$ rvc commit --suggest        # research-oriented message from the staged facts',
    "log": "$ rvc log --oneline --research",
    "diff": "$ rvc diff HEAD~1 HEAD --semantic\n$ rvc diff --staged",
    "run": "$ rvc run --name baseline -d eval -- python train.py\n$ rvc run --name sweep -g lr-sweep --config configs/base.json -- python train.py --lr 3e-4",
    "dataset add": "$ rvc dataset add data/eval.jsonl --name eval --key id --label label",
    "dataset diff": "$ rvc dataset diff eval v1 v2",
    "manuscript add": "$ rvc manuscript add paper/main.tex",
    "manuscript diff": "$ rvc manuscript diff initial-submission revised-submission",
    "hypothesis add": '$ rvc hypothesis add "Reward normalization improves accuracy"',
    "hypothesis status": '$ rvc hypothesis status hypothesis:2c1c189c0e abandoned -r "contradicted by 3 seeds"',
    "claim add": ('$ rvc claim add "Our method reaches 71.2% accuracy." \\\n'
                  "    --category quantitative --source paper/main.tex:2 \\\n"
                  "    --evidence run:baseline-7e6a84 --metric accuracy --value 71.2"),
    "claim extract": "$ rvc claim extract              # heuristic, offline\n$ rvc claim extract --ai --accept # model extraction; links start as 'proposed'",
    "audit": "$ rvc audit\n$ rvc audit --severity error\n$ rvc audit --resolve 5448328f042e --note \"fixed in 3f2a\"",
    "graph impact": "$ rvc graph impact dataset:eval",
    "graph descendants": "$ rvc graph descendants dataset:eval",
    "branch create": "$ rvc branch create alternative-rewards --switch",
    "merge": "$ rvc merge alternative-rewards\n$ rvc merge --status\n$ rvc merge --resolve claim:03cc737bb2 --theirs",
    "release create": "$ rvc release create acl-submission --kind submission",
    "release diff": "$ rvc release diff initial-submission revised-submission --report revision.md",
    "reproduce": "$ rvc reproduce run:baseline-7e6a84\n$ rvc reproduce run:baseline-7e6a84 --execute",
    "ask": '$ rvc ask "Which experiments failed?"',
    "remote add": "$ rvc remote add origin https://rvc.example.org/api/v1/sync/lab/study",
    "push": "$ rvc push origin main",
    "clone": "$ rvc clone https://rvc.example.org/api/v1/sync/lab/study study --token $RVC_TOKEN",
    "experiments compare": "$ rvc experiments compare group:baseline group:normalized",
    "export": "$ rvc export study.rvcbundle",
}
RELATED_EXTRA = {"claim add": ["audit", "claim show", "claim extract"], "run": ["experiments", "reproduce", "commit"],
                 "audit": ["claim add", "graph stale", "dataset add"], "commit": ["status", "log", "diff"]}


def slug(words: list[str]) -> str:
    return "-".join(words) or "index"


def type_label(p) -> str:
    ann = getattr(getattr(p, "type_descriptor", None), "annotation", None)
    if typing.get_origin(ann) is list:
        args = typing.get_args(ann)
        return f"{getattr(args[0] if args else str, '__name__', 'str')} …"
    if ann is bool:
        return "flag"
    return getattr(ann, "__name__", None) or "str"


def describe(words: list[str], cmd) -> dict:
    help_text = (cmd.help or "").strip()
    args, opts = [], []
    for p in cmd.params:
        if getattr(p, "hidden", False):
            continue
        if p.param_type_name == "argument":
            args.append({"name": p.name.upper(), "type": type_label(p), "required": bool(p.required),
                         "help": p.help or "", "variadic": p.nargs == -1})
        else:
            names = sorted(p.opts, key=lambda o: (not o.startswith("--"), o)) + list(p.secondary_opts)
            default = p.default
            if isinstance(default, bool) or default in (None, "", [], ()):
                default = None
            opts.append({"names": names, "type": type_label(p), "required": bool(p.required), "help": p.help or "",
                         "default": default})
    usage = "rvc " + " ".join(words)
    is_group = hasattr(cmd, "commands")
    if opts or not is_group:
        usage += " [OPTIONS]"
    for a in args:
        usage += f" {a['name']}{'…' if a['variadic'] else ''}" if a["required"] else f" [{a['name']}]"
    if is_group:
        usage += " COMMAND [ARGS]…"
    if (cmd.context_settings or {}).get("allow_extra_args"):
        usage += " -- COMMAND…"
    return {"words": words, "name": " ".join(words), "slug": slug(words), "help": help_text, "usage": usage,
            "args": args, "opts": opts, "group": is_group,
            "subcommands": sorted(cmd.commands) if is_group else []}


def collect() -> list[dict]:
    from typer.main import get_command

    from rvc_cli.main import app

    out: list[dict] = []

    def walk(cmd, words):
        out.append(describe(words, cmd))
        if hasattr(cmd, "commands"):
            for name in sorted(cmd.commands):
                walk(cmd.commands[name], [*words, name])

    root = get_command(app)
    for name in sorted(root.commands):  # type: ignore[attr-defined]
        walk(root.commands[name], [name])  # type: ignore[attr-defined]
    return out


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def page_for(c: dict, by_name: dict[str, dict]) -> str:
    words = c["words"]
    kicker = "CLI · " + " · ".join(w.upper() for w in words[:-1]) if len(words) > 1 else "CLI · COMMAND"
    lines = ["---", "template: cli.html", f'title: "rvc {c["name"]}"', f'kicker: "{kicker}"', "---", "",
             f"# rvc {c['name']}", ""]
    paras = [p.strip() for p in c["help"].split("\n\n") if p.strip()] or ["(No description yet.)"]
    lines.append(f'<p class="lead">{esc(paras[0])}</p>')
    lines += [f"<p>{esc(p)}</p>" for p in paras[1:]]
    lines += ["", '<div class="usage"><div class="usage-label">USAGE</div>'
              f'<div class="usage-line"><span class="prompt">$</span> {esc(c["usage"])}</div></div>', ""]
    if c["args"]:
        lines += ["## Arguments", "", '<div class="params">']
        for a in c["args"]:
            req = ' <span class="req">required</span>' if a["required"] else ""
            lines.append(f'<div class="param"><span class="p-name">{esc(a["name"])}{req}</span>'
                         f'<span class="p-type">{esc(a["type"])}</span><span class="p-help">{esc(a["help"]) or "—"}</span></div>')
        lines += ["</div>", ""]
    if c["opts"]:
        lines += ["## Options", "", '<div class="params">']
        for o in c["opts"]:
            req = ' <span class="req">required</span>' if o["required"] else ""
            dflt = f'{" " if o["help"] else ""}<span class="p-default">Default: {esc(str(o["default"]))}.</span>' if o["default"] is not None else ""
            lines.append(f'<div class="param"><span class="p-name">{esc(", ".join(o["names"]))}{req}</span>'
                         f'<span class="p-type">{esc(o["type"])}</span>'
                         f'<span class="p-help">{esc(o["help"]) or ("" if dflt else "—")}{dflt}</span></div>')
        lines += ["</div>", "",
                  '<p class="aside">Plus the global <code>--json</code>, accepted anywhere on the line. Errors use the '
                  'stable codes listed in the <a href="../#exit-codes">CLI overview</a>.</p>', ""]
    if c["subcommands"]:
        lines += ["## Subcommands", "", '<div class="params">']
        for s in c["subcommands"]:
            sub = by_name[f"{c['name']} {s}"]
            summary = sub["help"].split("\n")[0] if sub["help"] else ""
            lines.append(f'<a class="param param-link" href="../{sub["slug"]}/"><span class="p-name">rvc {esc(sub["name"])}</span>'
                         f'<span class="p-type">→</span><span class="p-help">{esc(summary) or "—"}</span></a>')
        lines += ["</div>", ""]
    ex = EXAMPLES.get(c["name"])
    if ex:
        lines += ["## Example", "", "```console", ex, "```", ""]
    if c["name"] == "claim add":
        lines += ['<div class="compare"><div class="cmp"><div class="cmp-label">QUOTED</div><div class="cmp-val">71.2</div></div>'
                  '<div class="cmp cmp-accent"><div class="cmp-label">EVIDENCE</div><div class="cmp-val">73.8</div></div></div>',
                  "", "The run reports accuracy 0.738. At the paper’s printed precision that is 73.8, so `rvc audit` "
                  "flags the claim. Comparisons are deterministic.", ""]
    related: list[str] = []
    if len(words) > 1:
        parent = " ".join(words[:-1])
        related += [parent] + [f"{parent} {s}" for s in by_name[parent]["subcommands"] if s != words[-1]]
    related += RELATED_EXTRA.get(c["name"], [])
    related = [r for r in dict.fromkeys(related) if r in by_name and r != c["name"]][:8]
    if related:
        lines += ["## Related", "", '<div class="chips">']
        lines += [f'<a class="chip mono" href="../{by_name[r]["slug"]}/">rvc {esc(r)}</a>' for r in related]
        lines += ["</div>", ""]
    lines += ['<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>', ""]
    return "\n".join(lines)


def cli_reference() -> None:
    from rvc_core import errors as E

    cmds = collect()
    by_name = {c["name"]: c for c in cmds}
    if CLI_DIR.exists():
        shutil.rmtree(CLI_DIR)
    CLI_DIR.mkdir(parents=True)
    for c in cmds:
        (CLI_DIR / f"{c['slug']}.md").write_text(page_for(c, by_name))
    classes = sorted({c for c in vars(E).values() if isinstance(c, type) and issubclass(c, E.RvcError)},
                     key=lambda c: c.exit_code)
    top = [c for c in cmds if len(c["words"]) == 1]
    idx = ["---", "template: cli.html", 'title: "CLI reference"', 'kicker: "REFERENCE · CLI"', "---", "",
           "# CLI reference", "",
           '<p class="lead">Every <code>rvc</code> command, generated from the CLI definition. Every command accepts '
           "<code>--json</code> anywhere on the line for machine-readable output.</p>", "", "## Commands", "",
           '<div class="params">']
    for c in top:
        summary = c["help"].split("\n")[0] if c["help"] else ""
        idx.append(f'<a class="param param-link" href="{c["slug"]}/"><span class="p-name">rvc {esc(c["name"])}</span>'
                   f'<span class="p-type">{"group" if c["group"] else ""}</span><span class="p-help">{esc(summary) or "—"}</span></a>')
    idx += ["</div>", "", "## Exit codes", "",
            "Errors print as `{\"error\", \"message\", \"hint\"}` with `--json`, and every error class has a stable "
            "exit code for scripting:", "", '<div class="params">']
    for k in classes:
        idx.append(f'<div class="param"><span class="p-name code-num">{k.exit_code}</span>'
                   f'<span class="p-type"></span><span class="p-help mono-help">{esc(k.code)}</span></div>')
    idx += ["</div>", "", '<p class="gen">generated from the CLI definition · scripts/gen_docs.py</p>', ""]
    (CLI_DIR / "index.md").write_text("\n".join(idx))
    DATA.parent.mkdir(parents=True, exist_ok=True)
    DATA.write_text(json.dumps([{"name": c["name"], "slug": c["slug"], "depth": len(c["words"])} for c in cmds],
                               indent=1) + "\n")


def openapi() -> None:
    os.environ.setdefault("RVC_DATABASE_URL", f"sqlite:///{tempfile.mkdtemp()}/openapi.db")
    from rvc_api.app import create_app

    spec = create_app().openapi()
    (DOCS / "api" / "openapi.json").write_text(json.dumps(spec, indent=1, sort_keys=True) + "\n")
    lines = ["---", 'kicker: "REFERENCE · REST API"', "---", "", "# REST API endpoints", "",
             "Generated from the server's OpenAPI schema (`scripts/gen_docs.py`). Browse it interactively in the "
             "[API explorer](explorer.md); a running server serves the live schema at `/api/v1/openapi.json`.", "",
             "| Method | Path | Summary | Tag |", "|---|---|---|---|"]
    for path in sorted(spec["paths"]):
        for method, op in sorted(spec["paths"][path].items()):
            lines.append(f"| {method.upper()} | `{path}` | {op.get('summary', '')} | {', '.join(op.get('tags', []))} |")
    (DOCS / "api" / "README.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    openapi()
    cli_reference()
    n = len(list(CLI_DIR.glob("*.md")))
    print(f"regenerated docs/api/* and {n} CLI reference pages")
