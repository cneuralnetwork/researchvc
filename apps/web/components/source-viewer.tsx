"use client";

import * as React from "react";
import { AlertTriangle, Quote } from "lucide-react";
import { cn } from "@/lib/utils";

export type { LineMarker } from "@/lib/markers";
import type { LineMarker } from "@/lib/markers";

/** Light LaTeX tokenisation for readability: commands and comments. */
function renderLatexLine(line: string): React.ReactNode {
  const out: React.ReactNode[] = [];
  let comment = -1;
  for (let i = 0; i < line.length; i++) {
    if (line[i] === "%" && (i === 0 || line[i - 1] !== "\\")) {
      comment = i;
      break;
    }
  }
  const code = comment === -1 ? line : line.slice(0, comment);
  const re = /\\[a-zA-Z@]+\*?|\\./g;
  let last = 0;
  let m: RegExpExecArray | null;
  let k = 0;
  while ((m = re.exec(code)) !== null) {
    if (m.index > last) out.push(code.slice(last, m.index));
    out.push(
      <span key={k++} className="text-accent">
        {m[0]}
      </span>,
    );
    last = m.index + m[0].length;
  }
  if (last < code.length) out.push(code.slice(last));
  if (comment !== -1)
    out.push(
      <span key={k++} className="text-fg-subtle italic">
        {line.slice(comment)}
      </span>,
    );
  return out;
}

export function SourceViewer({
  text,
  path,
  markers,
  highlightLine,
  onMarkerClick,
  activeMarker,
}: {
  text: string;
  path: string;
  markers: Map<number, LineMarker[]>;
  highlightLine?: number | null;
  onMarkerClick: (line: number, m: LineMarker) => void;
  activeMarker?: string | null;
}) {
  const lines = React.useMemo(() => text.replace(/\n$/, "").split("\n"), [text]);
  const isLatex = /\.(tex|bib|sty|cls)$/.test(path);
  const ref = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    if (!highlightLine) return;
    ref.current?.querySelector(`[data-line="${highlightLine}"]`)?.scrollIntoView({ block: "center" });
  }, [highlightLine, text]);

  return (
    <div ref={ref} className="overflow-auto font-mono text-[12px] leading-[20px]" role="region" aria-label={`Source of ${path}`} data-testid="source-viewer">
      <table className="w-full border-collapse">
        <tbody>
          {lines.map((l, i) => {
            const n = i + 1;
            const ms = markers.get(n) ?? [];
            const hasStale = ms.some((m) => m.kind === "stale");
            const hasFinding = ms.some((m) => m.kind === "finding");
            return (
              <tr
                key={n}
                data-line={n}
                className={cn(
                  n === highlightLine && "bg-warning-soft",
                  hasStale && n !== highlightLine && "bg-stale-soft/60",
                  !hasStale && hasFinding && n !== highlightLine && "bg-danger-soft/40",
                )}
              >
                <td className="w-12 border-r border-border px-1 align-top select-none">
                  <div className="flex items-center justify-end gap-0.5 pt-0.5">
                    {ms.map((m) => (
                      <button
                        key={`${m.kind}:${m.id}`}
                        type="button"
                        onClick={() => onMarkerClick(n, m)}
                        title={m.label}
                        aria-label={`${m.kind === "claim" ? "Claim" : m.kind === "stale" ? "Stale result" : "Audit finding"} on line ${n}: ${m.label}`}
                        data-testid={m.kind === "stale" ? "stale-marker" : m.kind === "claim" ? "claim-marker" : "finding-marker"}
                        className={cn(
                          "flex size-4 items-center justify-center rounded-sm",
                          m.kind === "claim" && "bg-accent-soft text-accent",
                          m.kind === "stale" && "bg-stale text-white dark:text-black",
                          m.kind === "finding" && (m.severity === "error" ? "bg-danger-soft text-danger" : "bg-warning-soft text-warning"),
                          activeMarker === m.id && "ring-2 ring-ring",
                        )}
                      >
                        {m.kind === "claim" ? <Quote className="size-2.5" /> : <AlertTriangle className="size-2.5" />}
                      </button>
                    ))}
                  </div>
                </td>
                <td className="w-10 px-2 text-right align-top text-fg-subtle select-none">{n}</td>
                <td className="pr-4 align-top whitespace-pre-wrap break-words">{isLatex ? renderLatexLine(l) : l || " "}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
