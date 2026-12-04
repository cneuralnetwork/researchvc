import { entityType } from "./format";

/** Display metadata per research entity type. Colours are muted and only used as small markers. */
export const TYPE_META: Record<string, { label: string; plural: string; color: string }> = {
  research_question: { label: "Research question", plural: "Research questions", color: "#64748b" },
  hypothesis: { label: "Hypothesis", plural: "Hypotheses", color: "#7c6fd6" },
  dataset: { label: "Dataset", plural: "Datasets", color: "#0e8a8a" },
  run: { label: "Run", plural: "Runs", color: "#2f6fd6" },
  result: { label: "Result", plural: "Results", color: "#4f86c6" },
  figure: { label: "Figure", plural: "Figures", color: "#8a7f5a" },
  table: { label: "Table", plural: "Tables", color: "#8a7f5a" },
  claim: { label: "Claim", plural: "Claims", color: "#c0702d" },
  manuscript: { label: "Manuscript", plural: "Manuscripts", color: "#55606e" },
  decision: { label: "Decision", plural: "Decisions", color: "#3f8f5f" },
  review_comment: { label: "Review comment", plural: "Review comments", color: "#b0506a" },
  rebuttal: { label: "Rebuttal", plural: "Rebuttals", color: "#9a5aa0" },
  release: { label: "Release", plural: "Releases", color: "#4b5563" },
  note: { label: "Note", plural: "Notes", color: "#8b8b94" },
};

export function typeMeta(type: string) {
  return TYPE_META[type] ?? { label: type.replace(/_/g, " "), plural: type, color: "#8b8b94" };
}

/** Column order for the deterministic layered graph layout. */
export const TYPE_ORDER = [
  "research_question",
  "hypothesis",
  "dataset",
  "run",
  "result",
  "figure",
  "table",
  "claim",
  "manuscript",
  "review_comment",
  "rebuttal",
  "decision",
  "release",
  "note",
];

export function safeDecode(s: string): string {
  try {
    return decodeURIComponent(s);
  } catch {
    return s;
  }
}

const enc = encodeURIComponent;

/** Best page for an entity id (or "commit:<oid>") inside a project. */
export function entityHref(base: string, id: string): string {
  const t = entityType(id);
  switch (t) {
    case "run":
      return `${base}/experiments/${enc(id)}`;
    case "dataset":
      return `${base}/datasets/${enc(id)}`;
    case "claim":
      return `${base}/claims/${enc(id)}`;
    case "manuscript":
      return `${base}/manuscripts/${enc(id)}`;
    case "release":
      return `${base}/releases/${enc(id.slice(8))}`;
    case "commit":
      return `${base}/history/${enc(id.slice(7))}`;
    default:
      return `${base}/entities/${enc(id)}`;
  }
}

export function commitHref(base: string, oid: string): string {
  return `${base}/history/${enc(oid)}`;
}

/** Link into the manuscript viewer at a file:line. `manuscript` may be omitted ("_" resolves it). */
export function fileHref(base: string, path: string, line?: number | null, manuscript?: string | null): string {
  const q = new URLSearchParams({ file: path });
  if (line) q.set("line", String(line));
  return `${base}/manuscripts/${enc(manuscript ?? "_")}?${q.toString()}`;
}

/** Parse "path:line" keys used by the manuscript claim index. */
export function parseLocation(key: string): { path: string; line: number | null } {
  const i = key.lastIndexOf(":");
  if (i === -1) return { path: key, line: null };
  const n = Number(key.slice(i + 1));
  return Number.isInteger(n) ? { path: key.slice(0, i), line: n } : { path: key, line: null };
}
