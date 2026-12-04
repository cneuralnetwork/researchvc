"""Output helpers: Rich for humans, stable JSON for machines (``--json`` anywhere on the line)."""

from __future__ import annotations

import functools
import json
import sys
from typing import Any

import typer
from rich.console import Console

from rvc_core.errors import RvcError

console = Console(highlight=False)
err_console = Console(stderr=True, highlight=False)
STATE = {"json": False}


def is_json() -> bool:
    return STATE["json"]


def emit(data: Any, human=None) -> None:
    """Print ``data`` as JSON in --json mode, else call ``human(data)`` (or pretty-print)."""
    if STATE["json"]:
        sys.stdout.write(json.dumps(data, indent=2, sort_keys=True, default=str) + "\n")
        return
    if human is None:
        console.print_json(json.dumps(data, default=str))
    elif callable(human):
        human(data)
    else:
        console.print(human)


def handle(fn):
    @functools.wraps(fn)
    def wrapper(*a, **kw):
        try:
            return fn(*a, **kw)
        except RvcError as e:
            if STATE["json"]:
                sys.stdout.write(json.dumps(e.to_dict(), indent=2, default=str) + "\n")
            else:
                err_console.print(f"[bold red]error:[/] {e.message}")
                if e.hint:
                    err_console.print(f"[dim]hint: {e.hint}[/]")
                for k, v in (e.details or {}).items():
                    if isinstance(v, list):
                        for x in v[:20]:
                            err_console.print(f"  [dim]{k}:[/] {x}")
            raise typer.Exit(e.exit_code) from None
        except KeyboardInterrupt:
            err_console.print("[yellow]interrupted[/]")
            raise typer.Exit(130) from None

    return wrapper


def short(h: str | None, n: int = 10) -> str:
    return h[:n] if h else "-"
