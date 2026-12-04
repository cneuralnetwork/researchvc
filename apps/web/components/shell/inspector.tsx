"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink, X } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { entityHref, typeMeta } from "@/lib/entities";
import { formatDateTime, formatValue } from "@/lib/format";
import type { GraphEdge } from "@/lib/api";
import { AiBadge, EntityLink, ErrorState, KeyValue, LoadingState, StatusBadge, TypeDot } from "@/components/common";
import { Badge } from "@/components/ui/badge";

const HIDDEN = new Set(["status_history", "config", "environment", "hardware", "gpu", "git", "command", "metrics", "resources", "outputs", "inputs"]);

export function Inspector({ id, onClose }: { id: string; onClose: () => void }) {
  const { api, base, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "entity", id, revKey], queryFn: () => api.entity(id, rev) });
  const n = q.data;

  return (
    <aside
      className="flex w-[22rem] shrink-0 flex-col border-l border-border bg-bg max-lg:absolute max-lg:inset-y-0 max-lg:right-0 max-lg:z-30 max-lg:shadow-pop"
      aria-label="Entity inspector"
      data-testid="inspector"
    >
      <div className="flex h-10 items-center justify-between border-b border-border px-3">
        <span className="text-xs font-medium text-fg-subtle">Inspector</span>
        <div className="flex items-center gap-1">
          <Link href={entityHref(base, id)} className="rounded p-1 text-fg-subtle hover:bg-hover hover:text-fg" aria-label="Open full page" title="Open full page">
            <ExternalLink className="size-3.5" />
          </Link>
          <button type="button" onClick={onClose} className="rounded p-1 text-fg-subtle hover:bg-hover hover:text-fg" aria-label="Close inspector">
            <X className="size-3.5" />
          </button>
        </div>
      </div>
      <div className="flex-1 overflow-y-auto p-3">
        {q.isLoading ? <LoadingState rows={8} /> : null}
        {q.error ? <ErrorState error={q.error} retry={() => void q.refetch()} /> : null}
        {n ? (
          <div className="space-y-4">
            <div>
              <div className="flex items-center gap-1.5 text-xs text-fg-subtle">
                <TypeDot type={n.type} />
                {typeMeta(n.type).label} · v{n.version}
              </div>
              <h2 className="mt-1 text-[14px] leading-snug font-semibold">{n.title}</h2>
              <p className="mt-0.5 font-mono text-[11px] break-all text-fg-subtle">{n.id}</p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <StatusBadge status={n.status} />
                {n.evidence_chain?.some((e) => !e.is_current_version) ? <Badge tone="stale">stale evidence</Badge> : null}
              </div>
            </div>
            <KeyValue
              items={[
                ["Author", n.author ?? "—"],
                ["Recorded", formatDateTime(n.created_at)],
                ...Object.entries(n.data)
                  .filter(([k, v]) => !HIDDEN.has(k) && !k.endsWith("_blob") && v !== null && v !== "" && !(Array.isArray(v) && !v.length))
                  .slice(0, 10)
                  .map(([k, v]) => [k, <span key={k} className="break-words">{formatValue(v)}</span>] as [string, React.ReactNode]),
              ]}
            />
            <EdgeList title="Outgoing" edges={n.out_edges} dir="out" />
            <EdgeList title="Incoming" edges={n.in_edges} dir="in" />
            {n.history.length > 1 ? (
              <div>
                <h3 className="mb-1 text-xs font-medium text-fg-subtle">Version history</h3>
                <ol className="space-y-1">
                  {n.history.map((h) => (
                    <li key={h.version_id} className="flex items-center gap-2 text-xs">
                      <span className="w-6 font-mono text-fg-subtle">v{h.version}</span>
                      <span className="text-fg-muted">{formatDateTime(h.created_at)}</span>
                      {h.status ? <StatusBadge status={h.status} /> : null}
                    </li>
                  ))}
                </ol>
              </div>
            ) : null}
            <Link href={entityHref(base, id)} className="inline-block text-[13px] text-accent hover:underline">
              Open full page →
            </Link>
          </div>
        ) : null}
      </div>
    </aside>
  );
}

function EdgeList({ title, edges, dir }: { title: string; edges: GraphEdge[]; dir: "in" | "out" }) {
  if (!edges.length) return null;
  return (
    <div>
      <h3 className="mb-1 text-xs font-medium text-fg-subtle">
        {title} ({edges.length})
      </h3>
      <ul className="space-y-1">
        {edges.slice(0, 30).map((e) => (
          <li key={e.key} className="flex items-center gap-1.5 text-xs">
            <span className="w-24 shrink-0 font-mono text-[10px] text-fg-subtle">{e.type}</span>
            <EntityLink id={dir === "out" ? e.target : e.source} showType className="min-w-0" />
            {e.review_status === "proposed" ? <Badge tone="info">proposed</Badge> : null}
            {e.origin === "ai" || e.model ? <AiBadge model={e.model} /> : null}
          </li>
        ))}
      </ul>
    </div>
  );
}
