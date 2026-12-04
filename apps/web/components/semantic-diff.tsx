"use client";

import * as React from "react";
import Link from "next/link";
import type { CellChange, KeyChange, ManuscriptDiff, SemanticDiff, SentenceChange } from "@/lib/api";
import { formatDelta, formatMeanSd, formatValue, humanize } from "@/lib/format";
import { fileHref } from "@/lib/entities";
import { useProject } from "@/lib/project-context";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyState, EntityLink, Mono, Section, StatusBadge } from "@/components/common";

export function SemanticDiffView({ diff }: { diff: SemanticDiff }) {
  const d = diff;
  const ms = d.manuscripts ?? [];
  const nothing =
    !d.observations?.length &&
    !d.metric_comparisons?.length &&
    !d.runs?.added?.length &&
    !d.runs?.removed?.length &&
    !d.datasets?.length &&
    !d.claims?.length &&
    !ms.length &&
    !d.configs?.length &&
    !d.files?.added?.length &&
    !d.files?.modified?.length &&
    !d.files?.removed?.length;
  if (nothing) return <EmptyState title="No research differences between these states" />;

  return (
    <div className="space-y-4" data-testid="semantic-diff">
      <Section title="Observations" description="Deterministic summary computed from recorded data. No significance tests are performed.">
        {d.observations?.length ? (
          <ul className="list-disc space-y-1 py-2 pr-3 pl-8 text-[13px]" data-testid="observations">
            {d.observations.map((o, i) => (
              <li key={i}>{o}</li>
            ))}
          </ul>
        ) : (
          <EmptyState title="No observations" />
        )}
      </Section>

      {d.metric_comparisons?.length ? <MetricComparisons diff={d} /> : null}

      {d.runs && (d.runs.added.length || d.runs.removed.length) ? (
        <Section title="Runs" description={`${d.runs.added.length} added · ${d.runs.removed.length} removed · ${d.runs.failed_added.length} new failures`}>
          <Table>
            <THead>
              <TR>
                <TH>Change</TH>
                <TH>Run</TH>
                <TH>Status</TH>
                <TH>Metrics</TH>
              </TR>
            </THead>
            <TBody>
              {[...d.runs.added.map((r) => ["added", r] as const), ...d.runs.removed.map((r) => ["removed", r] as const)].map(([c, r]) => (
                <TR key={`${c}:${r.id}`}>
                  <TD>
                    <Badge tone={c === "added" ? "success" : "danger"}>{c}</Badge>
                  </TD>
                  <TD>
                    <EntityLink id={r.id} title={`${r.name ?? r.id}`} />{" "}
                    <span className="font-mono text-[11px] text-fg-subtle">{r.id.split("-").pop()}</span>
                  </TD>
                  <TD>
                    <StatusBadge status={r.status} />
                  </TD>
                  <TD className="tabular font-mono text-[12px] text-fg-muted">
                    {Object.entries(r.metrics)
                      .slice(0, 4)
                      .map(([k, v]) => `${k}=${formatValue(v)}`)
                      .join("  ")}
                  </TD>
                </TR>
              ))}
            </TBody>
          </Table>
        </Section>
      ) : null}

      {d.datasets?.length ? (
        <Section title="Dataset changes">
          <div className="divide-y divide-border">
            {d.datasets.map((ds, i) => (
              <div key={i} className="px-3 py-2 text-[13px]">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{ds.dataset}</span>
                  <Badge>{humanize(ds.change)}</Badge>
                  {ds.from || ds.to ? (
                    <Mono>
                      {ds.from ?? "∅"} → {ds.to ?? "∅"}
                    </Mono>
                  ) : null}
                </div>
                <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-fg-muted">
                  {ds.records ? (
                    <span>
                      records {ds.records.old ?? "—"} → {ds.records.new ?? "—"} ({formatDelta(ds.records.delta ?? null)})
                    </span>
                  ) : null}
                  {ds.by_key ? (
                    <span>
                      by <Mono>{ds.by_key.key}</Mono>: +{ds.by_key.added} −{ds.by_key.removed} ~{ds.by_key.modified}
                    </span>
                  ) : null}
                  {ds.splits
                    ? Object.entries(ds.splits).map(([k, v]) => (
                        <span key={k}>
                          {k}: {v.old ?? "—"} → {v.new ?? "—"}
                        </span>
                      ))
                    : null}
                  {ds.duplicates ? (
                    <span>
                      duplicates {ds.duplicates.old ?? "—"} → {ds.duplicates.new ?? "—"}
                    </span>
                  ) : null}
                  {ds.schema && (ds.schema.added_fields.length || ds.schema.removed_fields.length) ? (
                    <span>
                      schema +[{ds.schema.added_fields.join(", ")}] −[{ds.schema.removed_fields.join(", ")}]
                    </span>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        </Section>
      ) : null}

      {d.claims?.length ? (
        <Section title="Claim changes">
          <ul className="divide-y divide-border">
            {d.claims.map((c) => (
              <li key={c.claim} className="px-3 py-2 text-[13px]">
                <div className="flex items-center gap-2">
                  <EntityLink id={c.claim} mono />
                  <Badge>{c.change}</Badge>
                </div>
                {c.old && c.new && c.old !== c.new ? (
                  <div className="mt-1 space-y-0.5">
                    <p className="rounded bg-diff-del px-2 py-0.5 line-through decoration-fg-subtle/50">{c.old}</p>
                    <p className="rounded bg-diff-add px-2 py-0.5">{c.new}</p>
                  </div>
                ) : c.new || c.old ? (
                  <p className="mt-1 text-fg-muted">{c.new ?? c.old}</p>
                ) : null}
                {c.field_changes?.length ? <KeyChanges changes={c.field_changes.filter((f) => f.key !== "text")} /> : null}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {ms.map((m) => (
        <ManuscriptDiffView key={m.manuscript} diff={m} manuscriptId={m.manuscript} />
      ))}

      {d.hypotheses?.length || d.decisions?.length || d.reviews?.length ? (
        <Section title="Hypotheses, decisions and reviews">
          <ul className="divide-y divide-border text-[13px]">
            {d.hypotheses?.map((h) => (
              <li key={h.id} className="flex flex-wrap items-center gap-2 px-3 py-1.5">
                <Badge tone="outline">hypothesis</Badge>
                <EntityLink id={h.id} title={h.title} />
                <span className="text-fg-muted">
                  {h.old ? <StatusBadge status={h.old} /> : null} {h.old ? "→" : ""} {h.new ? <StatusBadge status={h.new} /> : h.change}
                </span>
              </li>
            ))}
            {d.decisions?.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center gap-2 px-3 py-1.5">
                <Badge tone="outline">decision</Badge>
                <EntityLink id={x.id} title={x.title} />
                <Badge>{x.change}</Badge>
                {x.status ? <StatusBadge status={x.status} /> : null}
              </li>
            ))}
            {d.reviews?.map((x) => (
              <li key={x.id} className="flex flex-wrap items-center gap-2 px-3 py-1.5">
                <Badge tone="outline">review</Badge>
                <EntityLink id={x.id} title={x.title} className="max-w-xl" />
                <Badge>{x.change}</Badge>
                {x.status ? <StatusBadge status={x.status} /> : null}
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {d.configs?.length ? (
        <Section title="Configuration and result-file key changes" description="Structured diff of JSON/YAML files by key.">
          <div className="divide-y divide-border">
            {d.configs.map((c) => (
              <div key={c.path} className="px-3 py-2">
                <Mono className="text-fg">{c.path}</Mono>
                <KeyChanges changes={c.changes} />
              </div>
            ))}
          </div>
        </Section>
      ) : null}

      {d.files ? <FilesChanged files={d.files} /> : null}

      {d.edges && (d.edges.added?.length || d.edges.removed?.length) ? (
        <Section title="Graph edges" description={`${d.edges.added?.length ?? 0} added · ${d.edges.removed?.length ?? 0} removed`}>
          <details className="px-3 py-2">
            <summary className="cursor-pointer text-[13px] text-fg-muted">Show edge keys</summary>
            <ul className="mt-2 space-y-0.5 font-mono text-[11px]">
              {d.edges.added?.map((e) => (
                <li key={`a${e}`} className="text-success">
                  + {e}
                </li>
              ))}
              {d.edges.removed?.map((e) => (
                <li key={`r${e}`} className="text-danger">
                  − {e}
                </li>
              ))}
            </ul>
          </details>
        </Section>
      ) : null}
    </div>
  );
}

function MetricComparisons({ diff }: { diff: SemanticDiff }) {
  return (
    <Section
      title="Metric comparisons"
      description="Group means before → after with sample standard deviation. Descriptive only — no significance test performed."
    >
      <Table data-testid="metric-comparisons">
        <THead>
          <TR>
            <TH>Group</TH>
            <TH>Metric</TH>
            <TH className="text-right">Before (mean ± sd, n)</TH>
            <TH className="text-right">After (mean ± sd, n)</TH>
            <TH className="text-right">Δ</TH>
            <TH>Within observed variance</TH>
          </TR>
        </THead>
        <TBody>
          {diff.metric_comparisons.map((m) => (
            <TR key={`${m.group}:${m.metric}`}>
              <TD>{m.group}</TD>
              <TD className="font-mono text-[12px]">{m.metric}</TD>
              <TD className="tabular text-right font-mono text-[12px]">
                {formatMeanSd(m.old_mean, m.old_std)} <span className="text-fg-subtle">({m.old_n})</span>
              </TD>
              <TD className="tabular text-right font-mono text-[12px]">
                {formatMeanSd(m.new_mean, m.new_std)} <span className="text-fg-subtle">({m.new_n})</span>
              </TD>
              <TD className={cn("tabular text-right font-mono text-[12px]", (m.delta ?? 0) > 0 ? "text-success" : (m.delta ?? 0) < 0 ? "text-danger" : "")}>
                {formatDelta(m.delta)}
              </TD>
              <TD>{m.within_observed_variance === null ? "—" : m.within_observed_variance ? <Badge tone="warning">yes</Badge> : <Badge>no</Badge>}</TD>
            </TR>
          ))}
        </TBody>
      </Table>
    </Section>
  );
}

export function KeyChanges({ changes }: { changes: KeyChange[] }) {
  if (!changes.length) return null;
  return (
    <table className="mt-1 w-full text-[12px]">
      <tbody>
        {changes.map((k) => (
          <tr key={k.key} className="align-top">
            <td className="w-4 font-mono text-fg-subtle">{k.change === "added" ? "+" : k.change === "removed" ? "−" : "~"}</td>
            <td className="pr-3 font-mono">{k.key}</td>
            <td className="font-mono text-fg-muted">
              {k.change !== "added" ? <span className="text-danger">{formatValue(k.old)}</span> : null}
              {k.change === "modified" ? " → " : null}
              {k.change !== "removed" ? <span className="text-success">{formatValue(k.new)}</span> : null}
              {typeof k.delta === "number" ? <span className="ml-2 text-fg-subtle">({formatDelta(k.delta)})</span> : null}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function FilesChanged({ files }: { files: SemanticDiff["files"] }) {
  const rows: [string, string][] = [
    ...files.added.map((p) => ["added", p] as [string, string]),
    ...files.modified.map((p) => ["modified", p] as [string, string]),
    ...files.removed.map((p) => ["removed", p] as [string, string]),
  ];
  if (!rows.length) return null;
  return (
    <Section title="Files" description={`${files.added.length} added · ${files.modified.length} modified · ${files.removed.length} removed`}>
      <ul className="divide-y divide-border">
        {rows.map(([c, p]) => (
          <li key={`${c}:${p}`} className="flex items-center gap-2 px-3 py-1 text-[12px]">
            <span className={cn("w-4 font-mono", c === "added" ? "text-success" : c === "removed" ? "text-danger" : "text-warning")}>
              {c === "added" ? "A" : c === "removed" ? "D" : "M"}
            </span>
            <span className="font-mono">{p}</span>
          </li>
        ))}
      </ul>
    </Section>
  );
}

export function ManuscriptDiffView({ diff, manuscriptId }: { diff: ManuscriptDiff; manuscriptId?: string }) {
  const { base } = useProject();
  const cells: (CellChange & { label: string | null })[] = (diff.floats?.modified ?? []).flatMap((f) =>
    (f.cell_changes ?? []).map((c) => ({ ...c, label: f.label })),
  );
  const sentences = diff.sentences ?? [];
  const sectionsChanged = (diff.sections?.added?.length ?? 0) + (diff.sections?.removed?.length ?? 0) + (diff.sections?.modified?.length ?? 0);
  return (
    <Section
      title={`Manuscript changes${manuscriptId ? "" : ""}`}
      description={
        <>
          {manuscriptId ? <Mono>{manuscriptId}</Mono> : null} {diff.abstract_changed ? "· abstract changed" : ""} · {sectionsChanged} section changes ·{" "}
          {sentences.length} sentence changes · {cells.length} table cell changes
        </>
      }
    >
      <div className="space-y-3 p-3" data-testid="manuscript-diff">
        {sectionsChanged ? (
          <div>
            <h3 className="mb-1 text-xs font-medium text-fg-subtle">Sections</h3>
            <ul className="space-y-0.5 text-[13px]">
              {diff.sections.added.map((s) => (
                <li key={`a${s.number}${s.title}`}>
                  <Badge tone="success">added</Badge> {s.number} {s.title}
                </li>
              ))}
              {diff.sections.removed.map((s) => (
                <li key={`r${s.number}${s.title}`}>
                  <Badge tone="danger">removed</Badge> {s.number} {s.title}
                </li>
              ))}
              {diff.sections.modified.map((s) => (
                <li key={`m${s.number}${s.title}`}>
                  <Badge tone="warning">modified</Badge> {s.number} {s.title} <span className="text-fg-subtle">({s.changes} changes)</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {sentences.length ? (
          <div>
            <h3 className="mb-1 text-xs font-medium text-fg-subtle">Sentence-level changes</h3>
            <ul className="space-y-2">
              {sentences.map((s, i) => (
                <SentenceRow key={i} s={s} href={s.file ? fileHref(base, s.file, s.line, manuscriptId) : undefined} />
              ))}
            </ul>
          </div>
        ) : null}
        {cells.length ? (
          <div>
            <h3 className="mb-1 text-xs font-medium text-fg-subtle">Table cell numeric changes</h3>
            <Table>
              <THead>
                <TR>
                  <TH>Table</TH>
                  <TH>Row</TH>
                  <TH>Column</TH>
                  <TH className="text-right">Old</TH>
                  <TH className="text-right">New</TH>
                  <TH className="text-right">Δ</TH>
                </TR>
              </THead>
              <TBody>
                {cells.map((c, i) => (
                  <TR key={i}>
                    <TD className="font-mono text-[12px]">{c.label}</TD>
                    <TD>{c.row}</TD>
                    <TD>{c.col}</TD>
                    <TD className="tabular text-right font-mono text-[12px] text-danger">{formatValue(c.old)}</TD>
                    <TD className="tabular text-right font-mono text-[12px] text-success">{formatValue(c.new)}</TD>
                    <TD className="tabular text-right font-mono text-[12px]">{typeof c.delta === "number" ? formatDelta(c.delta) : "—"}</TD>
                  </TR>
                ))}
              </TBody>
            </Table>
          </div>
        ) : null}
        {diff.numeric_changes?.filter((n) => typeof n.table !== "string").length ? (
          <div>
            <h3 className="mb-1 text-xs font-medium text-fg-subtle">Numbers changed in prose</h3>
            <ul className="space-y-1 text-[13px]">
              {diff.numeric_changes
                .filter((n) => typeof n.table !== "string")
                .map((n, i) => (
                  <li key={i} className="font-mono text-[12px]">
                    {String(n.section ?? "")}: [{((n.old_numbers as string[] | undefined) ?? []).join(", ")}] → [
                    {((n.new_numbers as string[] | undefined) ?? []).join(", ")}]
                  </li>
                ))}
            </ul>
          </div>
        ) : null}
        <div>
          <h3 className="mb-1 text-xs font-medium text-fg-subtle">Citations</h3>
          {diff.citations?.added?.length || diff.citations?.removed?.length ? (
            <div className="flex flex-wrap gap-1.5">
              {diff.citations.added.map((c) => (
                <Badge key={`a${c}`} tone="success" className="font-mono">
                  +{c}
                </Badge>
              ))}
              {diff.citations.removed.map((c) => (
                <Badge key={`r${c}`} tone="danger" className="font-mono">
                  −{c}
                </Badge>
              ))}
            </div>
          ) : (
            <p className="text-[13px] text-fg-subtle">No citation changes.</p>
          )}
        </div>
      </div>
    </Section>
  );
}

function SentenceRow({ s, href }: { s: SentenceChange; href?: string }) {
  return (
    <li className="rounded-md border border-border text-[13px]">
      <div className="flex items-center gap-2 border-b border-border bg-subtle px-2 py-1 text-xs text-fg-subtle">
        <Badge tone={s.op === "added" ? "success" : s.op === "removed" ? "danger" : "warning"}>{s.op}</Badge>
        <span>{s.section}</span>
        {href ? (
          <Link href={href} className="ml-auto font-mono text-accent hover:underline">
            {s.file}:{s.line}
          </Link>
        ) : null}
      </div>
      <div className="space-y-0.5 p-1.5">
        {s.old ? <p className="rounded bg-diff-del px-2 py-0.5">{s.old}</p> : null}
        {s.new ? <p className="rounded bg-diff-add px-2 py-0.5">{s.new}</p> : null}
      </div>
    </li>
  );
}
