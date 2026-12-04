"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Info, Play } from "lucide-react";
import type { Finding, FindingEvidence, FindingStatus } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { entityHref, fileHref } from "@/lib/entities";
import { formatDateTime, formatValue, relativeTime, shortHash } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox, NativeSelect } from "@/components/ui/input";
import { AiBadge, CommitLink, EmptyState, ErrorState, LoadingState, Mono, PageHeader, SeverityBadge, useDocumentTitle } from "@/components/common";

const TIERS = [
  {
    key: "deterministic",
    title: "Deterministic validation",
    description: "Exact checks on structured data. A failing check is a fact about the repository (for example, a number in the manuscript that no longer matches its linked metric).",
  },
  {
    key: "heuristic",
    title: "Heuristic warnings",
    description: "Rule-of-thumb signals, such as universal wording supported by little evidence. They may be false positives.",
  },
  {
    key: "ai",
    title: "AI-generated observations",
    description: "Model-generated observations. Opt-in, unverified, and require human review before acting on them.",
  },
] as const;

const STATUSES: FindingStatus[] = ["open", "acknowledged", "resolved", "dismissed"];

export default function AuditPage() {
  useDocumentTitle("Audit");
  const { api, can, rev, info } = useProject();
  const qc = useQueryClient();
  const [includeInactive, setIncludeInactive] = React.useState(false);
  const [statusFilter, setStatusFilter] = React.useState<string>("");
  const [polling, setPolling] = React.useState(false);
  const q = useQuery({
    queryKey: ["p", api.base, "audits", includeInactive],
    queryFn: () => api.audits(includeInactive),
    refetchInterval: polling ? 2000 : false,
  });
  const aiEnabled = !!info?.settings?.ai?.enabled;
  const [useAi, setUseAi] = React.useState(false);
  const run = useMutation({
    mutationFn: () => api.runAudit(rev, useAi && aiEnabled),
    onSuccess: () => {
      setPolling(true);
      setTimeout(() => setPolling(false), 20_000);
    },
  });
  React.useEffect(() => {
    if (polling && q.data?.last_run && ["done", "failed", "error"].includes(q.data.last_run.status) && run.isSuccess) {
      const t = setTimeout(() => setPolling(false), 2500);
      return () => clearTimeout(t);
    }
  }, [polling, q.data, run.isSuccess]);

  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: FindingStatus }) => api.setFinding(id, status),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ["p", api.base, "audits"] });
      void qc.invalidateQueries({ queryKey: ["p", api.base, "claims"] });
      void qc.invalidateQueries({ queryKey: ["p", api.base, "manuscript"] });
    },
  });

  // scroll to #finding anchors
  React.useEffect(() => {
    if (!q.data) return;
    const id = window.location.hash.slice(1);
    if (id) document.getElementById(`f-${id}`)?.scrollIntoView({ block: "center" });
  }, [q.data]);

  if (q.isLoading) return <LoadingState rows={10} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const d = q.data;
  if (!d) return null;
  const findings = d.findings.filter((f) => !statusFilter || f.status === statusFilter);

  return (
    <div>
      <PageHeader
        title="Audit"
        description="Automated checks of consistency between claims, evidence, data versions and the manuscript."
        meta={
          d.last_run ? (
            <span>
              last run {d.last_run.status} · {relativeTime(d.last_run.at)}
              {d.last_run.error ? <span className="text-danger"> · {d.last_run.error}</span> : null}
            </span>
          ) : (
            <span>never run</span>
          )
        }
        actions={
          can("researcher") ? (
            <>
              <Checkbox
                label="Include AI observations"
                checked={useAi && aiEnabled}
                disabled={!aiEnabled}
                title={aiEnabled ? undefined : "Enable an AI provider in Settings first"}
                onChange={(e) => setUseAi(e.target.checked)}
                className="text-xs"
              />
              <Button size="sm" variant="primary" onClick={() => run.mutate()} disabled={run.isPending || polling} data-testid="run-audit">
                <Play /> {run.isPending ? "Queuing…" : polling ? "Running…" : "Run audit"}
              </Button>
            </>
          ) : null
        }
      />
      <div role="note" className="mb-4 flex items-start gap-2 rounded-md border border-border bg-info-soft px-3 py-2 text-[13px] text-info" data-testid="audit-disclaimer">
        <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
        {d.disclaimer}
      </div>
      {run.error ? <p className="mb-3 text-[13px] text-danger">{(run.error as Error).message}</p> : null}
      {run.isSuccess && polling ? <p className="mb-3 text-[13px] text-fg-muted">Audit job queued; results refresh automatically.</p> : null}
      <div className="mb-3 flex flex-wrap items-center gap-3">
        <NativeSelect className="h-7 w-44 text-xs" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter by status">
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </NativeSelect>
        <Checkbox label="Include inactive (no longer detected)" checked={includeInactive} onChange={(e) => setIncludeInactive(e.target.checked)} className="text-xs" />
      </div>
      <div className="space-y-6">
        {TIERS.map((tier) => {
          const list = findings.filter((f) => f.tier === tier.key);
          return (
            <section key={tier.key} aria-labelledby={`tier-${tier.key}`} data-testid={`tier-${tier.key}`} className="rounded-lg border border-border">
              <header className={cn("border-b border-border px-3 py-2", tier.key === "ai" && "bg-ai-soft/40")}>
                <div className="flex items-center gap-2">
                  <h2 id={`tier-${tier.key}`} className="text-[13px] font-semibold">
                    {tier.title}
                  </h2>
                  <Badge>{list.length}</Badge>
                  {tier.key === "ai" ? <AiBadge /> : null}
                </div>
                <p className="text-xs text-fg-subtle">{tier.description}</p>
              </header>
              {list.length ? (
                <ul className="divide-y divide-border">
                  {list.map((f) => (
                    <FindingRow key={f.id} f={f} canComment={can("reviewer")} onStatus={(s) => setStatus.mutate({ id: f.id, status: s })} />
                  ))}
                </ul>
              ) : (
                <EmptyState title={`No ${tier.title.toLowerCase()} findings`} className="py-6" />
              )}
            </section>
          );
        })}
      </div>
    </div>
  );
}

function FindingRow({ f, canComment, onStatus }: { f: Finding; canComment: boolean; onStatus: (s: FindingStatus) => void }) {
  return (
    <li id={`f-${f.id}`} className={cn("px-3 py-2.5", !f.active && "opacity-60")} data-testid="finding" data-code={f.code}>
      <div className="flex flex-wrap items-start gap-2">
        <SeverityBadge severity={f.severity} />
        {f.code === "stale_metric" ? <Badge tone="stale">stale result</Badge> : null}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-medium">{f.title}</span>
            <Mono className="text-[11px]">{f.code}</Mono>
            {f.model ? <AiBadge model={f.model} /> : null}
            {!f.active ? <Badge>inactive</Badge> : null}
          </div>
          <p className="mt-0.5 text-[13px] text-fg-muted">{f.explanation}</p>
          {f.evidence.length ? (
            <ul className="mt-1.5 space-y-0.5">
              {f.evidence.map((ev, i) => (
                <EvidenceItem key={i} ev={ev} />
              ))}
            </ul>
          ) : null}
          {f.entities.length ? (
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12px]">
              <span className="text-fg-subtle">entities</span>
              {f.entities.map((e) => (
                <EntityLinkPlain key={e} id={e} />
              ))}
            </div>
          ) : null}
          {f.suggestion ? (
            <p className="mt-1 text-[12px]">
              <span className="text-fg-subtle">Suggestion: </span>
              {f.suggestion}
            </p>
          ) : null}
          <p className="mt-1 text-[11px] text-fg-subtle">
            first seen {formatDateTime(f.first_seen)} · last seen {formatDateTime(f.last_seen)} at <CommitLink oid={f.commit} />
            {f.status_note ? ` · note: ${f.status_note}` : ""}
          </p>
        </div>
        <div className="shrink-0">
          {canComment ? (
            <NativeSelect className="h-7 w-36 text-xs" value={f.status} onChange={(e) => onStatus(e.target.value as FindingStatus)} aria-label={`Status of finding ${f.title}`}>
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </NativeSelect>
          ) : (
            <Badge>{f.status}</Badge>
          )}
        </div>
      </div>
    </li>
  );
}

function EntityLinkPlain({ id }: { id: string }) {
  const { base } = useProject();
  return (
    <Link href={entityHref(base, id)} className="font-mono text-[11px] text-accent hover:underline">
      {id}
    </Link>
  );
}

function EvidenceItem({ ev }: { ev: FindingEvidence }) {
  const { base } = useProject();
  const extra = Object.entries(ev).filter(([k]) => !["kind", "ref", "path", "line"].includes(k));
  return (
    <li className="flex flex-wrap items-center gap-1.5 text-[12px]">
      {ev.kind ? <Badge tone="outline">{ev.kind}</Badge> : null}
      {ev.path ? (
        <Link href={fileHref(base, ev.path, ev.line ?? null)} className="font-mono text-accent hover:underline" data-testid="evidence-file-link">
          {ev.path}
          {ev.line ? `:${ev.line}` : ""}
        </Link>
      ) : null}
      {ev.ref && ev.kind !== "edge" ? <EntityLinkPlain id={ev.ref} /> : ev.ref ? <Mono className="text-[11px]">{ev.ref}</Mono> : null}
      {extra.map(([k, v]) => (
        <span key={k} className="text-fg-muted">
          {k}=<span className="font-mono">{typeof v === "string" && v.length === 64 ? shortHash(v) : formatValue(v)}</span>
        </span>
      ))}
    </li>
  );
}
