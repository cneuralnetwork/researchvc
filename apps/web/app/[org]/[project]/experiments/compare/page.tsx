"use client";

import * as React from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Info } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { formatMeanSd, formatMetric, formatValue, shortHash } from "@/lib/format";
import { cn } from "@/lib/utils";
import { Checkbox } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyState, EntityLink, ErrorState, LoadingState, PageHeader, Section, useDocumentTitle } from "@/components/common";

export default function RunComparePage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <RunCompare />
    </React.Suspense>
  );
}

const short = (id: string) => id.replace(/^run:/, "");

function RunCompare() {
  useDocumentTitle("Compare runs");
  const { api, rev, revKey } = useProject();
  const sp = useSearchParams();
  const runs = (sp.get("runs") ?? "").split(",").filter(Boolean);
  const [allConfig, setAllConfig] = React.useState(false);
  const q = useQuery({
    queryKey: ["p", api.base, "compare-runs", runs.join(","), revKey],
    queryFn: () => api.compareRuns(runs, rev),
    enabled: runs.length > 0,
  });

  if (!runs.length)
    return (
      <div>
        <PageHeader title="Compare runs" />
        <EmptyState title="No runs selected">Select runs in the Experiments table and choose Compare.</EmptyState>
      </div>
    );
  if (q.isLoading) return <LoadingState rows={10} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const d = q.data;
  if (!d) return null;
  const configKeys = allConfig ? Object.keys(d.config) : d.config_differs;

  return (
    <div className="space-y-4" data-testid="run-compare">
      <PageHeader title={`Compare ${d.runs.length} runs`} description="Side-by-side metrics, configuration and environment." />

      <Section title="Metrics" description="Last recorded value per run.">
        <Table>
          <THead>
            <TR>
              <TH>Metric</TH>
              {d.runs.map((r) => (
                <TH key={r} className="text-right">
                  <EntityLink id={r} title={short(r)} mono />
                </TH>
              ))}
            </TR>
          </THead>
          <TBody>
            {Object.entries(d.metrics).map(([m, vals]) => {
              const nums = Object.values(vals).filter((v): v is number => typeof v === "number");
              const max = nums.length ? Math.max(...nums) : null;
              const min = nums.length ? Math.min(...nums) : null;
              return (
                <TR key={m}>
                  <TD className="font-mono text-[12px]">{m}</TD>
                  {d.runs.map((r) => (
                    <TD
                      key={r}
                      className={cn(
                        "tabular text-right font-mono text-[12px]",
                        nums.length > 1 && vals[r] === max && "font-semibold text-fg",
                        nums.length > 1 && vals[r] === min && "text-fg-subtle",
                      )}
                    >
                      {formatMetric(vals[r])}
                    </TD>
                  ))}
                </TR>
              );
            })}
          </TBody>
        </Table>
      </Section>

      <Section title="Group statistics" description="Mean ± sample standard deviation across runs in each group.">
        <div className="flex items-start gap-2 border-b border-border bg-info-soft px-3 py-2 text-[13px] text-info" role="note" data-testid="no-significance-note">
          <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden />
          {d.note}
        </div>
        <Table>
          <THead>
            <TR>
              <TH>Group</TH>
              <TH>Metric</TH>
              <TH className="text-right">n</TH>
              <TH className="text-right">Mean ± sd</TH>
              <TH className="text-right">Min</TH>
              <TH className="text-right">Max</TH>
            </TR>
          </THead>
          <TBody>
            {Object.entries(d.group_stats).flatMap(([g, ms]) =>
              Object.entries(ms).map(([m, s]) => (
                <TR key={`${g}:${m}`}>
                  <TD>{g}</TD>
                  <TD className="font-mono text-[12px]">{m}</TD>
                  <TD className="tabular text-right">{s.n}</TD>
                  <TD className="tabular text-right font-mono text-[12px]">{formatMeanSd(s.mean, s.std)}</TD>
                  <TD className="tabular text-right font-mono text-[12px]">{formatMetric(s.min)}</TD>
                  <TD className="tabular text-right font-mono text-[12px]">{formatMetric(s.max)}</TD>
                </TR>
              )),
            )}
          </TBody>
        </Table>
      </Section>

      <Section
        title="Configuration"
        description={`${d.config_differs.length} of ${Object.keys(d.config).length} keys differ`}
        actions={<Checkbox label="Show all keys" checked={allConfig} onChange={(e) => setAllConfig(e.target.checked)} />}
      >
        {configKeys.length ? (
          <Table>
            <THead>
              <TR>
                <TH>Key</TH>
                {d.runs.map((r) => (
                  <TH key={r}>{short(r)}</TH>
                ))}
              </TR>
            </THead>
            <TBody>
              {configKeys.map((k) => (
                <TR key={k} className={cn(d.config_differs.includes(k) && "bg-warning-soft/40")}>
                  <TD className="font-mono text-[12px]">{k}</TD>
                  {d.runs.map((r) => (
                    <TD key={r} className="font-mono text-[12px] break-all">
                      {formatValue(d.config[k]?.[r])}
                    </TD>
                  ))}
                </TR>
              ))}
            </TBody>
          </Table>
        ) : (
          <EmptyState title="Configurations are identical" />
        )}
      </Section>

      <Section title="Environment and data">
        <Table>
          <THead>
            <TR>
              <TH>Run</TH>
              <TH>Code (git)</TH>
              <TH>Python</TH>
              <TH>GPU</TH>
              <TH>Seeds</TH>
              <TH>Datasets</TH>
            </TR>
          </THead>
          <TBody>
            {d.runs.map((r) => {
              const env = d.environment[r];
              return (
                <TR key={r}>
                  <TD>
                    <EntityLink id={r} title={short(r)} mono />
                  </TD>
                  <TD className="font-mono text-[12px]">{shortHash(env?.git ?? "", 10) || "—"}</TD>
                  <TD>{env?.python ?? "—"}</TD>
                  <TD>{env?.gpu?.filter(Boolean).join(", ") || "none recorded"}</TD>
                  <TD className="font-mono text-[12px]">{formatValue(env?.seeds)}</TD>
                  <TD className="font-mono text-[12px]">
                    {(d.datasets[r] ?? []).map((x) => (
                      <div key={x.id}>
                        {x.id} @ {shortHash(x.version ?? "", 8)}
                      </div>
                    ))}
                  </TD>
                </TR>
              );
            })}
          </TBody>
        </Table>
      </Section>
    </div>
  );
}
