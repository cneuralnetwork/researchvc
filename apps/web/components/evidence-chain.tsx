"use client";

import { ArrowRight } from "lucide-react";
import type { EvidenceLink } from "@/lib/api";
import { formatMetric } from "@/lib/format";
import { typeMeta } from "@/lib/entities";
import { Badge } from "@/components/ui/badge";
import { AiBadge, EmptyState, EntityLink, StatusBadge, TypeDot } from "@/components/common";

/** Claim → evidence (run/result) → upstream (datasets, configs…) with version currency flags. */
export function EvidenceChain({ chain, compact = false }: { chain: EvidenceLink[]; compact?: boolean }) {
  if (!chain.length) return <EmptyState title="No evidence linked" className="py-6">This claim has no SUPPORTS or CONTRADICTS edges.</EmptyState>;
  return (
    <ol className="space-y-2" data-testid="evidence-chain">
      {chain.map((l) => {
        const ev = l.evidence;
        const metrics = (ev?.data?.metrics ?? {}) as Record<string, { last?: number }>;
        const cited = l.edge.evidence.filter((x) => typeof x.metric === "string").map((x) => String(x.metric));
        const datasets = l.upstream.filter((u) => u.type === "dataset");
        const machine = l.edge.origin !== "declared" || !!l.edge.model;
        return (
          <li key={l.edge.key} className="rounded-md border border-border p-2.5 text-[13px]">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge tone={l.edge.type === "CONTRADICTS" ? "danger" : "success"} className="font-mono">
                {l.edge.type}
              </Badge>
              {ev ? <EntityLink id={ev.id} title={`${ev.title}`} showType /> : <span className="font-mono">{l.edge.source}</span>}
              {ev?.status ? <StatusBadge status={ev.status} /> : null}
              {l.is_current_version ? (
                <Badge tone="success">current version</Badge>
              ) : (
                <Badge tone="stale" title="The claim is linked to an older version of this evidence">
                  stale: evidence changed since linking
                </Badge>
              )}
              {l.edge.review_status !== "accepted" ? <StatusBadge status={l.edge.review_status} /> : null}
              {machine ? <AiBadge model={l.edge.model} /> : null}
            </div>
            <div className="mt-1 font-mono text-[11px] text-fg-subtle">{l.edge.source}</div>
            {cited.length ? (
              <div className="mt-1.5 flex flex-wrap gap-x-3 gap-y-0.5 text-[12px]">
                {cited.map((m) => (
                  <span key={m}>
                    <span className="font-mono text-fg-muted">{m}</span> = <span className="tabular font-mono font-medium">{formatMetric(metrics[m]?.last)}</span>
                  </span>
                ))}
              </div>
            ) : null}
            {datasets.length ? (
              <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[12px]">
                <span className="text-fg-subtle">data</span>
                {datasets.map((d) => (
                  <EntityLink key={d.id} id={d.id} title={d.title} />
                ))}
              </div>
            ) : null}
            {!compact && l.upstream.length ? (
              <details className="mt-1.5">
                <summary className="cursor-pointer text-[12px] text-fg-muted">Upstream ({l.upstream.length})</summary>
                <ul className="mt-1 space-y-0.5">
                  {l.upstream.map((u) => (
                    <li key={`${u.id}:${u.via}`} className="flex items-center gap-1.5 text-[12px]" style={{ paddingLeft: (u.depth - 1) * 12 }}>
                      <ArrowRight className="size-3 text-fg-subtle" aria-hidden />
                      <span className="font-mono text-[10px] text-fg-subtle">{u.via}</span>
                      <TypeDot type={u.type} />
                      <EntityLink id={u.id} title={u.title || typeMeta(u.type).label} />
                    </li>
                  ))}
                </ul>
              </details>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
