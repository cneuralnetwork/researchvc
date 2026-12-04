"use client";

import * as React from "react";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { formatDate, formatDelta, formatValue, shortHash } from "@/lib/format";
import { safeDecode } from "@/lib/entities";
import type { OldNew } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { NativeSelect } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyState, EntityLink, ErrorState, KeyValue, LoadingState, Mono, PageHeader, Section, Stat, useDocumentTitle } from "@/components/common";

export default function DatasetPage() {
  const params = useParams<{ id: string }>();
  const id = safeDecode(params.id);
  const { api, rev, revKey } = useProject();
  const [a, setA] = React.useState<string | undefined>();
  const [b, setB] = React.useState<string | undefined>();
  const ent = useQuery({ queryKey: ["p", api.base, "entity", id, revKey], queryFn: () => api.entity(id, rev) });
  const diff = useQuery({ queryKey: ["p", api.base, "dataset-diff", id, a, b], queryFn: () => api.datasetDiff(id, a, b) });
  useDocumentTitle(ent.data ? `Dataset ${ent.data.title}` : "Dataset");

  if (ent.isLoading) return <LoadingState rows={10} />;
  if (ent.error) return <ErrorState error={ent.error} retry={() => void ent.refetch()} />;
  const n = ent.data;
  if (!n) return null;
  const d = n.data;
  const users = n.in_edges.filter((e) => e.type === "USES");
  const dd = diff.data?.diff;
  const versions = diff.data?.versions ?? [];

  return (
    <div className="space-y-4" data-testid="dataset-detail">
      <PageHeader
        title={String(d.name ?? n.title)}
        meta={
          <>
            <Mono>{n.id}</Mono>
            <span>current {String(d.version_label ?? `v${n.version}`)}</span>
            <span>{n.history.length} versions</span>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <Section title="Details">
          <div className="p-3">
            <KeyValue
              items={[
                ["Records", formatValue(d.records)],
                ["Splits", d.splits ? Object.entries(d.splits as Record<string, number>).map(([k, v]) => `${k}: ${v}`).join(", ") : "—"],
                ["Kind", formatValue(d.kind)],
                ["Source", formatValue(d.source)],
                ["License", formatValue(d.license)],
                ["Schema", d.schema ? Object.entries(d.schema as Record<string, string[]>).map(([k, v]) => `${k}: ${v.join("|")}`).join(", ") : "—"],
              ]}
            />
          </div>
        </Section>
        <Section title="Versions" className="lg:col-span-2">
          <Table>
            <THead>
              <TR>
                <TH>Label</TH>
                <TH>Version id</TH>
                <TH className="text-right">Records</TH>
                <TH>Recorded</TH>
              </TR>
            </THead>
            <TBody>
              {versions.map((v, i) => (
                <TR key={v.version_id}>
                  <TD className="font-mono text-[12px]">
                    {v.label ?? "—"} {i === 0 ? <Badge tone="success">current</Badge> : null}
                  </TD>
                  <TD className="font-mono text-[12px] text-fg-muted">{shortHash(v.version_id, 12)}</TD>
                  <TD className="tabular text-right">{v.records ?? "—"}</TD>
                  <TD className="text-xs text-fg-subtle">{formatDate(v.created_at)}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </Section>
      </div>

      <Section
        title="Version diff"
        description="Semantic comparison of two dataset versions (records by key, schema, labels, splits)."
        actions={
          versions.length > 1 ? (
            <div className="flex items-center gap-1.5 text-xs">
              <label htmlFor="ds-a" className="sr-only">
                From version
              </label>
              <NativeSelect id="ds-a" className="h-7 w-24 text-xs" value={a ?? versions[1]?.label ?? ""} onChange={(e) => setA(e.target.value)}>
                {versions.map((v) => (
                  <option key={v.version_id} value={v.label ?? v.version_id}>
                    {v.label ?? shortHash(v.version_id)}
                  </option>
                ))}
              </NativeSelect>
              →
              <label htmlFor="ds-b" className="sr-only">
                To version
              </label>
              <NativeSelect id="ds-b" className="h-7 w-24 text-xs" value={b ?? versions[0]?.label ?? ""} onChange={(e) => setB(e.target.value)}>
                {versions.map((v) => (
                  <option key={v.version_id} value={v.label ?? v.version_id}>
                    {v.label ?? shortHash(v.version_id)}
                  </option>
                ))}
              </NativeSelect>
            </div>
          ) : null
        }
      >
        {diff.isLoading ? <LoadingState rows={6} /> : null}
        {diff.error ? <ErrorState error={diff.error} /> : null}
        {dd ? (
          versions.length < 2 ? (
            <EmptyState title="Only one version recorded" />
          ) : (
            <div className="space-y-4 p-3" data-testid="dataset-diff">
              <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
                <Stat label="Records" value={`${dd.records?.old ?? "—"} → ${dd.records?.new ?? "—"}`} hint={formatDelta(dd.records?.delta ?? null)} />
                <Stat label="Added" value={dd.by_key?.added ?? "—"} tone="success" hint={dd.by_key ? `by ${dd.by_key.key}` : undefined} />
                <Stat label="Removed" value={dd.by_key?.removed ?? "—"} tone={dd.by_key?.removed ? "danger" : undefined} />
                <Stat label="Modified" value={dd.by_key?.modified ?? "—"} tone={dd.by_key?.modified ? "warning" : undefined} />
                <Stat label="Duplicates" value={`${dd.duplicates?.old ?? "—"} → ${dd.duplicates?.new ?? "—"}`} />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <OldNewTable title="Label distribution" rows={dd.label_distribution ?? {}} />
                <OldNewTable title="Splits" rows={dd.splits ?? {}} />
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <div>
                  <h3 className="mb-1 text-xs font-medium text-fg-subtle">Schema changes</h3>
                  {dd.schema && (dd.schema.added_fields.length || dd.schema.removed_fields.length || Object.keys(dd.schema.type_changes).length) ? (
                    <ul className="space-y-0.5 font-mono text-[12px]">
                      {dd.schema.added_fields.map((f) => (
                        <li key={`a${f}`} className="text-success">
                          + {f}
                        </li>
                      ))}
                      {dd.schema.removed_fields.map((f) => (
                        <li key={`r${f}`} className="text-danger">
                          − {f}
                        </li>
                      ))}
                      {Object.entries(dd.schema.type_changes).map(([k, v]) => (
                        <li key={`t${k}`}>
                          ~ {k}: {formatValue(v)}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-[13px] text-fg-subtle">No schema changes.</p>
                  )}
                </div>
                <div>
                  <h3 className="mb-1 text-xs font-medium text-fg-subtle">Sample record keys</h3>
                  <SampleKeys label="added" keys={dd.by_key?.sample_added} tone="text-success" />
                  <SampleKeys label="removed" keys={dd.by_key?.sample_removed} tone="text-danger" />
                  <SampleKeys label="modified" keys={dd.by_key?.sample_modified} tone="text-warning" />
                </div>
              </div>
              {dd.files ? (
                <div>
                  <h3 className="mb-1 text-xs font-medium text-fg-subtle">Files</h3>
                  <ul className="font-mono text-[12px]">
                    {dd.files.added.map((f) => <li key={`a${f}`} className="text-success">A {f}</li>)}
                    {dd.files.modified.map((f) => <li key={`m${f}`} className="text-warning">M {f}</li>)}
                    {dd.files.removed.map((f) => <li key={`r${f}`} className="text-danger">D {f}</li>)}
                  </ul>
                </div>
              ) : null}
            </div>
          )
        ) : null}
      </Section>

      <Section title="Runs using this dataset" description={`${users.length} runs`}>
        {users.length ? (
          <Table>
            <THead>
              <TR>
                <TH>Run</TH>
                <TH>Version used</TH>
                <TH>Status</TH>
              </TR>
            </THead>
            <TBody>
              {users.map((e) => {
                const current = e.target_version === n.version_id;
                const label = n.history.find((h) => h.version_id === e.target_version);
                return (
                  <TR key={e.key}>
                    <TD>
                      <EntityLink id={e.source} mono />
                    </TD>
                    <TD className="font-mono text-[12px]">{label ? `v${label.version}` : shortHash(e.target_version ?? "", 10)}</TD>
                    <TD>{current ? <Badge tone="success">current</Badge> : <Badge tone="stale">previous version</Badge>}</TD>
                  </TR>
                );
              })}
            </TBody>
          </Table>
        ) : (
          <EmptyState title="No runs use this dataset" />
        )}
      </Section>
    </div>
  );
}

function OldNewTable({ title, rows }: { title: string; rows: Record<string, OldNew> }) {
  const entries = Object.entries(rows);
  const max = Math.max(1, ...entries.flatMap(([, v]) => [v.old ?? 0, v.new ?? 0]));
  return (
    <div>
      <h3 className="mb-1 text-xs font-medium text-fg-subtle">{title}</h3>
      {entries.length ? (
        <table className="w-full text-[12px]">
          <thead>
            <tr className="text-left text-fg-subtle">
              <th className="py-1 font-medium">Value</th>
              <th className="py-1 text-right font-medium">Old</th>
              <th className="py-1 text-right font-medium">New</th>
              <th className="py-1 text-right font-medium">Δ</th>
              <th className="w-1/3 py-1 font-medium">
                <span className="sr-only">Bar</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {entries.map(([k, v]) => {
              const delta = (v.new ?? 0) - (v.old ?? 0);
              return (
                <tr key={k} className="border-t border-border">
                  <td className="py-1 font-mono">{k}</td>
                  <td className="tabular py-1 text-right">{v.old ?? "—"}</td>
                  <td className="tabular py-1 text-right">{v.new ?? "—"}</td>
                  <td className={cn("tabular py-1 text-right", delta > 0 ? "text-success" : delta < 0 ? "text-danger" : "text-fg-subtle")}>{formatDelta(delta)}</td>
                  <td className="py-1 pl-2">
                    <div className="h-1.5 rounded bg-muted" aria-hidden>
                      <div className="h-1.5 rounded bg-fg-subtle/40" style={{ width: `${((v.old ?? 0) / max) * 100}%` }} />
                    </div>
                    <div className="mt-0.5 h-1.5 rounded bg-muted" aria-hidden>
                      <div className="h-1.5 rounded bg-accent" style={{ width: `${((v.new ?? 0) / max) * 100}%` }} />
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      ) : (
        <p className="text-[13px] text-fg-subtle">No changes.</p>
      )}
    </div>
  );
}

function SampleKeys({ label, keys, tone }: { label: string; keys?: string[]; tone: string }) {
  if (!keys?.length) return null;
  return (
    <p className="text-[12px]">
      <span className="text-fg-subtle">{label}: </span>
      <span className={cn("font-mono", tone)}>
        {keys.slice(0, 12).join(", ")}
        {keys.length > 12 ? ` … (+${keys.length - 12})` : ""}
      </span>
    </p>
  );
}
