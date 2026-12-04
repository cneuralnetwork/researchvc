"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { entityHref, fileHref } from "@/lib/entities";
import { Badge } from "@/components/ui/badge";
import { Checkbox, NativeSelect } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { AiBadge, EmptyProjectNotice, EmptyState, ErrorState, LoadingState, MathText, PageHeader, StatusBadge, useDocumentTitle } from "@/components/common";

export default function ClaimsPage() {
  useDocumentTitle("Claims & evidence");
  const { api, base, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "claims", revKey], queryFn: () => api.claims(rev) });
  const [category, setCategory] = React.useState("");
  const [evidence, setEvidence] = React.useState("");
  const [flaggedOnly, setFlaggedOnly] = React.useState(false);
  const [staleOnly, setStaleOnly] = React.useState(false);

  if (q.isLoading) return <LoadingState rows={8} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const rows = q.data ?? [];
  const categories = [...new Set(rows.map((r) => r.category).filter(Boolean))] as string[];
  const filtered = rows.filter(
    (r) =>
      (!category || r.category === category) &&
      (!evidence || r.evidence_status === evidence) &&
      (!flaggedOnly || r.findings.length > 0) &&
      (!staleOnly || r.stale_evidence || r.findings.includes("stale_metric")),
  );

  return (
    <div>
      <PageHeader
        title="Claims & evidence"
        description="Every claim made in the manuscript, the evidence linked to it, and whether that evidence is still current."
        meta={
          <span>
            {rows.length} claims · {rows.filter((r) => r.evidence_status === "none").length} without evidence · {rows.filter((r) => r.findings.length).length} flagged by audit
          </span>
        }
      />
      {rows.length === 0 ? (
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      ) : (
        <>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <NativeSelect className="h-7 w-40 text-xs" value={category} onChange={(e) => setCategory(e.target.value)} aria-label="Filter by category">
              <option value="">All categories</option>
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </NativeSelect>
            <NativeSelect className="h-7 w-44 text-xs" value={evidence} onChange={(e) => setEvidence(e.target.value)} aria-label="Filter by evidence status">
              <option value="">Any evidence status</option>
              <option value="supported">supported</option>
              <option value="contradicted">contradicted</option>
              <option value="none">no evidence</option>
            </NativeSelect>
            <Checkbox label="Flagged by audit" checked={flaggedOnly} onChange={(e) => setFlaggedOnly(e.target.checked)} />
            <Checkbox label="Stale evidence" checked={staleOnly} onChange={(e) => setStaleOnly(e.target.checked)} />
          </div>
          <div className="rounded-lg border border-border">
            <Table data-testid="claims-table">
              <THead>
                <TR>
                  <TH>Claim</TH>
                  <TH>Category</TH>
                  <TH>Evidence</TH>
                  <TH>Source</TH>
                  <TH>Audit</TH>
                </TR>
              </THead>
              <TBody>
                {filtered.map((c) => (
                  <TR key={c.id} data-testid="claim-row">
                    <TD className="max-w-xl">
                      <Link href={entityHref(base, c.id)} className="hover:text-accent hover:underline">
                        <MathText text={c.text} />
                      </Link>
                      <div className="mt-0.5 flex items-center gap-1.5">
                        <span className="font-mono text-[11px] text-fg-subtle">{c.id}</span>
                        {c.origin && c.origin !== "declared" ? <AiBadge model={c.origin} /> : null}
                      </div>
                    </TD>
                    <TD>{c.category ? <Badge tone="outline">{c.category}</Badge> : "—"}</TD>
                    <TD>
                      <div className="flex flex-wrap items-center gap-1">
                        <StatusBadge status={c.evidence_status === "none" ? "no evidence" : c.evidence_status} />
                        <span className="text-xs text-fg-subtle">{c.evidence_count}</span>
                        {c.proposed_evidence ? <Badge tone="ai">{c.proposed_evidence} proposed</Badge> : null}
                        {c.stale_evidence ? <Badge tone="stale">stale</Badge> : null}
                      </div>
                    </TD>
                    <TD>
                      {c.source?.path ? (
                        <Link href={fileHref(base, c.source.path, c.source.line)} className="font-mono text-[12px] text-accent hover:underline">
                          {c.source.path.split("/").pop()}:{c.source.line}
                        </Link>
                      ) : (
                        "—"
                      )}
                    </TD>
                    <TD>
                      <div className="flex flex-wrap gap-1">
                        {c.findings.map((f, i) => (
                          <Badge key={`${f}${i}`} tone={f === "stale_metric" ? "stale" : "warning"} className="font-mono">
                            {f}
                          </Badge>
                        ))}
                      </div>
                    </TD>
                  </TR>
                ))}
              </TBody>
            </Table>
            {filtered.length === 0 ? <EmptyState title="No claims match these filters" /> : null}
          </div>
        </>
      )}
    </div>
  );
}
