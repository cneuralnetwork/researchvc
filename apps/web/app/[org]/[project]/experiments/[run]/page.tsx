"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2 } from "lucide-react";
import type { EntityDetail } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatBytes, formatDateTime, formatDuration, formatMetric, formatValue, shortHash } from "@/lib/format";
import { safeDecode } from "@/lib/entities";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import {
  CodeBlock,
  EmptyState,
  EntityLink,
  ErrorState,
  JsonView,
  KeyValue,
  LoadingState,
  Mono,
  PageHeader,
  Section,
  StatusBadge,
  useDocumentTitle,
} from "@/components/common";
import { Skeleton } from "@/components/ui/skeleton";
import { CommentsPanel } from "@/components/comments";

const MetricChart = dynamic(() => import("@/components/metric-chart"), {
  ssr: false,
  loading: () => <Skeleton className="h-56 w-full" />,
});

export default function RunPage() {
  const params = useParams<{ run: string }>();
  const id = safeDecode(params.run);
  const { api, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "entity", id, revKey], queryFn: () => api.entity(id, rev) });
  const metrics = useQuery({ queryKey: ["p", api.base, "run-metrics", id, revKey], queryFn: () => api.runMetrics(id, rev) });
  useDocumentTitle(q.data ? `Run ${q.data.title}` : "Run");

  if (q.isLoading) return <LoadingState rows={12} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const n = q.data;
  if (!n) return null;
  const d = n.data as Record<string, unknown>;
  const rep = n.reproducibility;
  const resources = (d.resources ?? {}) as Record<string, number>;
  const git = (d.git ?? {}) as Record<string, unknown>;
  const series = metrics.data?.series ?? {};
  const curves = Object.entries(series).filter(([, pts]) => pts.length > 1);
  const lastMetrics = (d.metrics ?? {}) as Record<string, { last?: number; min?: number; max?: number; count?: number; last_step?: number }>;
  const outputs = (d.outputs ?? []) as { path: string; size?: number; blob?: string }[];
  const limitations = [...((d.limitations as string[]) ?? []), ...(rep?.limitations ?? [])];
  const hypotheses = n.out_edges.filter((e) => ["TESTS", "SUPPORTS", "CONTRADICTS"].includes(e.type) && e.target.startsWith("hypothesis:"));
  const staleData = rep?.data.filter((x) => !x.is_current) ?? [];

  return (
    <div data-testid="run-detail">
      <PageHeader
        title={
          <span className="flex items-center gap-2">
            {String(d.name ?? n.title)} <StatusBadge status={n.status} />
          </span>
        }
        meta={
          <>
            <Mono>{n.id}</Mono>
            {d.group ? <span>group {String(d.group)}</span> : null}
            <span>started {formatDateTime(d.started_at as string)}</span>
            <span>wall {formatDuration(resources.wall_seconds)}</span>
            {git.commit ? (
              <span>
                code <Mono>{shortHash(String(git.commit), 10)}</Mono>
                {git.dirty ? <Badge tone="warning" className="ml-1">dirty</Badge> : null}
              </span>
            ) : null}
          </>
        }
      />
      {staleData.length ? (
        <div role="note" className="mb-4 flex items-start gap-2 rounded-md border border-stale/30 bg-stale-soft px-3 py-2 text-[13px] text-stale">
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          This run used a previous version of {staleData.map((x) => `${x.name} (${x.used_version} → current ${x.current_version})`).join(", ")}.
        </div>
      ) : null}
      {d.error ? <CodeBlock className="mb-4" text={`error: ${formatValue(d.error)}`} /> : null}

      <Tabs defaultValue="overview">
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="config">Config</TabsTrigger>
          <TabsTrigger value="logs">Logs</TabsTrigger>
          <TabsTrigger value="repro">Reproducibility</TabsTrigger>
          <TabsTrigger value="discussion">Discussion ({n.comments.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="overview" className="space-y-4">
          <div className="grid gap-4 xl:grid-cols-3">
            <Section title="Metrics" className="xl:col-span-1">
              {Object.keys(lastMetrics).length ? (
                <Table>
                  <THead>
                    <TR>
                      <TH>Metric</TH>
                      <TH className="text-right">Last</TH>
                      <TH className="text-right">Min</TH>
                      <TH className="text-right">Max</TH>
                      <TH className="text-right">n</TH>
                    </TR>
                  </THead>
                  <TBody>
                    {Object.entries(lastMetrics).map(([k, v]) => (
                      <TR key={k}>
                        <TD className="font-mono text-[12px]">{k}</TD>
                        <TD className="tabular text-right font-mono text-[12px] font-medium">{formatMetric(v.last)}</TD>
                        <TD className="tabular text-right font-mono text-[12px] text-fg-muted">{formatMetric(v.min)}</TD>
                        <TD className="tabular text-right font-mono text-[12px] text-fg-muted">{formatMetric(v.max)}</TD>
                        <TD className="tabular text-right text-fg-subtle">{v.count ?? "—"}</TD>
                      </TR>
                    ))}
                  </TBody>
                </Table>
              ) : (
                <EmptyState title="No metrics recorded" />
              )}
            </Section>
            <Section title="Metric curves" className="xl:col-span-2" description="Series with more than one logged step.">
              <div className="grid gap-3 p-3 md:grid-cols-2" data-testid="metric-curves">
                {metrics.isLoading ? <Skeleton className="h-56 w-full" /> : null}
                {metrics.error ? <ErrorState error={metrics.error} /> : null}
                {curves.map(([name, pts]) => (
                  <MetricChart key={name} name={name} points={pts} />
                ))}
                {metrics.data && !curves.length ? <EmptyState title="Only final values were logged" className="md:col-span-2" /> : null}
              </div>
            </Section>
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Section title="Datasets used">
              {rep?.data.length ? (
                <ul className="divide-y divide-border">
                  {rep.data.map((x) => (
                    <li key={x.dataset} className="flex items-center gap-2 px-3 py-1.5">
                      <EntityLink id={x.dataset} title={x.name} />
                      <Mono>{x.used_version}</Mono>
                      {x.is_current ? (
                        <Badge tone="success">current</Badge>
                      ) : (
                        <Badge tone="stale" title={`current version is ${x.current_version}`}>
                          not current ({x.current_version} is latest)
                        </Badge>
                      )}
                      {!x.bytes_available ? <Badge tone="warning">bytes unavailable</Badge> : null}
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="No dataset usage recorded" />
              )}
            </Section>
            <Section title="Outputs">
              {outputs.length ? (
                <ul className="divide-y divide-border">
                  {outputs.map((o) => (
                    <li key={o.path} className="flex items-center gap-2 px-3 py-1.5 text-[12px]">
                      <span className="font-mono">{o.path}</span>
                      <span className="ml-auto text-fg-subtle">{formatBytes(o.size)}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="No outputs recorded" />
              )}
            </Section>
            <Section title="Associated claims" description="Claims this run supports or contradicts.">
              {n.claims?.length ? (
                <ul className="divide-y divide-border">
                  {n.claims.map((c) => (
                    <li key={c} className="px-3 py-1.5">
                      <EntityLink id={c} showType />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="Not cited as evidence" />
              )}
            </Section>
            <Section title="Hypotheses">
              {hypotheses.length ? (
                <ul className="divide-y divide-border">
                  {hypotheses.map((e) => (
                    <li key={e.key} className="flex items-center gap-2 px-3 py-1.5">
                      <Badge tone="outline" className="font-mono">
                        {e.type}
                      </Badge>
                      <EntityLink id={e.target} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="No linked hypotheses" />
              )}
            </Section>
          </div>
          <Section title="Limitations">
            {limitations.length ? (
              <ul className="list-disc space-y-1 py-2 pr-3 pl-8 text-[13px]">
                {limitations.map((l, i) => (
                  <li key={i}>{l}</li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No limitations recorded" />
            )}
          </Section>
        </TabsContent>

        <TabsContent value="config" className="space-y-4">
          <Section title="Configuration">
            <div className="p-3">{d.config ? <JsonView value={d.config} /> : <EmptyState title="No configuration recorded" />}</div>
          </Section>
          <Section title="Command">
            <div className="p-3">
              {Array.isArray(d.command) ? <CodeBlock text={(d.command as string[]).join(" ")} /> : <EmptyState title="No command recorded" />}
              <KeyValue className="mt-3" items={[["Working dir", String(d.cwd ?? "—")], ["Exit code", formatValue(d.exit_code)], ["Seeds", formatValue(d.seeds)]]} />
            </div>
          </Section>
        </TabsContent>

        <TabsContent value="logs" className="space-y-4">
          <LogBlob run={n} field="stdout_blob" label="stdout" />
          <LogBlob run={n} field="stderr_blob" label="stderr" />
        </TabsContent>

        <TabsContent value="repro">
          {rep ? (
            <div className="space-y-4" data-testid="repro-report">
              <div className="flex flex-wrap items-center gap-2 rounded-md border border-border px-3 py-2 text-[13px]">
                {rep.reproducible_in_principle ? (
                  <CheckCircle2 className="size-4 text-success" aria-hidden />
                ) : (
                  <AlertTriangle className="size-4 text-warning" aria-hidden />
                )}
                <span className="font-medium">{rep.reproducible_in_principle ? "Reproducible in principle" : "Not reproducible as recorded"}</span>
                <span className="text-fg-muted">· exact reproducibility: {rep.exact_reproducibility}</span>
              </div>
              {rep.blockers.length ? (
                <Section title="Blockers">
                  <ul className="list-disc space-y-1 py-2 pr-3 pl-8 text-[13px] text-danger">
                    {rep.blockers.map((b, i) => (
                      <li key={i}>{b}</li>
                    ))}
                  </ul>
                </Section>
              ) : null}
              <div className="grid gap-4 lg:grid-cols-2">
                <Section title="Code and command">
                  <div className="p-3">
                    <KeyValue
                      items={[
                        ["Git commit", <Mono key="g">{rep.code.git_commit ?? "—"}</Mono>],
                        ["Dirty worktree", formatValue(rep.code.git_dirty)],
                        ["Uncommitted diff recorded", formatValue(rep.code.uncommitted_diff_recorded)],
                        ["Remote", rep.code.remote ?? "—"],
                        ["Command", <Mono key="c">{(rep.original_command ?? []).join(" ") || "—"}</Mono>],
                      ]}
                    />
                  </div>
                </Section>
                <Section title="Dependencies and environment">
                  <div className="p-3">
                    <KeyValue
                      items={[
                        ["Python", rep.dependencies.python ?? "not recorded"],
                        ["Packages recorded", rep.dependencies.packages_recorded],
                        ["Lockfiles", rep.dependencies.lockfiles.map((l) => l.path).join(", ") || "—"],
                        ["Seeds", formatValue(rep.seeds)],
                        ["Missing artifacts", rep.missing_artifacts.length ? rep.missing_artifacts.join(", ") : "none"],
                        ["Known nondeterminism", rep.known_nondeterminism.length ? rep.known_nondeterminism.join(", ") : "none recorded"],
                      ]}
                    />
                    <details className="mt-3">
                      <summary className="cursor-pointer text-xs text-fg-muted">Hardware and environment</summary>
                      <div className="mt-2">
                        <JsonView value={rep.environment} />
                      </div>
                    </details>
                  </div>
                </Section>
              </div>
            </div>
          ) : (
            <EmptyState title="No reproducibility report" />
          )}
        </TabsContent>

        <TabsContent value="discussion">
          <CommentsPanel subject={n.id} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function LogBlob({ run, field, label }: { run: EntityDetail; field: string; label: string }) {
  const { api, rev, revKey } = useProject();
  const has = typeof run.data[field] === "string";
  const q = useQuery({
    queryKey: ["p", api.base, "blob", run.id, field, revKey],
    queryFn: () => api.entityBlob(run.id, field, rev),
    enabled: has,
  });
  return (
    <Section title={label}>
      {!has ? (
        <EmptyState title={`No ${label} captured`} />
      ) : q.isLoading ? (
        <LoadingState rows={4} />
      ) : q.error ? (
        <ErrorState error={q.error} />
      ) : q.data?.text !== undefined ? (
        q.data.text ? (
          <pre className="max-h-[28rem] overflow-auto p-3 font-mono text-[12px] leading-relaxed whitespace-pre-wrap" data-testid={`log-${label}`}>
            {q.data.text}
          </pre>
        ) : (
          <EmptyState title={`${label} is empty`} />
        )
      ) : q.data?.download_url ? (
        <div className="p-3">
          <a className="text-accent hover:underline" href={q.data.download_url}>
            Download {label} (binary)
          </a>
        </div>
      ) : null}
    </Section>
  );
}
