/**
 * Deterministic layered layout for the research graph: one column per entity type
 * (in TYPE_ORDER), nodes sorted within a column by their mean neighbour position to
 * reduce crossings (one barycentre sweep), then stacked vertically.
 */
import { TYPE_ORDER } from "./entities";

export interface LayoutNode {
  id: string;
  type: string;
  title: string;
}
export interface LayoutEdge {
  source: string;
  target: string;
}

export const COL_WIDTH = 250;
export const ROW_HEIGHT = 64;

export function layoutGraph(nodes: LayoutNode[], edges: LayoutEdge[]): Map<string, { x: number; y: number }> {
  const present = new Set(nodes.map((n) => n.type));
  const extra = [...present].filter((t) => !TYPE_ORDER.includes(t)).sort();
  const columns = [...TYPE_ORDER.filter((t) => present.has(t)), ...extra];
  const byCol = new Map<string, LayoutNode[]>();
  for (const t of columns) byCol.set(t, []);
  for (const n of nodes) byCol.get(n.type)?.push(n);
  for (const list of byCol.values()) list.sort((a, b) => a.title.localeCompare(b.title) || a.id.localeCompare(b.id));

  const index = new Map<string, number>();
  const assign = () => {
    for (const list of byCol.values()) list.forEach((n, i) => index.set(n.id, i));
  };
  assign();

  const nbrs = new Map<string, string[]>();
  for (const e of edges) {
    if (!index.has(e.source) || !index.has(e.target)) continue;
    (nbrs.get(e.source) ?? nbrs.set(e.source, []).get(e.source)!).push(e.target);
    (nbrs.get(e.target) ?? nbrs.set(e.target, []).get(e.target)!).push(e.source);
  }
  for (const list of byCol.values()) {
    const score = new Map<string, number>();
    for (const n of list) {
      const ns = nbrs.get(n.id) ?? [];
      score.set(n.id, ns.length ? ns.reduce((s, x) => s + (index.get(x) ?? 0), 0) / ns.length : (index.get(n.id) ?? 0));
    }
    list.sort((a, b) => (score.get(a.id) ?? 0) - (score.get(b.id) ?? 0) || a.id.localeCompare(b.id));
  }
  assign();

  const tallest = Math.max(1, ...[...byCol.values()].map((l) => l.length));
  const pos = new Map<string, { x: number; y: number }>();
  columns.forEach((t, ci) => {
    const list = byCol.get(t) ?? [];
    const offset = ((tallest - list.length) * ROW_HEIGHT) / 2;
    list.forEach((n, ri) => pos.set(n.id, { x: ci * COL_WIDTH, y: offset + ri * ROW_HEIGHT }));
  });
  return pos;
}
