"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useProject } from "@/lib/project-context";
import { formatDateTime } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { EmptyState, ErrorState, LoadingState, Section } from "@/components/common";

/** Discussion thread about any subject (entity id, finding id, …). Comments are workflow data, not history. */
export function CommentsPanel({ subject, title = "Discussion" }: { subject: string; title?: string }) {
  const { api, can } = useProject();
  const qc = useQueryClient();
  const key = ["p", api.base, "comments", subject];
  const q = useQuery({ queryKey: key, queryFn: () => api.comments(subject) });
  const [body, setBody] = React.useState("");
  const add = useMutation({
    mutationFn: () => api.addComment(subject, body.trim()),
    onSuccess: () => {
      setBody("");
      void qc.invalidateQueries({ queryKey: key });
    },
  });
  const canComment = can("reviewer");
  return (
    <Section title={title} description="Comments are collaboration notes; they do not change research history.">
      {q.isLoading ? <LoadingState rows={3} /> : null}
      {q.error ? <ErrorState error={q.error} /> : null}
      {q.data ? (
        q.data.length ? (
          <ol className="divide-y divide-border" data-testid="comment-list">
            {q.data.map((c) => (
              <li key={c.id} className="px-3 py-2">
                <div className="flex items-center gap-2 text-xs text-fg-subtle">
                  <span className="font-medium text-fg">{c.author ?? "unknown"}</span>
                  <span>{formatDateTime(c.created_at)}</span>
                  {c.resolved ? <span className="text-success">resolved</span> : null}
                </div>
                <p className="mt-0.5 text-[13px] whitespace-pre-wrap">{c.body}</p>
              </li>
            ))}
          </ol>
        ) : (
          <EmptyState title="No comments yet" />
        )
      ) : null}
      {canComment ? (
        <form
          className="space-y-2 border-t border-border p-3"
          onSubmit={(e) => {
            e.preventDefault();
            if (body.trim()) add.mutate();
          }}
        >
          <label htmlFor={`comment-${subject}`} className="sr-only">
            Add a comment
          </label>
          <Textarea id={`comment-${subject}`} rows={2} value={body} onChange={(e) => setBody(e.target.value)} placeholder="Add a comment…" data-testid="comment-input" />
          {add.error ? <p className="text-[13px] text-danger">{(add.error as Error).message}</p> : null}
          <div className="flex justify-end">
            <Button type="submit" size="sm" variant="primary" disabled={!body.trim() || add.isPending}>
              {add.isPending ? "Posting…" : "Comment"}
            </Button>
          </div>
        </form>
      ) : null}
    </Section>
  );
}
