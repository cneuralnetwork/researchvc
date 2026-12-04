import type { Manuscript } from "./api";
import { parseLocation } from "./entities";

export interface LineMarker {
  kind: "claim" | "stale" | "finding";
  id: string;
  label: string;
  severity?: string;
}

/** Line markers for one file: claims at their source lines, findings at evidence lines / claim lines. */
export function buildMarkers(ms: Manuscript, file: string): Map<number, LineMarker[]> {
  const map = new Map<number, LineMarker[]>();
  const add = (line: number, m: LineMarker) => {
    const list = map.get(line) ?? [];
    if (!list.some((x) => x.kind === m.kind && x.id === m.id)) list.push(m);
    map.set(line, list);
  };
  const claimLoc = new Map<string, { path: string; line: number | null }>();
  for (const [key, claims] of Object.entries(ms.claims)) {
    const loc = parseLocation(key);
    for (const c of claims) {
      claimLoc.set(c.id, loc);
      if (loc.path === file && loc.line) add(loc.line, { kind: "claim", id: c.id, label: c.text ?? c.id });
    }
  }
  for (const f of ms.findings) {
    const kind: LineMarker["kind"] = f.code === "stale_metric" ? "stale" : "finding";
    const lines = new Set<number>();
    for (const ev of f.evidence) if (ev.path === file && typeof ev.line === "number") lines.add(ev.line);
    for (const ent of f.entities) {
      const loc = claimLoc.get(ent);
      if (loc && loc.path === file && loc.line) lines.add(loc.line);
    }
    for (const l of lines) add(l, { kind, id: f.id, label: f.title, severity: f.severity });
  }
  for (const list of map.values()) list.sort((a, b) => (a.kind === "claim" ? 1 : 0) - (b.kind === "claim" ? 1 : 0));
  return map;
}

