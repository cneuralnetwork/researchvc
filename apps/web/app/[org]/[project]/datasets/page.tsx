"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { entityHref } from "@/lib/entities";
import { pluralize } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyProjectNotice, ErrorState, LoadingState, PageHeader, useDocumentTitle } from "@/components/common";

export default function DatasetsPage() {
  useDocumentTitle("Datasets");
  const { api, base, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "datasets", revKey], queryFn: () => api.datasets(rev) });
  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const rows = q.data ?? [];
  return (
    <div>
      <PageHeader title="Datasets" description="Versioned datasets with record counts, splits and which runs depend on which version." />
      {rows.length === 0 ? (
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      ) : (
        <div className="rounded-lg border border-border">
          <Table data-testid="datasets-table">
            <THead>
              <TR>
                <TH>Dataset</TH>
                <TH>Current version</TH>
                <TH className="text-right">Records</TH>
                <TH>Splits</TH>
                <TH className="text-right">Versions</TH>
                <TH>Used by</TH>
                <TH>License</TH>
              </TR>
            </THead>
            <TBody>
              {rows.map((d) => (
                <TR key={d.id}>
                  <TD>
                    <Link href={entityHref(base, d.id)} className="font-medium text-accent hover:underline">
                      {d.name ?? d.id}
                    </Link>
                    <div className="text-xs text-fg-subtle">
                      {d.kind ?? ""} {d.source ? `· ${d.source}` : ""}
                    </div>
                  </TD>
                  <TD className="font-mono text-[12px]">{d.version_label ?? "—"}</TD>
                  <TD className="tabular text-right">{d.records?.toLocaleString() ?? "—"}</TD>
                  <TD className="text-xs text-fg-muted">
                    {d.splits ? Object.entries(d.splits).map(([k, v]) => `${k} ${v}`).join(" · ") : "—"}
                  </TD>
                  <TD className="tabular text-right">{d.versions}</TD>
                  <TD>
                    <div className="text-[13px]">{pluralize(d.used_by, "run")}</div>
                    {d.used_by_previous_version ? (
                      <Badge tone="stale" className="mt-0.5" data-testid="previous-version-warning">
                        <AlertTriangle className="size-3" aria-hidden />
                        {d.used_by_previous_version} {d.used_by_previous_version === 1 ? "run uses" : "runs use"} a previous version
                      </Badge>
                    ) : null}
                  </TD>
                  <TD className="text-xs text-fg-muted">{d.license ?? "—"}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </div>
      )}
    </div>
  );
}
