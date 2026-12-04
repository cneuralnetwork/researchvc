"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { FileText, GitCompare, Table2, Image as ImageIcon, X } from "lucide-react";
import type { Manuscript, ManuscriptFinding } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatDateTime, shortHash } from "@/lib/format";
import { safeDecode } from "@/lib/entities";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  CommitLink,
  EmptyState,
  EntityLink,
  ErrorState,
  LoadingState,
  MathText,
  Mono,
  PageHeader,
  SeverityBadge,
  useDocumentTitle,
} from "@/components/common";
import { SourceViewer } from "@/components/source-viewer";
import { buildMarkers, type LineMarker } from "@/lib/markers";
import { EvidenceChain } from "@/components/evidence-chain";

export default function ManuscriptWorkspacePage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <Workspace />
    </React.Suspense>
  );
}

function Workspace() {
  const params = useParams<{ id: string }>();
  const id = safeDecode(params.id);
  const { api, base, rev, revKey } = useProject();
  const sp = useSearchParams();
  const router = useRouter();

  const list = useQuery({ queryKey: ["p", api.base, "manuscripts", revKey], queryFn: () => api.manuscripts(rev), enabled: id === "_" });
  React.useEffect(() => {
    if (id === "_" && list.data?.length) router.replace(`${base}/manuscripts/${encodeURIComponent(list.data[0]!.id)}?${sp.toString()}`);
  }, [id, list.data, base, router, sp]);

  const msq = useQuery({ queryKey: ["p", api.base, "manuscript", id, revKey], queryFn: () => api.manuscript(id, rev), enabled: id !== "_" });
  const ms = msq.data;
  const file = sp.get("file") ?? ms?.root ?? "";
  const lineParam = sp.get("line");
  const line = lineParam ? Number(lineParam) : null;
  const content = useQuery({
    queryKey: ["p", api.base, "file", file, revKey],
    queryFn: () => api.file(file, rev),
    enabled: !!file && id !== "_",
  });
  const [sel, setSel] = React.useState<{ line: number; marker: LineMarker } | null>(null);
  const markers = React.useMemo(() => (ms ? buildMarkers(ms, file) : new Map<number, LineMarker[]>()), [ms, file]);
  useDocumentTitle(ms?.title ?? "Manuscript");

  const open = (f: string, l?: number | null) => {
    const q = new URLSearchParams({ file: f });
    if (l) q.set("line", String(l));
    router.replace(`${base}/manuscripts/${encodeURIComponent(id)}?${q.toString()}`, { scroll: false });
  };

  if (id === "_") return list.error ? <ErrorState error={list.error} /> : list.data && !list.data.length ? <EmptyState title="No manuscripts" /> : <LoadingState />;
  if (msq.isLoading) return <LoadingState rows={12} />;
  if (msq.error) return <ErrorState error={msq.error} retry={() => void msq.refetch()} />;
  if (!ms) return null;

  const fileMarkerCount = (f: string) => {
    const m = buildMarkers(ms, f);
    let claims = 0;
    let issues = 0;
    for (const l of m.values())
      for (const x of l) {
        if (x.kind === "claim") claims++;
        else issues++;
      }
    return { claims, issues };
  };
  const totalClaims = Object.values(ms.claims).reduce((a, b) => a + b.length, 0);

  return (
    <div data-testid="manuscript-workspace">
      <PageHeader
        title={<MathText text={ms.title} />}
        meta={
          <>
            <Mono>{ms.id}</Mono>
            <span>
              at <CommitLink oid={ms.commit} />
            </span>
            <span>
              {ms.files.length} files · {ms.sections.length} sections · {totalClaims} claims · {ms.findings.length} open findings
            </span>
          </>
        }
      />
      <Tabs defaultValue="source">
        <TabsList>
          <TabsTrigger value="source">Source</TabsTrigger>
          <TabsTrigger value="versions">Versions</TabsTrigger>
        </TabsList>
        <TabsContent value="source">
          <div className="grid h-[calc(100vh-12rem)] min-h-[480px] grid-cols-[14rem_minmax(0,1fr)] gap-3 xl:grid-cols-[15rem_minmax(0,1fr)_22rem]">
            {/* Document tree */}
            <nav aria-label="Document structure" className="overflow-y-auto rounded-lg border border-border p-2 text-[13px]">
              <h2 className="px-1 pb-1 text-[11px] font-medium text-fg-subtle uppercase">Files</h2>
              <ul className="mb-3 space-y-px">
                {ms.files.map((f) => {
                  const c = fileMarkerCount(f);
                  return (
                    <li key={f}>
                      <button
                        type="button"
                        onClick={() => open(f)}
                        className={cn("flex w-full items-center gap-1.5 rounded px-1.5 py-1 text-left hover:bg-hover", f === file && "bg-hover font-medium")}
                        aria-current={f === file ? "true" : undefined}
                      >
                        <FileText className="size-3.5 shrink-0 text-fg-subtle" aria-hidden />
                        <span className="min-w-0 flex-1 truncate font-mono text-[12px]" title={f}>
                          {f.split("/").pop()}
                        </span>
                        {c.issues ? <span className="rounded bg-stale-soft px-1 text-[10px] text-stale">{c.issues}</span> : null}
                        {c.claims ? <span className="rounded bg-accent-soft px-1 text-[10px] text-accent">{c.claims}</span> : null}
                      </button>
                    </li>
                  );
                })}
              </ul>
              <h2 className="px-1 pb-1 text-[11px] font-medium text-fg-subtle uppercase">Sections</h2>
              <ul className="mb-3 space-y-px">
                {ms.sections.map((s) => (
                  <li key={`${s.file}:${s.line}:${s.title}`}>
                    <button
                      type="button"
                      onClick={() => open(s.file, s.line)}
                      className="flex w-full gap-1.5 rounded px-1.5 py-1 text-left hover:bg-hover"
                      style={{ paddingLeft: 6 + Math.max(0, s.level - 2) * 12 }}
                    >
                      <span className="w-7 shrink-0 font-mono text-[11px] text-fg-subtle">{s.number}</span>
                      <span className="truncate">{s.title}</span>
                    </button>
                  </li>
                ))}
              </ul>
              {ms.floats.length ? (
                <>
                  <h2 className="px-1 pb-1 text-[11px] font-medium text-fg-subtle uppercase">Floats</h2>
                  <ul className="mb-3 space-y-px">
                    {ms.floats.map((f) => (
                      <li key={`${f.file}:${f.line}`}>
                        <button type="button" onClick={() => open(f.file, f.line)} className="flex w-full items-center gap-1.5 rounded px-1.5 py-1 text-left hover:bg-hover">
                          {f.kind === "table" ? <Table2 className="size-3.5 shrink-0 text-fg-subtle" aria-hidden /> : <ImageIcon className="size-3.5 shrink-0 text-fg-subtle" aria-hidden />}
                          <span className="truncate font-mono text-[12px]">{f.label ?? f.kind}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </>
              ) : null}
              <p className="px-1 text-[11px] text-fg-subtle">
                {ms.citations.length} citations · {ms.bibliography.join(", ") || "no bibliography"}
              </p>
              {ms.warnings.length ? (
                <ul className="mt-2 space-y-1 px-1 text-[11px] text-warning">
                  {ms.warnings.map((w, i) => (
                    <li key={i}>{w}</li>
                  ))}
                </ul>
              ) : null}
            </nav>

            {/* Source */}
            <div className="flex min-h-0 flex-col overflow-hidden rounded-lg border border-border">
              <div className="flex items-center gap-2 border-b border-border bg-subtle px-3 py-1.5 text-xs">
                <span className="font-mono">{file}</span>
                {content.data?.size ? <span className="text-fg-subtle">{content.data.size} bytes</span> : null}
                <span className="ml-auto flex items-center gap-2 text-fg-subtle">
                  <span className="inline-flex items-center gap-1">
                    <span className="size-2 rounded-sm bg-accent-soft ring-1 ring-accent" aria-hidden /> claim
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="size-2 rounded-sm bg-stale" aria-hidden /> stale result
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <span className="size-2 rounded-sm bg-danger-soft ring-1 ring-danger" aria-hidden /> finding
                  </span>
                </span>
              </div>
              {ms.abstract && file === ms.root ? (
                <div className="border-b border-border px-3 py-2 text-[13px]">
                  <span className="mr-1 text-xs font-medium text-fg-subtle">Abstract</span>
                  <MathText text={ms.abstract} />
                </div>
              ) : null}
              {content.isLoading ? <LoadingState rows={12} /> : null}
              {content.error ? <ErrorState error={content.error} /> : null}
              {content.data?.text !== undefined ? (
                <SourceViewer
                  text={content.data.text}
                  path={file}
                  markers={markers}
                  highlightLine={line}
                  activeMarker={sel?.marker.id}
                  onMarkerClick={(l, m) => setSel({ line: l, marker: m })}
                />
              ) : content.data?.binary ? (
                <EmptyState title="Binary file">{content.data.download_url ? <a href={content.data.download_url} className="text-accent hover:underline">Download</a> : null}</EmptyState>
              ) : null}
            </div>

            {/* Evidence / finding panel */}
            <aside className="col-span-2 overflow-y-auto rounded-lg border border-border xl:col-span-1" aria-label="Evidence panel" data-testid="evidence-panel">
              {sel ? (
                <MarkerPanel ms={ms} sel={sel} file={file} onClose={() => setSel(null)} />
              ) : (
                <div className="p-3">
                  <h2 className="text-[13px] font-semibold">Evidence</h2>
                  <p className="mt-1 text-[13px] text-fg-muted">
                    Select a marker in the gutter to see the claim&apos;s evidence chain — the run and metric it cites, the dataset version, upstream
                    inputs — or the audit finding on that line.
                  </p>
                  {ms.findings.length ? (
                    <>
                      <h3 className="mt-3 mb-1 text-xs font-medium text-fg-subtle">Open findings in this manuscript</h3>
                      <ul className="space-y-1">
                        {ms.findings.map((f) => (
                          <li key={f.id} className="flex items-start gap-1.5 text-[12px]">
                            <SeverityBadge severity={f.severity} />
                            <span>{f.title}</span>
                          </li>
                        ))}
                      </ul>
                    </>
                  ) : null}
                </div>
              )}
            </aside>
          </div>
        </TabsContent>
        <TabsContent value="versions">
          <Versions id={id} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function MarkerPanel({ ms, sel, file, onClose }: { ms: Manuscript; sel: { line: number; marker: LineMarker }; file: string; onClose: () => void }) {
  const { api, base, rev, revKey } = useProject();
  const isClaim = sel.marker.kind === "claim";
  const claim = useQuery({
    queryKey: ["p", api.base, "entity", sel.marker.id, revKey],
    queryFn: () => api.entity(sel.marker.id, rev),
    enabled: isClaim,
  });
  const lineMarkers = buildMarkers(ms, file).get(sel.line) ?? [];
  const findings = lineMarkers
    .filter((m) => m.kind !== "claim")
    .map((m) => ms.findings.find((f) => f.id === m.id))
    .filter((f): f is ManuscriptFinding => !!f);
  return (
    <div className="p-3">
      <div className="mb-2 flex items-center justify-between">
        <span className="font-mono text-xs text-fg-subtle">
          {file}:{sel.line}
        </span>
        <button type="button" onClick={onClose} className="rounded p-0.5 text-fg-subtle hover:bg-hover" aria-label="Close evidence panel">
          <X className="size-3.5" />
        </button>
      </div>
      {isClaim ? (
        claim.isLoading ? (
          <LoadingState rows={4} />
        ) : claim.error ? (
          <ErrorState error={claim.error} />
        ) : claim.data ? (
          <div className="space-y-3">
            <div>
              <div className="text-[11px] text-fg-subtle">Claim · {String(claim.data.data.category ?? "")}</div>
              <p className="text-[13px] font-medium">
                <MathText text={String(claim.data.data.text ?? claim.data.title)} />
              </p>
              <EntityLink id={claim.data.id} title="Open claim" className="text-xs" />
            </div>
            <EvidenceChain chain={claim.data.evidence_chain ?? []} compact />
          </div>
        ) : null
      ) : null}
      {findings.length ? (
        <div className={cn("space-y-2", isClaim && "mt-3 border-t border-border pt-3")}>
          <h3 className="text-xs font-medium text-fg-subtle">Audit findings on this line</h3>
          {findings.map((f) => (
            <div key={f.id} className={cn("rounded-md border p-2 text-[13px]", f.code === "stale_metric" ? "border-stale/40 bg-stale-soft/50" : "border-border")} data-testid="line-finding">
              <div className="flex items-center gap-1.5">
                <SeverityBadge severity={f.severity} />
                {f.code === "stale_metric" ? <Badge tone="stale">stale result</Badge> : null}
                <Mono className="text-[11px]">{f.code}</Mono>
              </div>
              <p className="mt-1 font-medium">{f.title}</p>
              <p className="mt-0.5 text-fg-muted">{f.explanation}</p>
              <Link href={`${base}/audit#${f.id}`} className="mt-1 inline-block text-xs text-accent hover:underline">
                View in audit →
              </Link>
            </div>
          ))}
          <p className="text-[11px] text-fg-subtle">Findings mark places to check; they are not judgments about research integrity.</p>
        </div>
      ) : null}
    </div>
  );
}

function Versions({ id }: { id: string }) {
  const { api, base } = useProject();
  const router = useRouter();
  const h = useQuery({ queryKey: ["p", api.base, "ms-history", id], queryFn: () => api.manuscriptHistory(id) });
  const [a, setA] = React.useState<string | null>(null);
  const [b, setB] = React.useState<string | null>(null);
  const versions = h.data ?? [];
  const effA = a ?? versions[1]?.commit ?? null;
  const effB = b ?? versions[0]?.commit ?? null;
  if (h.isLoading) return <LoadingState rows={5} />;
  if (h.error) return <ErrorState error={h.error} />;
  if (!versions.length) return <EmptyState title="No version history" />;
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-[13px] text-fg-muted">Commits that changed this manuscript. Pick a base (A) and a target (B) to compare.</p>
        <Button
          size="sm"
          variant="primary"
          disabled={!effA || !effB || effA === effB}
          onClick={() => router.push(`${base}/manuscripts/${encodeURIComponent(id)}/diff?a=${effA}&b=${effB}`)}
          data-testid="ms-compare"
        >
          <GitCompare /> Compare A → B
        </Button>
      </div>
      <ol className="relative ml-2 border-l border-border" data-testid="ms-timeline">
        {versions.map((v) => (
          <li key={v.commit} className="relative pb-4 pl-5">
            <span className="absolute top-1.5 -left-[5px] size-2.5 rounded-full border-2 border-bg bg-accent" aria-hidden />
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium">{v.message}</span>
              <CommitLink oid={v.commit} />
            </div>
            <div className="text-xs text-fg-subtle">
              {v.author} · {formatDateTime(v.created_at)} · {v.sections} sections · {v.files} files
            </div>
            <div className="mt-1 flex gap-3 text-xs">
              <label className="inline-flex items-center gap-1">
                <input type="radio" name="ms-a" checked={effA === v.commit} onChange={() => setA(v.commit)} /> A (base)
              </label>
              <label className="inline-flex items-center gap-1">
                <input type="radio" name="ms-b" checked={effB === v.commit} onChange={() => setB(v.commit)} /> B (target)
              </label>
              <span className="font-mono text-fg-subtle">{shortHash(v.commit)}</span>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
