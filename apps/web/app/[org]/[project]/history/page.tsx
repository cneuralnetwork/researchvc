"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useInfiniteQuery } from "@tanstack/react-query";
import { GitCompare, GitMerge } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { computeLanes } from "@/lib/commit-graph";
import { formatDateTime, relativeTime, shortHash } from "@/lib/format";
import { commitHref } from "@/lib/entities";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LaneCell } from "@/components/commit-lanes";
import { EmptyProjectNotice, ErrorState, LoadingState, PageHeader, RefBadge, useDocumentTitle } from "@/components/common";

const ROW_H = 44;

export default function HistoryPage() {
  useDocumentTitle("Research history");
  const { api, base, rev, revKey, info } = useProject();
  const router = useRouter();
  const [selected, setSelected] = React.useState<string[]>([]);

  const q = useInfiniteQuery({
    queryKey: ["p", api.base, "commits", revKey],
    queryFn: ({ pageParam }) => api.commits(rev, pageParam, 50),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last.next_cursor,
  });

  const commits = React.useMemo(() => q.data?.pages.flatMap((p) => p.items) ?? [], [q.data]);
  const lanes = React.useMemo(() => computeLanes(commits.map((c) => ({ oid: c.oid, parents: c.parents ?? [] }))), [commits]);

  const toggle = (oid: string) =>
    setSelected((s) => (s.includes(oid) ? s.filter((x) => x !== oid) : s.length >= 2 ? [s[1] as string, oid] : [...s, oid]));

  const compare = () => {
    if (selected.length !== 2) return;
    // order as older → newer by position in the list (list is newest first)
    const [x, y] = selected as [string, string];
    const ix = commits.findIndex((c) => c.oid === x);
    const iy = commits.findIndex((c) => c.oid === y);
    const [a, b] = ix > iy ? [x, y] : [y, x];
    router.push(`${base}/compare?a=${a}&b=${b}`);
  };

  if (q.isLoading) return <LoadingState rows={12} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;

  return (
    <div>
      <PageHeader
        title="Research history"
        description="Every commit is an immutable research state: files, experiments, datasets, claims and the graph."
        meta={
          <span>
            showing <span className="font-mono">{rev ?? info?.default_branch ?? "default branch"}</span> · {commits.length}
            {q.hasNextPage ? "+" : ""} commits
          </span>
        }
        actions={
          <>
            <span className="text-xs text-fg-subtle">{selected.length}/2 selected</span>
            <Button size="sm" variant="primary" disabled={selected.length !== 2} onClick={compare} data-testid="compare-selected">
              <GitCompare /> Compare
            </Button>
          </>
        }
      />
      {commits.length === 0 ? (
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      ) : (
        <div className="overflow-hidden rounded-lg border border-border" role="table" aria-label="Commits" data-testid="commit-list">
          {commits.map((c, i) => {
            const row = lanes.rows[i]!;
            const isSel = selected.includes(c.oid);
            const parents = c.parents ?? [];
            return (
              <div
                key={c.oid}
                role="row"
                className={cn("flex items-stretch border-b border-border last:border-0 hover:bg-subtle", isSel && "bg-accent-soft/60")}
                style={{ height: ROW_H }}
                data-testid="commit-row"
              >
                <div role="cell" className="flex items-center pl-2">
                  <input
                    type="checkbox"
                    checked={isSel}
                    onChange={() => toggle(c.oid)}
                    aria-label={`Select commit ${shortHash(c.oid)} for comparison`}
                    className="size-3.5 accent-[var(--accent)]"
                  />
                </div>
                <div role="cell" className="pl-1">
                  <LaneCell row={row} width={lanes.maxWidth} height={ROW_H} />
                </div>
                <div role="cell" className="flex min-w-0 flex-1 flex-col justify-center pr-3 pl-1">
                  <div className="flex min-w-0 items-center gap-2">
                    <Link href={commitHref(base, c.oid)} className="truncate font-medium hover:text-accent hover:underline">
                      {c.subject || "(no message)"}
                    </Link>
                    {parents.length > 1 ? (
                      <Badge tone="outline" title={`Merge of ${parents.map((p) => shortHash(p)).join(" and ")}`}>
                        <GitMerge className="size-3" aria-hidden /> merge
                      </Badge>
                    ) : null}
                    {c.refs?.map((r) => <RefBadge key={r} refName={r} />)}
                    {c.indexing ? <Badge tone="info">indexing</Badge> : null}
                  </div>
                  <div className="flex items-center gap-2 text-xs text-fg-subtle">
                    <span>{c.author?.name}</span>
                    <span title={formatDateTime(c.created_at)}>{relativeTime(c.created_at)}</span>
                    {c.n_experiments ? <span>{c.n_experiments} runs</span> : null}
                    {c.research_changes?.length ? <span>{c.research_changes.length} research changes</span> : null}
                    {"modified" in c.files_changed ? (
                      <span>
                        files +{c.files_changed.added} ~{c.files_changed.modified} −{c.files_changed.removed}
                      </span>
                    ) : null}
                  </div>
                </div>
                <div role="cell" className="hidden items-center gap-1 pr-3 font-mono text-[12px] text-fg-subtle sm:flex">
                  {parents.length > 1 ? (
                    <span title="parents" className="text-[11px]">
                      {parents.map((p) => shortHash(p, 7)).join(" + ")} →
                    </span>
                  ) : null}
                  <Link href={commitHref(base, c.oid)} className="text-accent hover:underline">
                    {shortHash(c.oid)}
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
      {q.hasNextPage ? (
        <div className="mt-3 flex justify-center">
          <Button size="sm" onClick={() => void q.fetchNextPage()} disabled={q.isFetchingNextPage}>
            {q.isFetchingNextPage ? "Loading…" : "Load older commits"}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
