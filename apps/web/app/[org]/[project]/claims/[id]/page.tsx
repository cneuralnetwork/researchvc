"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { fileHref, safeDecode } from "@/lib/entities";
import { formatDateTime, formatValue } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { ErrorState, KeyValue, LoadingState, MathText, Mono, PageHeader, Section, StatusBadge, useDocumentTitle } from "@/components/common";
import { EvidenceChain } from "@/components/evidence-chain";
import { CommentsPanel } from "@/components/comments";

export default function ClaimPage() {
  const params = useParams<{ id: string }>();
  const id = safeDecode(params.id);
  const { api, base, rev, revKey } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "entity", id, revKey], queryFn: () => api.entity(id, rev) });
  const audits = useQuery({ queryKey: ["p", api.base, "audits"], queryFn: () => api.audits() });
  useDocumentTitle("Claim");
  if (q.isLoading) return <LoadingState rows={8} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const n = q.data;
  if (!n) return null;
  const d = n.data;
  const src = (d.source ?? {}) as { path?: string; line?: number; section?: string };
  const values = (d.values ?? []) as { metric?: string; quoted?: number; run?: string; scale?: number }[];
  const findings = audits.data?.findings.filter((f) => f.entities.includes(id)) ?? [];

  return (
    <div className="space-y-4" data-testid="claim-detail">
      <PageHeader
        title={<MathText text={String(d.text ?? n.title)} />}
        meta={
          <>
            <Mono>{n.id}</Mono>
            {d.category ? <Badge tone="outline">{String(d.category)}</Badge> : null}
            <StatusBadge status={n.status} />
            <span>v{n.version}</span>
          </>
        }
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Section title="Evidence chain" description="What supports or contradicts this claim, the exact version linked, and the inputs behind it.">
            <div className="p-3">
              <EvidenceChain chain={n.evidence_chain ?? []} />
            </div>
          </Section>
          <CommentsPanel subject={n.id} />
        </div>
        <div className="space-y-4">
          <Section title="Source">
            <div className="p-3">
              <KeyValue
                items={[
                  [
                    "Location",
                    src.path ? (
                      <Link key="l" href={fileHref(base, src.path, src.line)} className="font-mono text-[12px] text-accent hover:underline">
                        {src.path}:{src.line}
                      </Link>
                    ) : (
                      "—"
                    ),
                  ],
                  ["Section", src.section ?? "—"],
                  ["Origin", formatValue(d.origin)],
                  ["Recorded", formatDateTime(n.created_at)],
                ]}
              />
            </div>
          </Section>
          {values.length ? (
            <Section title="Quoted values">
              <ul className="divide-y divide-border text-[13px]">
                {values.map((v, i) => (
                  <li key={i} className="px-3 py-1.5">
                    <span className="tabular font-mono font-medium">{v.quoted}</span> <span className="text-fg-subtle">quoted for</span> <Mono>{v.metric}</Mono>{" "}
                    <span className="text-fg-subtle">of</span> <Mono>{v.run}</Mono>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}
          <Section title="Audit findings">
            {findings.length ? (
              <ul className="divide-y divide-border">
                {findings.map((f) => (
                  <li key={f.id} className="px-3 py-2 text-[13px]">
                    <div className="flex items-center gap-1.5">
                      <Badge tone={f.severity === "error" ? "danger" : f.severity === "warning" ? "warning" : "info"}>{f.severity}</Badge>
                      <Mono className="text-[11px]">{f.code}</Mono>
                    </div>
                    <p className="mt-0.5">{f.explanation}</p>
                    <Link href={`${base}/audit#${f.id}`} className="text-xs text-accent hover:underline">
                      View in audit
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="p-3 text-[13px] text-fg-subtle">No open findings for this claim.</p>
            )}
          </Section>
          <Section title="Version history">
            <ol className="divide-y divide-border text-[12px]">
              {n.history.map((h) => (
                <li key={h.version_id} className="px-3 py-1.5">
                  <span className="font-mono text-fg-subtle">v{h.version}</span> {formatDateTime(h.created_at)}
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
