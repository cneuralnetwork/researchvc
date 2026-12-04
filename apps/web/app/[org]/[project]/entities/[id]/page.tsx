"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import type { GraphEdge } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { safeDecode, typeMeta } from "@/lib/entities";
import { formatDateTime } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { AiBadge, EmptyState, EntityLink, ErrorState, JsonView, LoadingState, MathText, Mono, PageHeader, Section, StatusBadge, TypeDot, useDocumentTitle } from "@/components/common";
import { CommentsPanel } from "@/components/comments";

export default function EntityPage() {
  const params = useParams<{ id: string }>();
  const id = safeDecode(params.id);
  const { api, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "entity", id, revKey], queryFn: () => api.entity(id, rev) });
  useDocumentTitle(q.data?.title ?? id);
  if (q.isLoading) return <LoadingState rows={8} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const n = q.data;
  if (!n) return null;
  return (
    <div className="space-y-4" data-testid="entity-detail">
      <PageHeader
        title={<MathText text={n.title} />}
        meta={
          <>
            <span className="inline-flex items-center gap-1.5">
              <TypeDot type={n.type} /> {typeMeta(n.type).label}
            </span>
            <Mono>{n.id}</Mono>
            <span>v{n.version}</span>
            <StatusBadge status={n.status} />
            <span>
              {n.author} · {formatDateTime(n.created_at)}
            </span>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Section title="Recorded data">
            <div className="p-3">
              <JsonView value={n.data} />
            </div>
          </Section>
          <CommentsPanel subject={n.id} />
        </div>
        <div className="space-y-4">
          <EdgeSection title="Outgoing relationships" edges={n.out_edges} dir="out" />
          <EdgeSection title="Incoming relationships" edges={n.in_edges} dir="in" />
          <Section title="Version history">
            <ol className="divide-y divide-border text-[12px]">
              {n.history.map((h) => (
                <li key={h.version_id} className="px-3 py-1.5">
                  <span className="font-mono text-fg-subtle">v{h.version}</span> {formatDateTime(h.created_at)} {h.status ? <StatusBadge status={h.status} /> : null}
                  <div className="text-fg-muted">{h.title}</div>
                </li>
              ))}
            </ol>
          </Section>
        </div>
      </div>
    </div>
  );
}

function EdgeSection({ title, edges, dir }: { title: string; edges: GraphEdge[]; dir: "in" | "out" }) {
  return (
    <Section title={title} description={`${edges.length}`}>
      {edges.length ? (
        <ul className="divide-y divide-border">
          {edges.map((e) => (
            <li key={e.key} className="flex flex-wrap items-center gap-1.5 px-3 py-1.5 text-[13px]">
              <Badge tone="outline" className="font-mono">
                {e.type}
              </Badge>
              <EntityLink id={dir === "out" ? e.target : e.source} showType />
              {e.review_status !== "accepted" ? <StatusBadge status={e.review_status} /> : null}
              {e.origin !== "declared" || e.model ? <AiBadge model={e.model} /> : null}
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title="None" className="py-4" />
      )}
    </Section>
  );
}
