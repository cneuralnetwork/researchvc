"use client";

import * as React from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { HYPOTHESIS_STATES, type EntitySummary, type MutationOp } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatDateTime } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Field, NativeSelect } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyProjectNotice, EmptyState, EntityLink, ErrorState, LoadingState, PageHeader, StatusBadge, useDocumentTitle } from "@/components/common";
import { MutationDialog } from "@/components/mutation-dialog";

type HistoryItem = { status: string; at: string; reason?: string };

export default function HypothesesPage() {
  useDocumentTitle("Hypotheses");
  const { api, rev, revKey, can } = useProject();
  const q = useQuery({ queryKey: ["p", api.base, "entities", "hypothesis", revKey], queryFn: () => api.entities("hypothesis", rev) });
  const details = useQueries({
    queries: (q.data ?? []).map((h) => ({
      queryKey: ["p", api.base, "entity", h.id, revKey],
      queryFn: () => api.entity(h.id, rev),
    })),
  });
  const [changing, setChanging] = React.useState<EntitySummary | null>(null);
  const [newStatus, setNewStatus] = React.useState("");
  const [mutation, setMutation] = React.useState<{ ops: MutationOp[]; message: string } | null>(null);

  if (q.isLoading) return <LoadingState rows={6} />;
  if (q.error) return <ErrorState error={q.error} retry={() => void q.refetch()} />;
  const rows = q.data ?? [];

  return (
    <div>
      <PageHeader title="Hypotheses" description="What the project set out to test, how each hypothesis's status evolved, and which runs bear on it." />
      {rows.length === 0 ? (
        <div className="rounded-lg border border-border">
          <EmptyProjectNotice />
        </div>
      ) : (
        <div className="space-y-3" data-testid="hypotheses">
          {rows.map((h, i) => {
            const det = details[i]?.data;
            const history = ((h.data.status_history as HistoryItem[] | undefined) ?? []).slice().reverse();
            const linked = det?.in_edges.filter((e) => ["TESTS", "SUPPORTS", "CONTRADICTS"].includes(e.type)) ?? [];
            return (
              <article key={h.id} className="rounded-lg border border-border" id={h.id}>
                <header className="flex flex-wrap items-start justify-between gap-2 border-b border-border px-3 py-2">
                  <div className="min-w-0">
                    <h2 className="text-[14px] font-semibold">{h.title}</h2>
                    {h.data.statement ? <p className="text-[13px] text-fg-muted">{String(h.data.statement)}</p> : null}
                    {h.data.rationale ? <p className="text-xs text-fg-subtle">Rationale: {String(h.data.rationale)}</p> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={h.status} />
                    {can("researcher") ? (
                      <Button
                        size="sm"
                        onClick={() => {
                          setChanging(h);
                          setNewStatus(h.status ?? "proposed");
                        }}
                      >
                        Change status
                      </Button>
                    ) : null}
                  </div>
                </header>
                <div className="grid gap-4 p-3 md:grid-cols-2">
                  <div>
                    <h3 className="mb-1 text-xs font-medium text-fg-subtle">Status history</h3>
                    {history.length ? (
                      <ol className="relative ml-1.5 border-l border-border">
                        {history.map((s, j) => (
                          <li key={j} className="relative pb-2 pl-4">
                            <span className="absolute top-1.5 -left-[4px] size-2 rounded-full bg-border-strong" aria-hidden />
                            <div className="flex items-center gap-2">
                              <StatusBadge status={s.status} />
                              <span className="text-xs text-fg-subtle">{formatDateTime(s.at)}</span>
                            </div>
                            {s.reason ? <p className="text-[12px] text-fg-muted">{s.reason}</p> : null}
                          </li>
                        ))}
                      </ol>
                    ) : (
                      <p className="text-[13px] text-fg-subtle">No status changes recorded.</p>
                    )}
                  </div>
                  <div>
                    <h3 className="mb-1 text-xs font-medium text-fg-subtle">Linked runs</h3>
                    {details[i]?.isLoading ? (
                      <LoadingState rows={2} />
                    ) : linked.length ? (
                      <ul className="space-y-1">
                        {linked.map((e) => (
                          <li key={e.key} className="flex items-center gap-2 text-[13px]">
                            <Badge tone={e.type === "CONTRADICTS" ? "danger" : e.type === "SUPPORTS" ? "success" : "outline"} className="font-mono">
                              {e.type}
                            </Badge>
                            <EntityLink id={e.source} mono />
                          </li>
                        ))}
                      </ul>
                    ) : (
                      <EmptyState title="No runs linked" className="py-3" />
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
      <Dialog open={!!changing} onOpenChange={(o) => !o && setChanging(null)}>
        <DialogContent title="Change hypothesis status" description={changing?.title}>
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!changing) return;
              setMutation({
                ops: [{ op: "update_entity", entity: changing.id, fields: { status: newStatus } }],
                message: `Mark hypothesis “${changing.title}” as ${newStatus}`,
              });
              setChanging(null);
            }}
          >
            <Field label="New status" htmlFor="hyp-status">
              <NativeSelect id="hyp-status" value={newStatus} onChange={(e) => setNewStatus(e.target.value)}>
                {HYPOTHESIS_STATES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </NativeSelect>
            </Field>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setChanging(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={newStatus === changing?.status}>
                Continue to preview
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
      <MutationDialog
        open={!!mutation}
        onOpenChange={(o) => !o && setMutation(null)}
        title="Update hypothesis status"
        ops={mutation?.ops ?? null}
        defaultMessage={mutation?.message ?? ""}
      />
    </div>
  );
}
