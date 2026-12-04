"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyProjectNotice, EmptyState, ErrorState, LoadingState, PageHeader, useDocumentTitle } from "@/components/common";

export default function ManuscriptsPage() {
  return (
    <React.Suspense fallback={<LoadingState />}>
      <Manuscripts />
    </React.Suspense>
  );
}

function Manuscripts() {
  useDocumentTitle("Manuscripts");
  const { api, base, rev, revKey, info } = useProject();
  const sp = useSearchParams();
  const router = useRouter();
  const q = useQuery({ queryKey: ["p", api.base, "manuscripts", revKey], queryFn: () => api.manuscripts(rev) });
  const file = sp.get("file");

  // Deep link "?file=&line=" without a manuscript id → open the first manuscript.
  React.useEffect(() => {
    if (file && q.data?.length) {
      const first = q.data[0]!;
      router.replace(`${base}/manuscripts/${encodeURIComponent(first.id)}?${sp.toString()}`);
    }
  }, [file, q.data, base, router, sp]);

  if (q.isLoading) return <LoadingState rows={4} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const rows = q.data ?? [];
  return (
    <div>
      <PageHeader title="Manuscripts" description="Papers tracked in this project, parsed into sections, claims, tables and citations." />
      <div className="rounded-lg border border-border">
        {rows.length === 0 ? (
          info?.commits === 0 ? (
            <EmptyProjectNotice />
          ) : (
            <EmptyState title="No manuscripts registered">Register a manuscript with <code className="font-mono">rvc manuscript add</code> and push.</EmptyState>
          )
        ) : (
          <Table>
            <THead>
              <TR>
                <TH>Title</TH>
                <TH>Root file</TH>
                <TH>Format</TH>
                <TH>Venue</TH>
              </TR>
            </THead>
            <TBody>
              {rows.map((m) => (
                <TR key={m.id}>
                  <TD>
                    <Link href={`${base}/manuscripts/${encodeURIComponent(m.id)}`} className="font-medium text-accent hover:underline">
                      {m.title}
                    </Link>
                  </TD>
                  <TD className="font-mono text-[12px]">{m.root}</TD>
                  <TD>{m.format}</TD>
                  <TD>{m.venue ?? "—"}</TD>
                </TR>
              ))}
            </TBody>
          </Table>
        )}
      </div>
    </div>
  );
}
