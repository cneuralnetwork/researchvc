"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, ArrowUpDown, GitCompare } from "lucide-react";
import type { ExperimentRow } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatDateTime, formatDuration, formatMetric, relativeTime, shortHash } from "@/lib/format";
import { entityHref } from "@/lib/entities";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Checkbox, Input, NativeSelect } from "@/components/ui/input";
import { EmptyProjectNotice, EmptyState, ErrorState, LoadingState, PageHeader, StatusBadge, useDocumentTitle } from "@/components/common";

type SortKey = "name" | "status" | "group" | "started_at" | "wall_seconds" | `m:${string}`;

function sortValue(r: ExperimentRow, k: SortKey): string | number | null {
  if (k.startsWith("m:")) return r.metrics[k.slice(2)] ?? null;
  if (k === "wall_seconds") return r.wall_seconds;
  const v = r[k as "name" | "status" | "group" | "started_at"];
  return v ?? null;
}

type SortState = { key: SortKey; dir: 1 | -1 };

function SortHeader({
  k,
  sort,
  onSort,
  children,
  className,
}: {
  k: SortKey;
  sort: SortState;
  onSort: (s: SortState) => void;
  children: React.ReactNode;
  className?: string;
}) {
  const active = sort.key === k;
  return (
    <th
      className={cn("h-8 border-b border-border px-2.5 text-left text-xs font-medium whitespace-nowrap text-fg-muted", className)}
      aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
    >
      <button type="button" className="inline-flex items-center gap-1 hover:text-fg" onClick={() => onSort({ key: k, dir: active ? ((-sort.dir) as 1 | -1) : -1 })}>
        {children}
        {active ? sort.dir === 1 ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" /> : <ArrowUpDown className="size-3 opacity-40" />}
      </button>
    </th>
  );
}

export default function ExperimentsPage() {
  useDocumentTitle("Experiments");
  const { api, base, rev, revKey } = useProject();
  const router = useRouter();
  const q = useQuery({ queryKey: ["p", api.base, "experiments", revKey], queryFn: () => api.experiments(rev) });
  const [status, setStatus] = React.useState("");
  const [group, setGroup] = React.useState("");
  const [name, setName] = React.useState("");
  const [grouped, setGrouped] = React.useState(true);
  const [sort, setSort] = React.useState<SortState>({ key: "started_at", dir: -1 });
  const [selected, setSelected] = React.useState<Set<string>>(new Set());

  const rows = React.useMemo(() => q.data ?? [], [q.data]);
  const statuses = [...new Set(rows.map((r) => r.status).filter(Boolean))] as string[];
  const groups = [...new Set(rows.map((r) => r.group).filter(Boolean))] as string[];
  const metricKeys = React.useMemo(() => {
    const s = new Set<string>();
    rows.forEach((r) => Object.keys(r.metrics).forEach((k) => s.add(k)));
    return [...s].sort();
  }, [rows]);

  const filtered = React.useMemo(() => {
    const nl = name.trim().toLowerCase();
    const f = rows.filter(
      (r) =>
        (!status || r.status === status) &&
        (!group || r.group === group) &&
        (!nl || (r.name ?? "").toLowerCase().includes(nl) || r.id.toLowerCase().includes(nl)),
    );
    return [...f].sort((a, b) => {
      const x = sortValue(a, sort.key);
      const y = sortValue(b, sort.key);
      if (x === y) return 0;
      if (x === null) return 1;
      if (y === null) return -1;
      return (x < y ? -1 : 1) * sort.dir;
    });
  }, [rows, status, group, name, sort]);

  const sections = React.useMemo(() => {
    if (!grouped) return [{ key: "", rows: filtered }];
    const m = new Map<string, ExperimentRow[]>();
    filtered.forEach((r) => {
      const k = r.group ?? "(ungrouped)";
      m.set(k, [...(m.get(k) ?? []), r]);
    });
    return [...m.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([key, rs]) => ({ key, rows: rs }));
  }, [filtered, grouped]);

  const toggle = (id: string) =>
    setSelected((s) => {
      const n = new Set(s);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });

  if (q.isLoading) return <LoadingState rows={12} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;

  return (
    <div>
      <PageHeader
        title="Experiments"
        description="Recorded runs with their configuration, metrics, data versions and environment."
        meta={
          <span>
            {filtered.length} of {rows.length} runs · {rows.filter((r) => r.status === "failed").length} failed
          </span>
        }
        actions={
          <Button
            size="sm"
            variant="primary"
            disabled={selected.size < 1}
            onClick={() => router.push(`${base}/experiments/compare?runs=${[...selected].map(encodeURIComponent).join(",")}`)}
            data-testid="compare-runs"
          >
            <GitCompare /> Compare {selected.size ? `(${selected.size})` : ""}
          </Button>
        }
      />
      {rows.length === 0 ? (
        <div className="rounded-lg border border-border">
          {q.data ? <EmptyProjectNotice /> : <EmptyState title="No runs" />}
        </div>
      ) : (
        <>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <Input className="h-7 w-56 text-xs" placeholder="Filter by name or id" aria-label="Filter by name or id" value={name} onChange={(e) => setName(e.target.value)} />
            <NativeSelect className="h-7 w-36 text-xs" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              {statuses.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </NativeSelect>
            <NativeSelect className="h-7 w-40 text-xs" value={group} onChange={(e) => setGroup(e.target.value)} aria-label="Filter by group">
              <option value="">All groups</option>
              {groups.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </NativeSelect>
            <Checkbox label="Group by group" checked={grouped} onChange={(e) => setGrouped(e.target.checked)} />
            {selected.size ? (
              <Button size="sm" variant="ghost" onClick={() => setSelected(new Set())}>
                Clear selection
              </Button>
            ) : null}
          </div>
          <div className="overflow-x-auto rounded-lg border border-border">
            <table className="w-full border-collapse text-[13px]" data-testid="experiments-table">
              <thead className="bg-subtle">
                <tr>
                  <th className="h-8 w-8 border-b border-border px-2.5">
                    <span className="sr-only">Select</span>
                  </th>
                  <SortHeader sort={sort} onSort={setSort} k="name">Run</SortHeader>
                  <SortHeader sort={sort} onSort={setSort} k="status">Status</SortHeader>
                  {!grouped ? <SortHeader sort={sort} onSort={setSort} k="group">Group</SortHeader> : null}
                  {metricKeys.map((m) => (
                    <SortHeader sort={sort} onSort={setSort} key={m} k={`m:${m}`} className="text-right">
                      <span className="font-mono">{m}</span>
                    </SortHeader>
                  ))}
                  <th className="h-8 border-b border-border px-2.5 text-left text-xs font-medium text-fg-muted">Data</th>
                  <SortHeader sort={sort} onSort={setSort} k="wall_seconds">Wall</SortHeader>
                  <SortHeader sort={sort} onSort={setSort} k="started_at">Started</SortHeader>
                </tr>
              </thead>
              <tbody>
                {sections.map((sec) => (
                  <React.Fragment key={sec.key}>
                    {grouped ? (
                      <tr className="bg-subtle/60">
                        <td colSpan={6 + metricKeys.length} className="border-b border-border px-2.5 py-1 text-xs font-medium">
                          {sec.key} <span className="font-normal text-fg-subtle">· {sec.rows.length} runs</span>
                        </td>
                      </tr>
                    ) : null}
                    {sec.rows.map((r) => {
                      const stale = r.datasets.some((d) => !d.current);
                      return (
                        <tr key={r.id} className={cn("border-b border-border last:border-0 hover:bg-subtle", selected.has(r.id) && "bg-accent-soft/50")} data-testid="experiment-row">
                          <td className="px-2.5 py-1.5">
                            <input type="checkbox" className="size-3.5 accent-[var(--accent)]" checked={selected.has(r.id)} onChange={() => toggle(r.id)} aria-label={`Select ${r.id}`} />
                          </td>
                          <td className="px-2.5 py-1.5 whitespace-nowrap">
                            <Link href={entityHref(base, r.id)} className="text-accent hover:underline">
                              {r.name}
                            </Link>{" "}
                            <span className="font-mono text-[11px] text-fg-subtle">{r.id.slice(r.id.lastIndexOf("-") + 1)}</span>
                            {r.seeds && "config.seed" in r.seeds ? <span className="ml-1.5 text-[11px] text-fg-subtle">seed {String(r.seeds["config.seed"])}</span> : null}
                          </td>
                          <td className="px-2.5 py-1.5">
                            <StatusBadge status={r.status} />
                          </td>
                          {!grouped ? <td className="px-2.5 py-1.5">{r.group}</td> : null}
                          {metricKeys.map((m) => (
                            <td key={m} className="tabular px-2.5 py-1.5 text-right font-mono text-[12px]">
                              {formatMetric(r.metrics[m])}
                            </td>
                          ))}
                          <td className="px-2.5 py-1.5 whitespace-nowrap">
                            {stale ? (
                              <Badge tone="stale" title="Uses a previous version of a dataset">
                                previous version
                              </Badge>
                            ) : r.datasets.length ? (
                              <span className="text-xs text-fg-subtle">current</span>
                            ) : (
                              <span className="text-xs text-fg-subtle">—</span>
                            )}
                          </td>
                          <td className="tabular px-2.5 py-1.5 text-xs whitespace-nowrap text-fg-muted">{formatDuration(r.wall_seconds)}</td>
                          <td className="px-2.5 py-1.5 text-xs whitespace-nowrap text-fg-subtle" title={formatDateTime(r.started_at)}>
                            {relativeTime(r.started_at)}
                            {r.git ? <span className="ml-1.5 font-mono">{shortHash(r.git, 7)}</span> : null}
                          </td>
                        </tr>
                      );
                    })}
                  </React.Fragment>
                ))}
                {filtered.length === 0 ? (
                  <tr>
                    <td colSpan={6 + metricKeys.length}>
                      <EmptyState title="No runs match these filters" />
                    </td>
                  </tr>
                ) : null}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
