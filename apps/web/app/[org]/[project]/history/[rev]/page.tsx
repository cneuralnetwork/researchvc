"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Eye, GitCompare } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { formatDateTime, shortHash } from "@/lib/format";
import { safeDecode } from "@/lib/entities";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { CommitLink, EmptyState, EntityLink, ErrorState, KeyValue, LoadingState, Mono, PageHeader, Section, useDocumentTitle } from "@/components/common";

export default function CommitPage() {
  const params = useParams<{ rev: string }>();
  const rev = safeDecode(params.rev);
  const { api, base, setRev } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "commit", rev], queryFn: () => api.commit(rev) });
  useDocumentTitle(`Commit ${shortHash(rev)}`);

  if (q.isLoading) return <LoadingState rows={10} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const c = q.data;
  if (!c) return null;
  const subject = c.message.trim().split("\n")[0];
  const body = c.message.trim().split("\n").slice(1).join("\n").trim();
  const files = c.files;
  const fileRows: [string, string][] = [
    ...files.added.map((p) => ["A", p] as [string, string]),
    ...files.modified.map((p) => ["M", p] as [string, string]),
    ...files.removed.map((p) => ["D", p] as [string, string]),
  ];
  const r = c.research;

  return (
    <div data-testid="commit-detail">
      <PageHeader
        title={subject}
        meta={
          <>
            <Mono>{c.oid}</Mono>
            <span>
              {c.author.name} · {formatDateTime(c.created_at)}
            </span>
          </>
        }
        actions={
          <>
            {c.parents[0] ? (
              <Button size="sm" asChild>
                <Link href={`${base}/compare?a=${c.parents[0]}&b=${c.oid}`}>
                  <GitCompare /> Semantic diff vs parent
                </Link>
              </Button>
            ) : null}
            <Button size="sm" onClick={() => setRev(c.oid)} title="Browse every page as of this commit">
              <Eye /> View project at this commit
            </Button>
          </>
        }
      />
      {body ? <pre className="mb-4 rounded-md border border-border bg-subtle p-3 font-sans text-[13px] whitespace-pre-wrap">{body}</pre> : null}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Section
            title="Research changes"
            description={`${r.added.length} added · ${r.modified.length} modified · ${r.removed.length} removed · ${r.edges_added.length} edges added · ${r.edges_removed.length} removed`}
          >
            {r.added.length + r.modified.length + r.removed.length === 0 && !r.edges_added.length && !r.edges_removed.length ? (
              <EmptyState title="No research entities changed in this commit" />
            ) : (
              <ul className="divide-y divide-border">
                {r.added.map((id) => (
                  <li key={`a${id}`} className="flex items-center gap-2 px-3 py-1.5">
                    <Badge tone="success">added</Badge>
                    <EntityLink id={id} showType />
                  </li>
                ))}
                {r.modified.map((id) => (
                  <li key={`m${id}`} className="flex items-center gap-2 px-3 py-1.5">
                    <Badge tone="warning">modified</Badge>
                    <EntityLink id={id} showType />
                  </li>
                ))}
                {r.removed.map((id) => (
                  <li key={`r${id}`} className="flex items-center gap-2 px-3 py-1.5">
                    <Badge tone="danger">removed</Badge>
                    <span className="font-mono text-[12px]">{id}</span>
                  </li>
                ))}
                {r.edges_added.length || r.edges_removed.length ? (
                  <li className="px-3 py-1.5">
                    <details>
                      <summary className="cursor-pointer text-[13px] text-fg-muted">
                        Edge changes ({r.edges_added.length + r.edges_removed.length})
                      </summary>
                      <ul className="mt-1 space-y-0.5 font-mono text-[11px]">
                        {r.edges_added.map((e) => (
                          <li key={`ea${e}`} className="text-success">
                            + {e}
                          </li>
                        ))}
                        {r.edges_removed.map((e) => (
                          <li key={`er${e}`} className="text-danger">
                            − {e}
                          </li>
                        ))}
                      </ul>
                    </details>
                  </li>
                ) : null}
              </ul>
            )}
          </Section>
          <Section title="Files" description={`${files.added.length} added · ${files.modified.length} modified · ${files.removed.length} removed`}>
            {fileRows.length ? (
              <ul className="divide-y divide-border">
                {fileRows.map(([k, p]) => (
                  <li key={`${k}${p}`} className="flex items-center gap-2 px-3 py-1 text-[12px]">
                    <span className={k === "A" ? "w-4 font-mono text-success" : k === "D" ? "w-4 font-mono text-danger" : "w-4 font-mono text-warning"}>{k}</span>
                    <span className="font-mono">{p}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState title="No file changes" />
            )}
          </Section>
        </div>
        <Section title="Details">
          <div className="p-3">
            <KeyValue
              items={[
                ["Parents", c.parents.length ? <span className="flex flex-wrap gap-2">{c.parents.map((p) => <CommitLink key={p} oid={p} />)}</span> : "root commit"],
                ["Type", c.parents.length > 1 ? "merge" : "commit"],
                ["Experiments", c.experiment_refs.length],
                ["Artifacts", c.artifact_versions.length],
                ["Manifest", <Mono key="m">{shortHash(c.manifest, 12)}</Mono>],
                ["Graph snapshot", <Mono key="g">{shortHash(c.graph_snapshot, 12)}</Mono>],
                [
                  "Code",
                  c.code_refs.length ? (
                    <ul key="c">
                      {c.code_refs.map((cr, i) => (
                        <li key={i}>
                          <Mono>{shortHash(cr.commit ?? "", 10)}</Mono> {cr.repository ? <span className="text-fg-subtle">({cr.repository})</span> : null}{" "}
                          {cr.dirty ? <Badge tone="warning">dirty</Badge> : null}
                        </li>
                      ))}
                    </ul>
                  ) : (
                    "—"
                  ),
                ],
              ]}
            />
          </div>
        </Section>
      </div>
    </div>
  );
}
