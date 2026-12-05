# ADR 0004 — Claims are assertions; audit findings are tiered and never verdicts

Status: accepted (2026-12-04)

Registering a claim records what the authors assert, with a source location and optional
bindings of quoted numbers to evidence metrics (`values[{quoted, decimals, scale, run, metric}]`).
This makes the most valuable check — "does the manuscript number still match its evidence?" —
an exact, deterministic comparison at the manuscript's printed precision.

Audit findings are separated into `deterministic`, `heuristic` and `ai` tiers, carry evidence
and a suggestion, have stable ids (hash of check + subject) so their status
(open/acknowledged/resolved/dismissed) survives re-runs, and are always presented as places to
check rather than judgments of integrity.
