"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Bot, Send, Square, X } from "lucide-react";
import { isApiError, type AssistantDone, type AssistantSource } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { readSSE } from "@/lib/sse";
import { commitHref, entityHref, fileHref } from "@/lib/entities";
import { splitCitations } from "@/lib/format";
import { cn } from "@/lib/utils";
import { AiBadge, TypeDot } from "@/components/common";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { NativeSelect, Textarea } from "@/components/ui/input";

export const SUGGESTED_QUESTIONS = [
  "Which experiments failed?",
  "Why did we change our evaluation metric?",
  "What changed between the initial and revised submission?",
  "Which experiment supports the Bengali result?",
];

type Stage = "idle" | "retrieving" | "answering" | "done" | "error";

export function sourceHref(base: string, s: AssistantSource): string {
  if (s.ref.path) return fileHref(base, s.ref.path, s.ref.line, s.ref.manuscript);
  if (s.ref.commit) return commitHref(base, s.ref.commit);
  if (s.ref.entity) return entityHref(base, s.ref.entity);
  return entityHref(base, s.id);
}

export function AssistantPanel({ onClose, initialQuestion }: { onClose: () => void; initialQuestion?: string }) {
  const { api, base, rev } = useProject();
  const branches = useQuery({ queryKey: ["p", api.base, "branches"], queryFn: () => api.branches() });
  const [question, setQuestion] = React.useState(initialQuestion ?? "");
  const [askRev, setAskRev] = React.useState<string>(rev ?? "");
  const [stage, setStage] = React.useState<Stage>("idle");
  const [asked, setAsked] = React.useState("");
  const [answer, setAnswer] = React.useState("");
  const [sources, setSources] = React.useState<AssistantSource[]>([]);
  const [done, setDone] = React.useState<AssistantDone | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const abortRef = React.useRef<AbortController | null>(null);

  const ask = React.useCallback(
    async (q: string) => {
      const text = q.trim();
      if (text.length < 3) return;
      abortRef.current?.abort();
      const ac = new AbortController();
      abortRef.current = ac;
      setAsked(text);
      setAnswer("");
      setSources([]);
      setDone(null);
      setError(null);
      setStage("retrieving");
      try {
        const res = await api.assistantStream(text, askRev || undefined, ac.signal);
        for await (const ev of readSSE(res)) {
          const data: unknown = ev.data ? JSON.parse(ev.data) : null;
          if (ev.event === "status") setStage("retrieving");
          else if (ev.event === "sources") setSources(data as AssistantSource[]);
          else if (ev.event === "delta") {
            setStage("answering");
            setAnswer((a) => a + ((data as { text?: string }).text ?? ""));
          } else if (ev.event === "done") {
            setDone(data as AssistantDone);
            setStage("done");
          } else if (ev.event === "error") {
            setError((data as { message?: string }).message ?? "The assistant failed");
            setStage("error");
          }
        }
        setStage((s) => (s === "error" ? s : "done"));
      } catch (e) {
        if ((e as Error).name === "AbortError") {
          setStage("idle");
          return;
        }
        setError(isApiError(e) ? e.message : (e as Error).message);
        setStage("error");
      }
    },
    [api, askRev],
  );

  React.useEffect(() => {
    if (initialQuestion) {
      // eslint-disable-next-line react-hooks/set-state-in-effect -- prefill from command palette
      setQuestion(initialQuestion);
      void ask(initialQuestion);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only when a new initial question arrives
  }, [initialQuestion]);

  React.useEffect(() => () => abortRef.current?.abort(), []);

  const busy = stage === "retrieving" || stage === "answering";
  const bySid = new Map(sources.map((s) => [s.sid, s]));

  return (
    <aside
      className="flex w-[26rem] shrink-0 flex-col border-l border-border bg-bg max-lg:absolute max-lg:inset-y-0 max-lg:right-0 max-lg:z-30 max-lg:w-[min(26rem,100vw)] max-lg:shadow-pop"
      aria-label="Research assistant"
      data-testid="assistant-panel"
    >
      <div className="flex h-10 items-center justify-between border-b border-border px-3">
        <span className="flex items-center gap-1.5 text-[13px] font-medium">
          <Bot className="size-4 text-fg-subtle" aria-hidden /> Research assistant
        </span>
        <button type="button" onClick={onClose} className="rounded p-1 text-fg-subtle hover:bg-hover hover:text-fg" aria-label="Close assistant">
          <X className="size-3.5" />
        </button>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        <p className="text-xs text-fg-subtle">
          Answers are grounded in this project&apos;s recorded history and cite their sources. The assistant is read-only; it
          never changes research state.
        </p>
        {stage === "idle" && !asked ? (
          <div>
            <h3 className="mb-1.5 text-xs font-medium text-fg-subtle">Suggested questions</h3>
            <ul className="space-y-1">
              {SUGGESTED_QUESTIONS.map((s) => (
                <li key={s}>
                  <button
                    type="button"
                    className="w-full rounded-md border border-border px-2.5 py-1.5 text-left text-[13px] hover:bg-hover"
                    onClick={() => {
                      setQuestion(s);
                      void ask(s);
                    }}
                  >
                    {s}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {asked ? (
          <div className="space-y-2" aria-live="polite">
            <p className="rounded-md bg-subtle px-2.5 py-1.5 text-[13px] font-medium">{asked}</p>
            <div className="flex flex-wrap items-center gap-1.5">
              {done?.mode === "ai" ? (
                <AiBadge model={done.model} />
              ) : done ? (
                <Badge tone="info" data-testid="assistant-mode">
                  Retrieval only · no model configured
                </Badge>
              ) : null}
              {busy ? <span className="text-xs text-fg-subtle">{stage === "retrieving" ? "Retrieving records…" : "Writing answer…"}</span> : null}
              {done?.confidence ? <span className="text-xs text-fg-subtle">confidence: {done.confidence}</span> : null}
            </div>
            {error ? (
              <p role="alert" className="text-[13px] text-danger">
                {error}
              </p>
            ) : null}
            {answer ? (
              <div
                className={cn(
                  "rounded-md border px-3 py-2 text-[13px] leading-relaxed whitespace-pre-wrap",
                  done?.mode === "ai" ? "border-ai/30 bg-ai-soft/40" : "border-border",
                )}
                data-testid="assistant-answer"
              >
                {splitCitations(answer).map((p, i) =>
                  p.kind === "text" ? (
                    <React.Fragment key={i}>{p.text}</React.Fragment>
                  ) : bySid.get(p.sid) ? (
                    <Link
                      key={i}
                      href={sourceHref(base, bySid.get(p.sid)!)}
                      className="rounded bg-accent-soft px-1 font-mono text-[11px] text-accent hover:underline"
                      title={bySid.get(p.sid)!.title}
                    >
                      {p.sid}
                    </Link>
                  ) : (
                    <span key={i} className="font-mono text-[11px] text-fg-subtle">
                      [{p.sid}]
                    </span>
                  ),
                )}
              </div>
            ) : null}
            {done?.label ? <p className="text-xs text-ai">{done.label}</p> : null}
            {sources.length ? (
              <div>
                <h3 className="mb-1 text-xs font-medium text-fg-subtle">Sources</h3>
                <ol className="space-y-1">
                  {sources.map((s) => (
                    <li key={s.sid} className="flex items-start gap-2 text-xs">
                      <span className="mt-px w-7 shrink-0 font-mono text-fg-subtle">{s.sid}</span>
                      <div className="min-w-0">
                        <Link href={sourceHref(base, s)} className="inline-flex items-center gap-1.5 text-accent hover:underline">
                          <TypeDot type={s.kind} />
                          <span className="truncate">{s.title || s.id}</span>
                        </Link>
                        <p className="line-clamp-2 text-fg-subtle">{s.snippet}</p>
                      </div>
                    </li>
                  ))}
                </ol>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
      <form
        className="space-y-2 border-t border-border p-3"
        onSubmit={(e) => {
          e.preventDefault();
          void ask(question);
        }}
      >
        <label htmlFor="assistant-q" className="sr-only">
          Question
        </label>
        <Textarea
          id="assistant-q"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              void ask(question);
            }
          }}
          rows={2}
          className="min-h-14"
          placeholder="Ask about experiments, decisions, claims…"
          data-testid="assistant-input"
        />
        <div className="flex items-center gap-2">
          <label htmlFor="assistant-rev" className="text-xs text-fg-subtle">
            State
          </label>
          <NativeSelect id="assistant-rev" value={askRev} onChange={(e) => setAskRev(e.target.value)} className="h-7 w-auto flex-1 text-xs">
            <option value="">default branch</option>
            {branches.data?.map((b) => (
              <option key={b.name} value={b.name}>
                {b.name}
              </option>
            ))}
          </NativeSelect>
          {busy ? (
            <Button size="sm" onClick={() => abortRef.current?.abort()} aria-label="Stop">
              <Square /> Stop
            </Button>
          ) : (
            <Button size="sm" type="submit" variant="primary" disabled={question.trim().length < 3}>
              <Send /> Ask
            </Button>
          )}
        </div>
      </form>
    </aside>
  );
}
