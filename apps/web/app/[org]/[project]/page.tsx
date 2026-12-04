"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bot, GitCompare, Network, ShieldAlert } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { formatMetric, relativeTime, shortHash } from "@/lib/format";
import { entityHref } from "@/lib/entities";
import { Button } from "@/components/ui/button";
import {
  CommitLink,
  EmptyProjectNotice,
  EmptyState,
  EntityLink,
  ErrorState,
  LoadingState,
  PageHeader,
  Section,
  SeverityBadge,
  Stat,
  StatusBadge,
  useDocumentTitle,
} from "@/components/common";

export default function OverviewPage() {
  const { api, base, info, openAssistant } = useProject();
  useDocumentTitle(info?.name ?? "Overview");
  const ov = useQuery({ queryKey: ["p", api.base, "overview"], queryFn: () => api.overview() });
  const act = useQuery({ queryKey: ["p", api.base, "activity"], queryFn: () => api.activity(25) });

  if (ov.isLoading) return <LoadingState rows={10} />;
  if (ov.error) return <ErrorState error={ov.error} retry={() => void ov.refetch()} />;
  const d = ov.data;
  if (!d) return null;

  const header = (
    <PageHeader
      title={info?.name ?? "Overview"}
      description={info?.description || undefined}
      meta={
        <>
          <span>
            branch <span className="font-mono text-fg-muted">{d.branch}</span>
          </span>
          {d.head ? (
            <span>
              head <CommitLink oid={d.head} />
            </span>
          ) : null}
          <span>{d.branches} branches</span>
          {info?.role ? <span>your role: {info.role}</span> : null}
        </>
      }
      actions={
        d.empty ? null : (
          <>
            <Button size="sm" asChild>
              <Link href={`${base}/audit`}>
                <ShieldAlert /> Audit
              </Link>
            </Button>
            <Button size="sm" asChild>
              <Link href={`${base}/releases`}>
                <GitCompare /> Compare releases
              </Link>
            </Button>
            <Button size="sm" asChild>
              <Link href={`${base}/graph`}>
                <Network /> Graph
              </Link>
            </Button>
            <Button size="sm" variant="primary" onClick={() => openAssistant()}>
              <Bot /> Ask
            </Button>
          </>
        )
      }
    />
  );

  if (d.empty) {
    return (
      <div>
        {header}
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      </div>
    );
  }

  const openFindings = Object.values(d.findings).reduce((a, b) => a + b, 0);
  const failedRuns = d.recent_runs.filter((r) => r.status === "failed").length;

  return (
    <div data-testid="overview">
      {header}
      <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-6">
        <Stat label="Runs" value={d.counts.run ?? 0} hint={failedRuns ? `${failedRuns} recent failed` : undefined} />
        <Stat label="Datasets" value={d.counts.dataset ?? 0} />
        <Stat label="Claims" value={d.counts.claim ?? 0} />
        <Stat label="Hypotheses" value={d.counts.hypothesis ?? 0} />
        <Stat label="Open findings" value={openFindings} tone={d.findings.error ? "danger" : openFindings ? "warning" : undefined} />
        <Stat label="Releases" value={d.releases?.length ?? d.counts.release ?? 0} />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="space-y-4 xl:col-span-2">
          <Section title="Latest commits" actions={<Link className="text-xs text-accent hover:underline" href={`${base}/history`}>All history</Link>}>
            <ul className="divide-y divide-border">
              {d.recent_commits.map((c) => (
                <li key={c.oid} className="flex items-center gap-3 px-3 py-2">
                  <CommitLink oid={c.oid} />
                  <span className="min-w-0 flex-1 truncate">{c.subject}</span>
                  <span className="hidden text-xs text-fg-subtle sm:inline">
                    {c.research_changes.length ? `${c.research_changes.length} research changes` : null}
                  </span>
                  <span className="w-20 text-right text-xs text-fg-subtle">{relativeTime(c.created_at)}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section title="Recent runs" actions={<Link className="text-xs text-accent hover:underline" href={`${base}/experiments`}>All experiments</Link>}>
            {d.recent_runs.length ? (
              <div className="overflow-x-auto">
                <table className="w-full text-[13px]">
                  <thead>
                    <tr className="border-b border-border text-left text-xs text-fg-muted">
                      <th className="px-3 py-1.5 font-medium">Run</th>
                      <th className="px-3 py-1.5 font-medium">Status</th>
                      <th className="px-3 py-1.5 font-medium">Metrics</th>
                      <th className="px-3 py-1.5 text-right font-medium">Started</th>
                    </tr>
                  </thead>
                  <tbody>
                    {d.recent_runs.map((r) => (
                      <tr key={r.id} className="border-b border-border last:border-0">
                        <td className="px-3 py-1.5">
                          <Link href={entityHref(base, r.id)} className="text-accent hover:underline">
                            {r.name}
                          </Link>{" "}
                          <span className="font-mono text-[11px] text-fg-subtle">{r.id.split("-").pop()}</span>
                        </td>
                        <td className="px-3 py-1.5">
                          <StatusBadge status={r.status} />
                        </td>
                        <td className="tabular px-3 py-1.5 font-mono text-[12px] text-fg-muted">
                          {Object.entries(r.metrics)
                            .slice(0, 3)
                            .map(([k, v]) => `${k}=${formatMetric(v)}`)
                            .join("  ")}
                        </td>
                        <td className="px-3 py-1.5 text-right text-xs text-fg-subtle">{relativeTime(r.started_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState title="No runs recorded" />
            )}
          </Section>

          <div className="grid gap-4 md:grid-cols-2">
            <Section title="Hypotheses" actions={<Link className="text-xs text-accent hover:underline" href={`${base}/hypotheses`}>View</Link>}>
              {d.hypotheses.length ? (
                <ul className="divide-y divide-border">
                  {d.hypotheses.map((h) => (
                    <li key={h.id} className="flex items-center gap-2 px-3 py-1.5">
                      <EntityLink id={h.id} title={h.title} className="min-w-0 flex-1" />
                      <StatusBadge status={h.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="No hypotheses" />
              )}
            </Section>
            <Section title="Recent decisions" actions={<Link className="text-xs text-accent hover:underline" href={`${base}/decisions`}>Timeline</Link>}>
              {d.decisions.length ? (
                <ul className="divide-y divide-border">
                  {d.decisions.map((x) => (
                    <li key={x.id} className="flex items-center gap-2 px-3 py-1.5">
                      <EntityLink id={x.id} title={x.title} className="min-w-0 flex-1" />
                      <StatusBadge status={x.status} />
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState title="No decisions recorded" />
              )}
            </Section>
          </div>
        </div>

        <div className="space-y-4">
          <Section title="Open audit findings" actions={<Link className="text-xs text-accent hover:underline" href={`${base}/audit`}>Audit</Link>}>
            {openFindings ? (
              <ul className="divide-y divide-border">
                {(["error", "warning", "info"] as const)
                  .filter((s) => d.findings[s])
                  .map((s) => (
                    <li key={s} className="flex items-center justify-between px-3 py-1.5">
                      <SeverityBadge severity={s} />
                      <span className="tabular font-medium">{d.findings[s]}</span>
                    </li>
                  ))}
              </ul>
            ) : (
              <EmptyState title="No open findings" />
            )}
          </Section>
          <Section title="Manuscripts">
            {d.manuscripts?.length ? (
              <ul className="divide-y divide-border">
                {d.manuscripts.map((m) => (
                  <li key={m.id} className="px-3 py-1.5">
                    <EntityLink id={m.id} title={m.title} />
                    <div className="font-mono text-[11px] text-fg-subtle">{m.root}</div>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No manuscripts" />
            )}
          </Section>
          <Section title="Releases">
            {d.releases?.length ? (
              <ul className="divide-y divide-border">
                {d.releases.map((r) => (
                  <li key={r.name} className="flex items-center gap-2 px-3 py-1.5">
                    <Link href={`${base}/releases/${encodeURIComponent(r.name)}`} className="min-w-0 flex-1 truncate text-accent hover:underline">
                      {r.name}
                    </Link>
                    <span className="text-xs text-fg-subtle">{r.kind}</span>
                    <span className="font-mono text-[11px] text-fg-subtle">{shortHash(r.commit)}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No releases" />
            )}
          </Section>
          <Section title="Activity">
            {act.isLoading ? <LoadingState rows={5} /> : null}
            {act.error ? <ErrorState error={act.error} /> : null}
            {act.data ? (
              act.data.items.length ? (
                <ol className="divide-y divide-border" data-testid="activity-feed">
                  {act.data.items.map((a) => (
                    <li key={a.id} className="px-3 py-1.5">
                      <div className="text-[13px]">{a.summary}</div>
                      <div className="text-xs text-fg-subtle">
                        {a.kind} · {relativeTime(a.at)}
                      </div>
                    </li>
                  ))}
                </ol>
              ) : (
                <EmptyState title="No activity yet" />
              )
            ) : null}
          </Section>
        </div>
      </div>
    </div>
  );
}
