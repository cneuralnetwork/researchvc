"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { formatDate, formatDateTime } from "@/lib/format";
import { typeMeta } from "@/lib/entities";
import { cn } from "@/lib/utils";
import { Checkbox } from "@/components/ui/input";
import { EmptyProjectNotice, EmptyState, EntityLink, ErrorState, LoadingState, PageHeader, Section, StatusBadge, useDocumentTitle } from "@/components/common";

export default function DecisionsPage() {
  useDocumentTitle("Research decisions");
  const { api, rev, revKey } = useProject();
  const decisions = useQuery({ queryKey: ["p", api.base, "entities", "decision", revKey], queryFn: () => api.entities("decision", rev) });
  const tl = useQuery({ queryKey: ["p", api.base, "timeline", revKey], queryFn: () => api.timeline(rev) });
  const [types, setTypes] = React.useState<Set<string>>(new Set(["decision", "hypothesis", "review_comment", "rebuttal", "release"]));

  if (decisions.isLoading) return <LoadingState rows={8} />;
  if (decisions.error) return <ErrorState error={decisions.error} retry={() => void decisions.refetch()} />;
  const ds = decisions.data ?? [];
  const allTypes = [...new Set((tl.data ?? []).map((t) => t.type))];
  const items = (tl.data ?? []).filter((t) => types.has(t.type));
  // group by day
  const days = new Map<string, typeof items>();
  for (const it of items) {
    const k = formatDate(it.at);
    days.set(k, [...(days.get(k) ?? []), it]);
  }

  return (
    <div>
      <PageHeader title="Research decisions" description="Why the research changed direction: decisions with their context and rationale, and the intellectual timeline around them." />
      {ds.length === 0 && !tl.data?.length ? (
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-5">
          <Section title="Decisions" description={`${ds.length} recorded`} className="xl:col-span-2">
            {ds.length ? (
              <ul className="divide-y divide-border" data-testid="decision-list">
                {ds.map((d) => (
                  <li key={d.id} className="px-3 py-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <EntityLink id={d.id} title={d.title} className="font-medium" />
                      <StatusBadge status={d.status} />
                    </div>
                    {d.data.context ? (
                      <p className="mt-1 text-[13px]">
                        <span className="text-fg-subtle">Context: </span>
                        {String(d.data.context)}
                      </p>
                    ) : null}
                    {d.data.rationale ? (
                      <p className="text-[13px]">
                        <span className="text-fg-subtle">Rationale: </span>
                        {String(d.data.rationale)}
                      </p>
                    ) : null}
                    {Array.isArray(d.data.alternatives) && d.data.alternatives.length ? (
                      <p className="text-[12px] text-fg-muted">Alternatives considered: {(d.data.alternatives as unknown[]).map(String).join("; ")}</p>
                    ) : null}
                    <p className="mt-0.5 text-xs text-fg-subtle">
                      {formatDateTime(String(d.data.decided_at ?? d.created_at))} · {d.author}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No decisions recorded">Record one with <code className="font-mono">rvc decision add</code>.</EmptyState>
            )}
          </Section>
          <Section
            title="Intellectual timeline"
            className="xl:col-span-3"
            actions={
              <div className="flex flex-wrap gap-2">
                {allTypes.map((t) => (
                  <Checkbox
                    key={t}
                    className="text-xs"
                    label={typeMeta(t).plural}
                    checked={types.has(t)}
                    onChange={() =>
                      setTypes((s) => {
                        const n = new Set(s);
                        if (n.has(t)) n.delete(t);
                        else n.add(t);
                        return n;
                      })
                    }
                  />
                ))}
              </div>
            }
          >
            {tl.isLoading ? <LoadingState rows={6} /> : null}
            {tl.error ? <ErrorState error={tl.error} /> : null}
            <div className="p-3" data-testid="timeline">
              {[...days.entries()].map(([day, list]) => (
                <div key={day} className="mb-3">
                  <h3 className="mb-1 text-xs font-medium text-fg-subtle">{day}</h3>
                  <ol className="relative ml-1.5 border-l border-border">
                    {list.map((it, i) => (
                      <li key={`${it.entity}:${it.version}:${i}`} className="relative pb-2 pl-4">
                        <span
                          className={cn("absolute top-1.5 -left-[4.5px] size-2 rounded-full", it.type === "decision" && "ring-2 ring-accent/30")}
                          style={{ background: typeMeta(it.type).color }}
                          aria-hidden
                        />
                        <div className="flex flex-wrap items-center gap-1.5 text-[13px]">
                          <span className="text-[11px] text-fg-subtle">{typeMeta(it.type).label}</span>
                          <EntityLink id={it.entity} title={it.title} className="max-w-full" />
                          {it.version > 1 ? <span className="font-mono text-[11px] text-fg-subtle">v{it.version}</span> : null}
                          {it.status ? <StatusBadge status={it.status} /> : null}
                        </div>
                      </li>
                    ))}
                  </ol>
                </div>
              ))}
              {tl.data && !items.length ? <EmptyState title="Nothing on the timeline for these types" /> : null}
            </div>
          </Section>
        </div>
      )}
    </div>
  );
}
