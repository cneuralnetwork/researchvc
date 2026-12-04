"use client";

import * as React from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { GitCommitHorizontal } from "lucide-react";
import { isApiError, type MutationApplied, type MutationOp, type MutationPreview } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { shortHash } from "@/lib/format";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { CommitLink, JsonView, Mono } from "@/components/common";

/**
 * Two-step research-state mutation: preview (no writes) → apply with expected_head.
 * Every apply creates a new commit on the branch; history is never rewritten.
 */
export function MutationDialog({
  open,
  onOpenChange,
  title,
  description,
  ops,
  defaultMessage,
  onApplied,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  title: string;
  description?: string;
  ops: MutationOp[] | null;
  defaultMessage: string;
  onApplied?: (r: MutationApplied) => void;
}) {
  const { api, rev, info } = useProject();
  const qc = useQueryClient();
  const [message, setMessage] = React.useState(defaultMessage);
  const [preview, setPreview] = React.useState<MutationPreview | null>(null);
  const [applied, setApplied] = React.useState<MutationApplied | null>(null);
  const branches = info?.refs ? Object.keys(info.refs).filter((r) => r.startsWith("refs/heads/")).map((r) => r.slice(11)) : [];
  // Mutations target a branch: the selected rev when it is a branch, else the default branch.
  const branch = rev && branches.includes(rev) ? rev : undefined;

  React.useEffect(() => {
    if (open) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- reset dialog state on open
      setMessage(defaultMessage);
      setPreview(null);
      setApplied(null);
    }
  }, [open, defaultMessage]);

  const previewM = useMutation({
    mutationFn: () => api.previewMutation({ branch, ops: ops ?? [], message }),
    onSuccess: setPreview,
  });
  const applyM = useMutation({
    mutationFn: () => api.applyMutation({ branch, ops: ops ?? [], message, expected_head: preview?.expected_head }),
    onSuccess: (r) => {
      setApplied(r);
      void qc.invalidateQueries({ queryKey: ["p", api.base] });
      void qc.invalidateQueries({ queryKey: ["project"] });
      onApplied?.(r);
    },
  });
  const conflict = isApiError(applyM.error) && applyM.error.code === "ref_conflict";

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title={title} description={description ?? "Changes are previewed first and recorded as a new commit."} wide>
        {applied ? (
          <div className="space-y-3" data-testid="mutation-applied">
            <p className="text-[13px]">
              Recorded as commit <CommitLink oid={applied.commit} /> on branch <Mono>{applied.branch}</Mono>.
            </p>
            <p className="text-xs text-fg-subtle">Derived indexes (search, audit) update in the background.</p>
            <div className="flex justify-end">
              <Button onClick={() => onOpenChange(false)}>Close</Button>
            </div>
          </div>
        ) : (
          <form
            className="space-y-3"
            onSubmit={(e) => {
              e.preventDefault();
              if (!preview) previewM.mutate();
              else applyM.mutate();
            }}
          >
            <Field label="Commit message" htmlFor="mut-msg">
              <Input
                id="mut-msg"
                value={message}
                minLength={3}
                required
                onChange={(e) => {
                  setMessage(e.target.value);
                  setPreview(null);
                }}
              />
            </Field>
            {preview ? (
              <div className="rounded-md border border-border" data-testid="mutation-preview">
                <div className="flex items-center justify-between border-b border-border bg-subtle px-3 py-1.5 text-xs">
                  <span className="flex items-center gap-1.5 font-medium">
                    <GitCommitHorizontal className="size-3.5" aria-hidden />
                    Preview on <Mono>{preview.branch}</Mono> at <Mono>{shortHash(preview.expected_head, 12)}</Mono>
                  </span>
                  <span className="text-fg-subtle">nothing written yet</span>
                </div>
                <ul className="divide-y divide-border">
                  {preview.changes.map((c, i) => (
                    <li key={i} className="px-3 py-2 text-[13px]">
                      <span className="font-medium">{String(c.op ?? "change")}</span>{" "}
                      <Mono>{String(c.target ?? "")}</Mono>
                      {"before" in c || "after" in c ? (
                        <span className="ml-2 text-fg-muted">
                          {String(c.before ?? "—")} → <span className="text-fg">{String(c.after ?? "—")}</span>
                        </span>
                      ) : null}
                      {c.fields || c.data ? (
                        <div className="mt-1">
                          <JsonView value={c.fields ?? c.data} />
                        </div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {previewM.error || applyM.error ? (
              <p role="alert" className="text-[13px] text-danger">
                {conflict
                  ? "The branch moved since this preview (someone pushed). Preview again before applying."
                  : ((previewM.error ?? applyM.error) as Error).message}
              </p>
            ) : null}
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => onOpenChange(false)}>
                Cancel
              </Button>
              {preview && !conflict ? (
                <Button type="submit" variant="primary" disabled={applyM.isPending} data-testid="mutation-apply">
                  {applyM.isPending ? "Applying…" : "Apply and commit"}
                </Button>
              ) : (
                <Button
                  type="submit"
                  variant="primary"
                  disabled={previewM.isPending || !ops?.length}
                  onClick={(e) => {
                    if (conflict) {
                      e.preventDefault();
                      applyM.reset();
                      previewM.mutate();
                    }
                  }}
                  data-testid="mutation-preview-btn"
                >
                  {previewM.isPending ? "Previewing…" : "Preview changes"}
                </Button>
              )}
            </div>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
