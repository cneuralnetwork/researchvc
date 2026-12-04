"use client";

import * as React from "react";
import Link from "next/link";
import katex from "katex";
import { AlertTriangle, Check, Copy, Inbox, RefreshCw, Sparkles } from "lucide-react";
import { isApiError } from "@/lib/api";
import { entityHref, commitHref, typeMeta } from "@/lib/entities";
import { entityType, parseRef, shortHash } from "@/lib/format";
import { useOptionalProject } from "@/lib/project-context";
import { cn } from "@/lib/utils";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SkeletonRows } from "@/components/ui/skeleton";

// ---------------------------------------------------------------------------- page chrome

export function PageHeader({
  title,
  description,
  actions,
  meta,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  meta?: React.ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="text-base font-semibold tracking-tight text-fg">{title}</h1>
        {description ? <p className="mt-0.5 max-w-3xl text-[13px] text-fg-muted">{description}</p> : null}
        {meta ? <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-fg-subtle">{meta}</div> : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
  id,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  id?: string;
}) {
  return (
    <section id={id} className={cn("rounded-lg border border-border bg-bg", className)} aria-labelledby={id ? `${id}-h` : undefined}>
      <div className="flex items-start justify-between gap-3 border-b border-border px-3 py-2">
        <div className="min-w-0">
          <h2 id={id ? `${id}-h` : undefined} className="text-[13px] font-semibold">
            {title}
          </h2>
          {description ? <p className="text-xs text-fg-subtle">{description}</p> : null}
        </div>
        {actions ? <div className="flex shrink-0 items-center gap-1.5">{actions}</div> : null}
      </div>
      <div>{children}</div>
    </section>
  );
}

// ---------------------------------------------------------------------------- states

export function LoadingState({ rows = 6, label }: { rows?: number; label?: string }) {
  return (
    <div className="p-3">
      {label ? <p className="mb-2 text-xs text-fg-subtle">{label}</p> : null}
      <SkeletonRows rows={rows} />
    </div>
  );
}

export function EmptyState({
  title,
  children,
  icon,
  action,
  className,
}: {
  title: string;
  children?: React.ReactNode;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-10 text-center", className)}>
      <div className="mb-2 text-fg-subtle">{icon ?? <Inbox className="size-5" aria-hidden />}</div>
      <p className="text-[13px] font-medium text-fg">{title}</p>
      {children ? <div className="mt-1 max-w-md text-[13px] text-fg-muted">{children}</div> : null}
      {action ? <div className="mt-3">{action}</div> : null}
    </div>
  );
}

export function ErrorState({ error, retry, className }: { error: unknown; retry?: () => void; className?: string }) {
  const api = isApiError(error) ? error : null;
  const empty = api?.code === "empty_repository";
  if (empty) return <EmptyProjectNotice className={className} />;
  const title =
    api?.status === 404
      ? "Not found"
      : api?.status === 403
        ? "You do not have permission to view this"
        : "Something went wrong";
  return (
    <div role="alert" className={cn("flex flex-col items-center px-6 py-10 text-center", className)}>
      <AlertTriangle className="mb-2 size-5 text-danger" aria-hidden />
      <p className="text-[13px] font-medium">{title}</p>
      <p className="mt-1 max-w-md text-[13px] text-fg-muted">
        {error instanceof Error ? error.message : String(error)}
      </p>
      {api?.requestId ? <p className="mt-1 font-mono text-[11px] text-fg-subtle">request {api.requestId}</p> : null}
      {retry ? (
        <Button size="sm" className="mt-3" onClick={retry}>
          <RefreshCw /> Retry
        </Button>
      ) : null}
    </div>
  );
}

/** Generic wrapper for TanStack queries: loading / error / empty / data. */
export function QueryView<T>({
  query,
  children,
  empty,
  isEmpty,
  loadingRows,
}: {
  query: { data: T | undefined; isLoading: boolean; error: unknown; refetch: () => unknown };
  children: (data: T) => React.ReactNode;
  empty?: React.ReactNode;
  isEmpty?: (data: T) => boolean;
  loadingRows?: number;
}) {
  if (query.isLoading) return <LoadingState rows={loadingRows} />;
  if (query.error) return <ErrorState error={query.error} retry={() => void query.refetch()} />;
  if (query.data === undefined) return <LoadingState rows={loadingRows} />;
  if (empty && isEmpty?.(query.data)) return <>{empty}</>;
  return <>{children(query.data)}</>;
}

export function EmptyProjectNotice({ className }: { className?: string }) {
  const ctx = useOptionalProject();
  const syncUrl = ctx?.info?.sync_url ?? "<sync_url>";
  return (
    <div className={cn("mx-auto max-w-xl px-6 py-10", className)} data-testid="empty-project">
      <p className="text-[13px] font-semibold">This project has no research history yet</p>
      <p className="mt-1 text-[13px] text-fg-muted">
        ResearchVC pages fill in once you push a repository. From a directory tracked with <Mono>rvc</Mono>, add this
        project as a remote and push:
      </p>
      <CodeBlock className="mt-3" text={`rvc remote add origin ${syncUrl}\nrvc push`} />
      <p className="mt-3 text-xs text-fg-subtle">
        Experiments, datasets, manuscripts, claims and the research graph are derived from what you push. Nothing is
        shown until it exists in history.
      </p>
    </div>
  );
}

// ---------------------------------------------------------------------------- small atoms

export function Mono({ children, className, title }: { children: React.ReactNode; className?: string; title?: string }) {
  return (
    <code title={title} className={cn("font-mono text-[12px] text-fg-muted", className)}>
      {children}
    </code>
  );
}

export function CodeBlock({ text, className }: { text: string; className?: string }) {
  return (
    <div className={cn("relative rounded-md border border-border bg-subtle", className)}>
      <pre className="overflow-x-auto p-3 pr-10 font-mono text-[12px] leading-relaxed">{text}</pre>
      <CopyButton value={text} className="absolute top-1.5 right-1.5" />
    </div>
  );
}

export function CopyButton({ value, className, label = "Copy" }: { value: string; className?: string; label?: string }) {
  const [done, setDone] = React.useState(false);
  return (
    <Button
      size="icon"
      variant="ghost"
      className={className}
      aria-label={label}
      title={label}
      onClick={() => {
        void navigator.clipboard?.writeText(value).then(() => {
          setDone(true);
          setTimeout(() => setDone(false), 1200);
        });
      }}
    >
      {done ? <Check /> : <Copy />}
    </Button>
  );
}

export function AiBadge({ model, className }: { model?: string | null; className?: string }) {
  return (
    <Badge tone="ai" className={className} title="AI-generated; not verified data">
      <Sparkles className="size-3" aria-hidden />
      AI{model ? <span className="font-mono font-normal">· {model}</span> : null}
    </Badge>
  );
}

const STATUS_TONE: Record<string, BadgeProps["tone"]> = {
  succeeded: "success",
  success: "success",
  done: "success",
  ok: "success",
  supported: "success",
  accepted: "success",
  addressed: "success",
  resolved: "success",
  approved: "success",
  configured: "info",
  failed: "danger",
  error: "danger",
  crashed: "danger",
  contradicted: "danger",
  refuted: "danger",
  rejected: "danger",
  changes_requested: "warning",
  running: "accent",
  investigating: "accent",
  in_progress: "accent",
  queued: "info",
  pending: "info",
  proposed: "info",
  open: "warning",
  warning: "warning",
  acknowledged: "info",
  needs_credentials: "warning",
  abandoned: "neutral",
  superseded: "neutral",
  reverted: "neutral",
  dismissed: "neutral",
  closed: "neutral",
  stale: "stale",
  info: "info",
};

export function StatusBadge({ status, className }: { status: string | null | undefined; className?: string }) {
  if (!status) return <span className="text-fg-subtle">—</span>;
  const tone = STATUS_TONE[status] ?? "neutral";
  return (
    <Badge tone={tone} className={className}>
      {status.replace(/_/g, " ")}
    </Badge>
  );
}

export function SeverityBadge({ severity }: { severity: string }) {
  const tone = severity === "error" ? "danger" : severity === "warning" ? "warning" : "info";
  return <Badge tone={tone}>{severity}</Badge>;
}

export function TypeDot({ type, className }: { type: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn("inline-block size-2 shrink-0 rounded-full", className)}
      style={{ background: typeMeta(type).color }}
    />
  );
}

export function EntityLink({
  id,
  title,
  className,
  showType = false,
  mono = false,
}: {
  id: string;
  title?: string | null;
  className?: string;
  showType?: boolean;
  mono?: boolean;
}) {
  const ctx = useOptionalProject();
  const t = entityType(id);
  const label = title || id;
  const content = (
    <>
      {showType ? <TypeDot type={t} /> : null}
      <span className={cn("truncate", mono && "font-mono text-[12px]")}>{label}</span>
    </>
  );
  if (!ctx) return <span className={cn("inline-flex items-center gap-1.5", className)}>{content}</span>;
  return (
    <Link
      href={entityHref(ctx.base, id)}
      className={cn("inline-flex min-w-0 items-center gap-1.5 text-accent hover:underline", className)}
      title={id}
    >
      {content}
    </Link>
  );
}

export function CommitLink({ oid, className }: { oid: string; className?: string }) {
  const ctx = useOptionalProject();
  const text = <span className="font-mono text-[12px]">{shortHash(oid)}</span>;
  if (!ctx) return text;
  return (
    <Link href={commitHref(ctx.base, oid)} className={cn("text-accent hover:underline", className)} title={oid}>
      {text}
    </Link>
  );
}

export function RefBadge({ refName }: { refName: string }) {
  const r = parseRef(refName);
  const tone = r.kind === "branch" ? "accent" : r.kind === "release" ? "success" : "outline";
  return (
    <Badge tone={tone} className="font-mono font-normal" title={refName}>
      {r.kind === "release" ? "release: " : r.kind === "tag" ? "tag: " : ""}
      {r.name}
    </Badge>
  );
}

export function KeyValue({ items, className }: { items: [React.ReactNode, React.ReactNode][]; className?: string }) {
  return (
    <dl className={cn("grid grid-cols-[minmax(110px,max-content)_1fr] gap-x-4 gap-y-1.5 text-[13px]", className)}>
      {items.map(([k, v], i) => (
        <React.Fragment key={i}>
          <dt className="text-fg-subtle">{k}</dt>
          <dd className="min-w-0 break-words">{v}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}

/** Collapsible JSON tree for configs and payloads. */
export function JsonView({ value, depth = 0, highlight }: { value: unknown; depth?: number; highlight?: Set<string>; }) {
  return <JsonNode value={value} depth={depth} path="" highlight={highlight} />;
}

function JsonNode({ value, depth, path, highlight }: { value: unknown; depth: number; path: string; highlight?: Set<string> }) {
  const [open, setOpen] = React.useState(depth < 2);
  if (value === null || typeof value !== "object") {
    const color =
      typeof value === "number" ? "text-accent" : typeof value === "string" ? "text-success" : "text-fg-muted";
    return <span className={cn("font-mono text-[12px]", color)}>{JSON.stringify(value)}</span>;
  }
  const entries = Array.isArray(value) ? value.map((v, i) => [String(i), v] as const) : Object.entries(value);
  if (entries.length === 0) return <span className="font-mono text-[12px] text-fg-subtle">{Array.isArray(value) ? "[]" : "{}"}</span>;
  return (
    <span>
      <button
        type="button"
        className="font-mono text-[12px] text-fg-subtle hover:text-fg"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
      >
        {open ? "▾" : "▸"} {Array.isArray(value) ? `[${entries.length}]` : `{${entries.length}}`}
      </button>
      {open ? (
        <ul className="ml-4 border-l border-border pl-2">
          {entries.map(([k, v]) => {
            const p = path ? `${path}.${k}` : k;
            return (
              <li key={k} className={cn("py-px", highlight?.has(p) && "bg-warning-soft")}>
                <span className="font-mono text-[12px] text-fg">{k}</span>
                <span className="text-fg-subtle">: </span>
                <JsonNode value={v} depth={depth + 1} path={p} highlight={highlight} />
              </li>
            );
          })}
        </ul>
      ) : null}
    </span>
  );
}

/** Renders text with inline `$…$` math via KaTeX (errors fall back to the raw source). */
export function MathText({ text, className }: { text: string | null | undefined; className?: string }) {
  const parts = React.useMemo(() => {
    if (!text) return [];
    const out: { math: boolean; s: string }[] = [];
    const re = /\$([^$\n]+)\$/g;
    let last = 0;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      if (m.index > last) out.push({ math: false, s: text.slice(last, m.index) });
      out.push({ math: true, s: m[1] as string });
      last = m.index + m[0].length;
    }
    if (last < text.length) out.push({ math: false, s: text.slice(last) });
    return out;
  }, [text]);
  return (
    <span className={className}>
      {parts.map((p, i) =>
        p.math ? (
          <span
            key={i}
            // KaTeX output is generated from escaped input with trust disabled.
            dangerouslySetInnerHTML={{ __html: katex.renderToString(p.s, { throwOnError: false, trust: false, strict: "ignore" }) }}
          />
        ) : (
          <React.Fragment key={i}>{p.s}</React.Fragment>
        ),
      )}
    </span>
  );
}

export function Stat({ label, value, hint, tone }: { label: string; value: React.ReactNode; hint?: React.ReactNode; tone?: "danger" | "warning" | "success" }) {
  return (
    <div className="rounded-lg border border-border px-3 py-2">
      <div className="text-xs text-fg-subtle">{label}</div>
      <div
        className={cn(
          "tabular mt-0.5 text-lg font-semibold",
          tone === "danger" && "text-danger",
          tone === "warning" && "text-warning",
          tone === "success" && "text-success",
        )}
      >
        {value}
      </div>
      {hint ? <div className="text-xs text-fg-subtle">{hint}</div> : null}
    </div>
  );
}

export function useDocumentTitle(title: string | undefined) {
  React.useEffect(() => {
    if (title) document.title = `${title} · ResearchVC`;
  }, [title]);
}
