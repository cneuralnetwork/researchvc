"use client";

import * as React from "react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { safeDecode } from "@/lib/entities";
import { shortHash } from "@/lib/format";
import { NativeSelect } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState, LoadingState, PageHeader, Section, useDocumentTitle } from "@/components/common";
import { ManuscriptDiffView } from "@/components/semantic-diff";

const MonacoDiff = dynamic(() => import("@/components/monaco-diff"), {
  ssr: false,
  loading: () => <Skeleton className="h-[32rem] w-full" />,
});

export default function ManuscriptDiffPage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <MsDiff />
    </React.Suspense>
  );
}

function MsDiff() {
  const params = useParams<{ id: string }>();
  const id = safeDecode(params.id);
  const sp = useSearchParams();
  const a = sp.get("a") ?? "";
  const b = sp.get("b") ?? "";
  const { api, base } = useProject();
  useDocumentTitle("Manuscript diff");
  const diff = useQuery({ queryKey: ["p", api.base, "ms-diff", id, a, b], queryFn: () => api.manuscriptDiff(id, a, b), enabled: !!a && !!b });
  const msB = useQuery({ queryKey: ["p", api.base, "manuscript", id, b], queryFn: () => api.manuscript(id, b), enabled: !!b });
  const files = msB.data?.files ?? [];
  const changedFiles = React.useMemo(() => {
    const s = new Set<string>();
    diff.data?.sentences?.forEach((x) => x.file && s.add(x.file));
    return s;
  }, [diff.data]);
  const [file, setFile] = React.useState<string | null>(null);
  const effFile = file ?? [...changedFiles][0] ?? files[0] ?? null;
  const raw = useQuery({
    queryKey: ["p", api.base, "file-diff", effFile, a, b],
    queryFn: () => api.fileDiff(effFile!, a, b),
    enabled: !!effFile && !!a && !!b,
  });

  if (!a || !b) return <EmptyState title="Choose two versions to compare from the manuscript's Versions tab" />;
  return (
    <div className="space-y-4">
      <PageHeader
        title="Manuscript diff"
        description={
          <>
            <span className="font-mono">{shortHash(a)}</span> → <span className="font-mono">{shortHash(b)}</span> ·{" "}
            <Link href={`${base}/manuscripts/${encodeURIComponent(id)}`} className="text-accent hover:underline">
              back to workspace
            </Link>
          </>
        }
      />
      {diff.isLoading ? <LoadingState rows={8} /> : null}
      {diff.error ? <ErrorState error={diff.error} /> : null}
      {diff.data ? <ManuscriptDiffView diff={diff.data} manuscriptId={id} /> : null}
      <Section
        title="Raw source diff"
        actions={
          files.length ? (
            <>
              <label htmlFor="raw-file" className="sr-only">
                File
              </label>
              <NativeSelect id="raw-file" className="h-7 w-64 font-mono text-xs" value={effFile ?? ""} onChange={(e) => setFile(e.target.value)}>
                {files.map((f) => (
                  <option key={f} value={f}>
                    {changedFiles.has(f) ? "● " : ""}
                    {f}
                  </option>
                ))}
              </NativeSelect>
            </>
          ) : null
        }
      >
        {raw.isLoading ? <Skeleton className="h-[32rem] w-full" /> : null}
        {raw.error ? <ErrorState error={raw.error} /> : null}
        {raw.data ? (
          raw.data.old === raw.data.new ? (
            <EmptyState title="No changes in this file" />
          ) : (
            <MonacoDiff original={raw.data.old} modified={raw.data.new} path={raw.data.path} />
          )
        ) : null}
      </Section>
    </div>
  );
}
