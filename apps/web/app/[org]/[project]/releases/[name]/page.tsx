"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Eye } from "lucide-react";
import type { ReleaseEntityRef } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { safeDecode } from "@/lib/entities";
import { formatDateTime, shortHash } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CommitLink, EmptyState, EntityLink, ErrorState, JsonView, LoadingState, Mono, PageHeader, Section, useDocumentTitle } from "@/components/common";

export default function ReleasePage() {
  const params = useParams<{ name: string }>();
  const name = safeDecode(params.name);
  const { api, base, setRev } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "release", name], queryFn: () => api.release(name) });
  useDocumentTitle(`Release ${name}`);
  if (q.isLoading) return <LoadingState rows={8} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const r = q.data;
  if (!r) return null;
  const groups: [string, ReleaseEntityRef[]][] = [
    ["Manuscripts", r.manuscripts ?? []],
    ["Runs", r.runs ?? []],
    ["Datasets", r.datasets ?? []],
    ["Figures", r.figures ?? []],
    ["Tables", r.tables ?? []],
  ];
  return (
    <div className="space-y-4" data-testid="release-detail">
      <PageHeader
        title={r.name}
        description={r.message}
        meta={
          <>
            <Badge tone="outline">{r.kind}</Badge>
            <span>
              commit <CommitLink oid={r.commit} />
            </span>
            <span>
              {r.author?.name} · {formatDateTime(r.created_at)}
            </span>
            <Mono>{shortHash(r.id, 12)}</Mono>
          </>
        }
        actions={
          <>
            <Button size="sm" onClick={() => setRev(r.commit)}>
              <Eye /> Browse project at this release
            </Button>
            <Button size="sm" asChild>
              <Link href={`${base}/releases`}>All releases</Link>
            </Button>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-2">
        {groups.map(([title, items]) => (
          <Section key={title} title={title} description={`${items.length} pinned`}>
            {items.length ? (
              <ul className="divide-y divide-border">
                {items.map((it) => (
                  <li key={it.entity} className="flex items-center gap-2 px-3 py-1.5 text-[13px]">
                    <EntityLink id={it.entity} title={it.title ?? it.entity} showType />
                    {it.version ? <Mono className="ml-auto text-[11px]">@{shortHash(it.version, 8)}</Mono> : null}
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title={`No ${title.toLowerCase()}`} className="py-4" />
            )}
          </Section>
        ))}
        {r.reproducibility ? (
          <Section title="Reproducibility summary">
            <div className="p-3">
              <JsonView value={r.reproducibility} />
            </div>
          </Section>
        ) : null}
      </div>
    </div>
  );
}
