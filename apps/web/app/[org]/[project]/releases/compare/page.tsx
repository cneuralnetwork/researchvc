"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { revisionReportMarkdown } from "@/lib/report";
import { formatDate } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CommitLink, EmptyState, EntityLink, ErrorState, LoadingState, PageHeader, Section, StatusBadge, useDocumentTitle } from "@/components/common";
import { SemanticDiffView } from "@/components/semantic-diff";

export default function ReleaseComparePage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <ReleaseCompare />
    </React.Suspense>
  );
}

function ReleaseCompare() {
  useDocumentTitle("Submission comparison");
  const sp = useSearchParams();
  const a = sp.get("a") ?? "";
  const b = sp.get("b") ?? "";
  const { api, org, project } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "release-compare", a, b], queryFn: () => api.releaseCompare(a, b), enabled: !!a && !!b });

  const download = () => {
    if (!q.data) return;
    const md = revisionReportMarkdown(q.data, `${org}/${project}`);
    const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const el = document.createElement("a");
    el.href = url;
    el.download = `revision-report-${a}-to-${b}.md`;
    el.click();
    URL.revokeObjectURL(url);
  };

  if (!a || !b) return <EmptyState title="Choose two releases on the Releases page" />;
  if (q.isLoading) return <LoadingState rows={10} label="Comparing submissions…" />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const d = q.data;
  if (!d) return null;
  const addressed = d.reviews.filter((r) => r.responses.some(Boolean)).length;

  return (
    <div className="space-y-4" data-testid="release-compare">
      <PageHeader
        title={
          <>
            {d.from.name} → {d.to.name}
          </>
        }
        description="Submission comparison: what changed between the two releases and how each reviewer comment was answered."
        meta={
          <>
            <span>
              {d.from.kind} {formatDate(d.from.created_at)} <CommitLink oid={d.from.commit} />
            </span>
            <span>→</span>
            <span>
              {d.to.kind} {formatDate(d.to.created_at)} <CommitLink oid={d.to.commit} />
            </span>
          </>
        }
        actions={
          <Button size="sm" variant="primary" onClick={download} data-testid="download-report">
            <Download /> Download revision report (Markdown)
          </Button>
        }
      />
      <Section title="Reviewer comments and responses" description={`${addressed} of ${d.reviews.length} comments have a recorded response`}>
        {d.reviews.length ? (
          <ul className="divide-y divide-border">
            {d.reviews.map((r) => (
              <li key={r.id} className="px-3 py-2.5">
                <div className="flex flex-wrap items-center gap-2 text-xs text-fg-subtle">
                  <span className="font-medium text-fg">{r.reviewer ?? "Reviewer"}</span>
                  {r.section ? <span>section {r.section}</span> : null}
                  <StatusBadge status={r.status} />
                  <EntityLink id={r.id} title={r.id} mono className="ml-auto text-[11px]" />
                </div>
                <blockquote className="mt-1 border-l-2 border-border-strong pl-3 text-[13px]">{r.text}</blockquote>
                {r.responses.filter(Boolean).length ? (
                  r.responses.filter(Boolean).map((x, i) => (
                    <p key={i} className="mt-1.5 ml-3 rounded-md bg-subtle px-2.5 py-1.5 text-[13px]">
                      <Badge tone="success" className="mr-1.5">
                        response
                      </Badge>
                      {x}
                    </p>
                  ))
                ) : (
                  <p className="mt-1.5 ml-3 text-xs text-warning">No response recorded</p>
                )}
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title="No reviewer comments recorded" />
        )}
      </Section>
      <SemanticDiffView diff={d.semantic} />
    </div>
  );
}
