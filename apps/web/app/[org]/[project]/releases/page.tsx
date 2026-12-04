"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { GitCompare } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { formatDateTime } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { CommitLink, EmptyState, ErrorState, LoadingState, PageHeader, useDocumentTitle } from "@/components/common";

export default function ReleasesPage() {
  useDocumentTitle("Releases");
  const { api, base } = useProject();
  const router = useRouter();
  const q = useQuery({ queryKey: ["p", api.base, "releases"], queryFn: () => api.releases() });
  const [a, setA] = React.useState("");
  const [b, setB] = React.useState("");
  if (q.isLoading) return <LoadingState rows={4} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const rows = q.data ?? [];
  const effA = a || rows[rows.length - 2]?.name || "";
  const effB = b || rows[rows.length - 1]?.name || "";
  return (
    <div>
      <PageHeader
        title="Releases"
        description="Immutable snapshots of a submission or revision: the exact manuscript, runs, datasets and figures that went out."
        actions={
          rows.length > 1 ? (
            <form
              className="flex items-center gap-1.5"
              onSubmit={(e) => {
                e.preventDefault();
                router.push(`${base}/releases/compare?a=${encodeURIComponent(effA)}&b=${encodeURIComponent(effB)}`);
              }}
            >
              <label htmlFor="rel-a" className="sr-only">
                From release
              </label>
              <NativeSelect id="rel-a" className="h-7 w-44 text-xs" value={effA} onChange={(e) => setA(e.target.value)}>
                {rows.map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name}
                  </option>
                ))}
              </NativeSelect>
              <span className="text-fg-subtle">→</span>
              <label htmlFor="rel-b" className="sr-only">
                To release
              </label>
              <NativeSelect id="rel-b" className="h-7 w-44 text-xs" value={effB} onChange={(e) => setB(e.target.value)}>
                {rows.map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name}
                  </option>
                ))}
              </NativeSelect>
              <Button type="submit" size="sm" variant="primary" disabled={!effA || !effB || effA === effB} data-testid="compare-releases">
                <GitCompare /> Compare submissions
              </Button>
            </form>
          ) : null
        }
      />
      <div className="rounded-lg border border-border">
        {rows.length === 0 ? (
          <EmptyState title="No releases yet">Create one with <code className="font-mono">rvc release create &lt;name&gt;</code> and push it.</EmptyState>
        ) : (
          <Table data-testid="releases-table">
            <THead>
              <TR>
                <TH>Release</TH>
                <TH>Kind</TH>
                <TH>Commit</TH>
                <TH className="text-right">Runs</TH>
                <TH className="text-right">Datasets</TH>
                <TH className="text-right">Manuscripts</TH>
                <TH>Created</TH>
              </TR>
            </THead>
            <TBody>
              {[...rows].reverse().map((r) => (
                <TR key={r.name}>
                  <TD>
                    <Link href={`${base}/releases/${encodeURIComponent(r.name)}`} className="font-medium text-accent hover:underline">
                      {r.name}
                    </Link>
                    <div className="text-xs text-fg-muted">{r.message}</div>
                  </TD>
                  <TD>
                    <Badge tone="outline">{r.kind}</Badge>
                  </TD>
                  <TD>
                    <CommitLink oid={r.commit} />
                  </TD>
                  <TD className="tabular text-right">{r.runs}</TD>
                  <TD className="tabular text-right">{r.datasets}</TD>
                  <TD className="tabular text-right">{r.manuscripts}</TD>
                  <TD className="text-xs text-fg-subtle">
                    {formatDateTime(r.created_at)}
                    <div>{r.author}</div>
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        )}
      </div>
    </div>
  );
}
