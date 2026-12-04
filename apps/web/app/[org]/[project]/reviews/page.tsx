"use client";

import * as React from "react";
import { useMutation, useQueries, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus } from "lucide-react";
import type { MutationOp } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { formatDateTime } from "@/lib/format";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Field, Input, NativeSelect, Textarea } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { EmptyState, EntityLink, ErrorState, LoadingState, PageHeader, Section, StatusBadge, useDocumentTitle } from "@/components/common";
import { MutationDialog } from "@/components/mutation-dialog";

export default function ReviewsPage() {
  useDocumentTitle("Reviews");
  const { api, rev, revKey, can } = useProject();
  const comments = useQuery({ queryKey: ["p", api.base, "entities", "review_comment", revKey], queryFn: () => api.entities("review_comment", rev) });
  const rebuttals = useQuery({ queryKey: ["p", api.base, "entities", "rebuttal", revKey], queryFn: () => api.entities("rebuttal", rev) });
  const details = useQueries({
    queries: (comments.data ?? []).map((c) => ({ queryKey: ["p", api.base, "entity", c.id, revKey], queryFn: () => api.entity(c.id, rev) })),
  });
  const [adding, setAdding] = React.useState(false);
  const [mutation, setMutation] = React.useState<{ ops: MutationOp[]; message: string } | null>(null);
  const rebById = new Map((rebuttals.data ?? []).map((r) => [r.id, r]));

  return (
    <div className="space-y-4">
      <PageHeader
        title="Reviews"
        description="Reviewer comments recorded against releases, the rebuttals that respond to them, and internal review requests."
        actions={
          can("reviewer") ? (
            <Button size="sm" variant="primary" onClick={() => setAdding(true)} data-testid="add-review-comment">
              <Plus /> Add reviewer comment
            </Button>
          ) : null
        }
      />
      <Section title="Reviewer comments" description={comments.data ? `${comments.data.length} comments` : undefined}>
        {comments.isLoading ? <LoadingState rows={4} /> : null}
        {comments.error ? <ErrorState error={comments.error} retry={() => void comments.refetch()} /> : null}
        {comments.data && !comments.data.length ? <EmptyState title="No reviewer comments recorded" /> : null}
        <ul className="divide-y divide-border" data-testid="review-comments">
          {comments.data?.map((c, i) => {
            const det = details[i]?.data;
            const responses = det?.in_edges.filter((e) => e.type === "RESPONDS_TO") ?? [];
            return (
              <li key={c.id} className="px-3 py-3">
                <div className="flex flex-wrap items-center gap-2 text-xs text-fg-subtle">
                  <span className="font-medium text-fg">{String(c.data.reviewer ?? "Reviewer")}</span>
                  {c.data.section ? <span>section {String(c.data.section)}</span> : null}
                  {c.data.severity ? <Badge tone={c.data.severity === "major" ? "warning" : "outline"}>{String(c.data.severity)}</Badge> : null}
                  {c.data.release ? <span>on {String(c.data.release)}</span> : null}
                  <StatusBadge status={c.status} />
                  <EntityLink id={c.id} title={c.id} mono className="ml-auto text-[11px]" />
                </div>
                <blockquote className="mt-1.5 border-l-2 border-border-strong pl-3 text-[13px]">{String(c.data.text ?? c.title)}</blockquote>
                <div className="mt-2 pl-3">
                  {details[i]?.isLoading ? (
                    <span className="text-xs text-fg-subtle">Loading responses…</span>
                  ) : responses.length ? (
                    <ul className="space-y-1.5">
                      {responses.map((e) => {
                        const r = rebById.get(e.source);
                        return (
                          <li key={e.key} className="rounded-md bg-subtle px-2.5 py-1.5 text-[13px]">
                            <div className="mb-0.5 flex items-center gap-1.5 text-xs text-fg-subtle">
                              <Badge tone="outline">rebuttal</Badge>
                              <EntityLink id={e.source} title={e.source} mono className="text-[11px]" />
                              {r?.status ? <StatusBadge status={r.status} /> : null}
                            </div>
                            {r ? String(r.data.text ?? r.title) : null}
                          </li>
                        );
                      })}
                    </ul>
                  ) : (
                    <span className="text-xs text-warning">No response recorded yet</span>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      </Section>
      <ReviewRequests />
      <AddCommentDialog
        open={adding}
        onOpenChange={setAdding}
        onContinue={(data) => {
          setAdding(false);
          setMutation({
            ops: [{ op: "add_entity", type: "review_comment", data }],
            message: `Record reviewer comment from ${data.reviewer}`,
          });
        }}
      />
      <MutationDialog open={!!mutation} onOpenChange={(o) => !o && setMutation(null)} title="Add reviewer comment" ops={mutation?.ops ?? null} defaultMessage={mutation?.message ?? ""} />
    </div>
  );
}

function AddCommentDialog({
  open,
  onOpenChange,
  onContinue,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onContinue: (d: { text: string; reviewer: string; section: string; severity: string; release?: string }) => void;
}) {
  const { api } = useProject();
  const releases = useQuery({ queryKey: ["p", api.base, "releases"], queryFn: () => api.releases(), enabled: open });
  const [text, setText] = React.useState("");
  const [reviewer, setReviewer] = React.useState("Reviewer 1");
  const [section, setSection] = React.useState("");
  const [severity, setSeverity] = React.useState("minor");
  const [release, setRelease] = React.useState("");
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Add reviewer comment" description="Recorded as a review_comment entity in a new commit after you preview it.">
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            onContinue({ text: text.trim(), reviewer: reviewer.trim(), section: section.trim(), severity, ...(release ? { release } : {}) });
          }}
        >
          <Field label="Reviewer" htmlFor="rc-reviewer">
            <Input id="rc-reviewer" required value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
          </Field>
          <Field label="Comment" htmlFor="rc-text">
            <Textarea id="rc-text" required rows={4} value={text} onChange={(e) => setText(e.target.value)} data-testid="rc-text" />
          </Field>
          <div className="grid grid-cols-3 gap-2">
            <Field label="Section" htmlFor="rc-section">
              <Input id="rc-section" value={section} onChange={(e) => setSection(e.target.value)} placeholder="e.g. 2.1" />
            </Field>
            <Field label="Severity" htmlFor="rc-sev">
              <NativeSelect id="rc-sev" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                <option value="minor">minor</option>
                <option value="major">major</option>
              </NativeSelect>
            </Field>
            <Field label="Release" htmlFor="rc-rel">
              <NativeSelect id="rc-rel" value={release} onChange={(e) => setRelease(e.target.value)}>
                <option value="">—</option>
                {releases.data?.map((r) => (
                  <option key={r.name} value={r.name}>
                    {r.name}
                  </option>
                ))}
              </NativeSelect>
            </Field>
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" disabled={!text.trim() || !reviewer.trim()}>
              Continue to preview
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function ReviewRequests() {
  const { api, can } = useProject();
  const qc = useQueryClient();
  const key = ["p", api.base, "review-requests"];
  const q = useQuery({ queryKey: key, queryFn: () => api.reviewRequests() });
  const branches = useQuery({ queryKey: ["p", api.base, "branches"], queryFn: () => api.branches() });
  const [open, setOpen] = React.useState(false);
  const [title, setTitle] = React.useState("");
  const [source, setSource] = React.useState("");
  const [target, setTarget] = React.useState("main");
  const [reviewer, setReviewer] = React.useState("");
  const create = useMutation({
    mutationFn: () => api.createReviewRequest({ title, source_ref: source, target_ref: target, reviewer_email: reviewer || null }),
    onSuccess: () => {
      setOpen(false);
      setTitle("");
      void qc.invalidateQueries({ queryKey: key });
    },
  });
  const setStatus = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) => api.setReviewRequest(id, status),
    onSuccess: () => void qc.invalidateQueries({ queryKey: key }),
  });
  return (
    <Section
      title="Review requests"
      description="Ask a collaborator to review a branch before it is merged."
      actions={
        can("researcher") ? (
          <Button size="sm" onClick={() => setOpen(true)}>
            <Plus /> New request
          </Button>
        ) : null
      }
    >
      {q.isLoading ? <LoadingState rows={2} /> : null}
      {q.error ? <ErrorState error={q.error} /> : null}
      {q.data && !q.data.length ? <EmptyState title="No review requests" /> : null}
      {q.data?.length ? (
        <Table>
          <THead>
            <TR>
              <TH>Title</TH>
              <TH>Branches</TH>
              <TH>Status</TH>
              <TH>Created</TH>
              <TH>
                <span className="sr-only">Actions</span>
              </TH>
            </TR>
          </THead>
          <TBody>
            {q.data.map((r) => (
              <TR key={r.id}>
                <TD>{r.title}</TD>
                <TD className="font-mono text-[12px]">
                  {r.source_ref} → {r.target_ref}
                </TD>
                <TD>
                  <StatusBadge status={r.status} />
                </TD>
                <TD className="text-xs text-fg-subtle">{formatDateTime(r.created_at)}</TD>
                <TD>
                  {can("reviewer") ? (
                    <NativeSelect
                      aria-label={`Set status of ${r.title}`}
                      className="h-7 w-40 text-xs"
                      value={r.status}
                      onChange={(e) => setStatus.mutate({ id: r.id, status: e.target.value })}
                    >
                      {["open", "approved", "changes_requested", "closed"].map((s) => (
                        <option key={s} value={s}>
                          {s.replace("_", " ")}
                        </option>
                      ))}
                    </NativeSelect>
                  ) : null}
                </TD>
              </TR>
            ))}
          </TBody>
        </Table>
      ) : null}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent title="New review request">
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              create.mutate();
            }}
          >
            <Field label="Title" htmlFor="rr-title">
              <Input id="rr-title" required value={title} onChange={(e) => setTitle(e.target.value)} />
            </Field>
            <div className="grid grid-cols-2 gap-2">
              <Field label="Source branch" htmlFor="rr-src">
                <NativeSelect id="rr-src" required value={source} onChange={(e) => setSource(e.target.value)}>
                  <option value="">Select…</option>
                  {branches.data?.map((b) => (
                    <option key={b.name} value={b.name}>
                      {b.name}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
              <Field label="Target branch" htmlFor="rr-tgt">
                <NativeSelect id="rr-tgt" value={target} onChange={(e) => setTarget(e.target.value)}>
                  {branches.data?.map((b) => (
                    <option key={b.name} value={b.name}>
                      {b.name}
                    </option>
                  ))}
                </NativeSelect>
              </Field>
            </div>
            <Field label="Reviewer email (optional)" htmlFor="rr-rev">
              <Input id="rr-rev" type="email" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
            </Field>
            {create.error ? <p className="text-[13px] text-danger">{(create.error as Error).message}</p> : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" disabled={create.isPending}>
                Request review
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </Section>
  );
}
