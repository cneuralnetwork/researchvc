"use client";

import * as React from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeftRight } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CommitLink, EmptyState, ErrorState, LoadingState, PageHeader, useDocumentTitle } from "@/components/common";
import { SemanticDiffView } from "@/components/semantic-diff";

export default function ComparePage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <Compare />
    </React.Suspense>
  );
}

function Compare() {
  useDocumentTitle("Compare");
  const { api, base } = useProject();
  const router = useRouter();
  const sp = useSearchParams();
  const a = sp.get("a") ?? "";
  const b = sp.get("b") ?? "";
  const [fa, setFa] = React.useState(a);
  const [fb, setFb] = React.useState(b);
  React.useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- sync form with URL
    setFa(a);
    setFb(b);
  }, [a, b]);

  const branches = useQuery({ queryKey: ["p", api.base, "branches"], queryFn: () => api.branches() });
  const releases = useQuery({ queryKey: ["p", api.base, "releases"], queryFn: () => api.releases() });
  const diff = useQuery({ queryKey: ["p", api.base, "compare", a, b], queryFn: () => api.compare(a, b), enabled: !!a && !!b });

  const go = (x: string, y: string) => router.push(`${base}/compare?a=${encodeURIComponent(x)}&b=${encodeURIComponent(y)}`);

  return (
    <div>
      <PageHeader
        title="Compare research states"
        description="Semantic comparison of two commits, branches or releases: what changed in experiments, data, claims and the manuscript — not just files."
      />
      <form
        className="mb-4 flex flex-wrap items-end gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (fa && fb) go(fa.trim(), fb.trim());
        }}
      >
        <div>
          <label htmlFor="cmp-a" className="mb-1 block text-xs text-fg-muted">
            Base (a)
          </label>
          <Input id="cmp-a" list="cmp-revs" value={fa} onChange={(e) => setFa(e.target.value)} className="w-72 font-mono" placeholder="commit, branch or release" required />
        </div>
        <Button size="sm" aria-label="Swap" title="Swap" onClick={() => go(fb, fa)} disabled={!fa || !fb}>
          <ArrowLeftRight />
        </Button>
        <div>
          <label htmlFor="cmp-b" className="mb-1 block text-xs text-fg-muted">
            Compare (b)
          </label>
          <Input id="cmp-b" list="cmp-revs" value={fb} onChange={(e) => setFb(e.target.value)} className="w-72 font-mono" placeholder="commit, branch or release" required />
        </div>
        <datalist id="cmp-revs">
          {branches.data?.map((x) => <option key={`b${x.name}`} value={x.name} />)}
          {releases.data?.map((x) => <option key={`r${x.name}`} value={x.commit} label={`release ${x.name}`} />)}
        </datalist>
        <Button type="submit" variant="primary">
          Compare
        </Button>
      </form>
      {!a || !b ? (
        <div className="rounded-lg border border-border">
          <EmptyState title="Choose two states to compare">Select two commits in Research History, or enter branch names, release commits or commit ids above.</EmptyState>
        </div>
      ) : diff.isLoading ? (
        <LoadingState rows={10} label="Computing semantic diff…" />
      ) : diff.error ? (
        <ErrorState error={diff.error} retry={() => void diff.refetch()} />
      ) : diff.data ? (
        <>
          <p className="mb-3 text-xs text-fg-subtle">
            <span className="font-mono">{diff.data.from}</span> → <span className="font-mono">{diff.data.to}</span>
            {diff.data.merge_base ? (
              <>
                {" "}
                · merge base <CommitLink oid={diff.data.merge_base} />
              </>
            ) : null}
          </p>
          <SemanticDiffView diff={diff.data} />
        </>
      ) : null}
    </div>
  );
}
