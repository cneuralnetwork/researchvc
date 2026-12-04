"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Dialog as D } from "radix-ui";
import { ArrowRight, Bot, GitCommitHorizontal, Moon, Search, Sun } from "lucide-react";
import { useProject } from "@/lib/project-context";
import { useTheme } from "@/lib/theme";
import { shortHash } from "@/lib/format";
import { cn } from "@/lib/utils";
import { TypeDot } from "@/components/common";
import { NAV } from "./nav";
import { searchItemHref, useDebounced } from "./topbar";

interface PaletteItem {
  id: string;
  group: string;
  label: string;
  hint?: string;
  icon: React.ReactNode;
  run: () => void;
}

const isCommitish = (s: string) => /^[0-9a-f]{7,64}$/i.test(s);

export function CommandPalette({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const { base, api, openAssistant } = useProject();
  const { resolved, setPref } = useTheme();
  const router = useRouter();
  const [q, setQ] = React.useState("");
  const [active, setActive] = React.useState(0);
  const listRef = React.useRef<HTMLUListElement>(null);
  const dq = useDebounced(q.trim(), 150);

  const search = useQuery({
    queryKey: ["p", api.base, "search", dq],
    queryFn: ({ signal }) => api.search(dq, 10, signal),
    enabled: open && dq.length >= 2,
  });

  const close = React.useCallback(() => {
    onOpenChange(false);
    setQ("");
    setActive(0);
  }, [onOpenChange]);

  const items = React.useMemo<PaletteItem[]>(() => {
    const ql = q.trim().toLowerCase();
    const nav: PaletteItem[] = NAV.filter(
      (n) => !ql || n.label.toLowerCase().includes(ql) || (n.keywords ?? "").includes(ql),
    ).map((n) => {
      const Icon = n.icon;
      return {
        id: `nav:${n.href}`,
        group: "Pages",
        label: n.label,
        icon: <Icon />,
        run: () => router.push(`${base}${n.href}`),
      };
    });
    const actions: PaletteItem[] = [
      {
        id: "act:assistant",
        group: "Actions",
        label: "Ask the research assistant",
        icon: <Bot />,
        run: () => openAssistant(q.trim().length > 3 ? q.trim() : undefined),
      },
      {
        id: "act:theme",
        group: "Actions",
        label: resolved === "dark" ? "Switch to light theme" : "Switch to dark theme",
        icon: resolved === "dark" ? <Sun /> : <Moon />,
        run: () => setPref(resolved === "dark" ? "light" : "dark"),
      },
    ].filter((a) => !ql || a.label.toLowerCase().includes(ql) || a.id === "act:assistant");
    const jump: PaletteItem[] = isCommitish(q.trim())
      ? [
          {
            id: "jump:commit",
            group: "Jump to",
            label: `Commit ${q.trim()}`,
            icon: <GitCommitHorizontal />,
            run: () => router.push(`${base}/history/${encodeURIComponent(q.trim())}`),
          },
        ]
      : [];
    const found: PaletteItem[] =
      dq.length >= 2
        ? (search.data?.items ?? []).map((it) => ({
            id: `s:${it.kind}:${it.id}`,
            group: "Entities and commits",
            label: it.title,
            hint: it.kind === "commit" ? shortHash(it.id) : it.type,
            icon: it.kind === "entity" ? <TypeDot type={it.type} /> : <GitCommitHorizontal />,
            run: () => router.push(searchItemHref(base, it)),
          }))
        : [];
    return [...jump, ...nav, ...found, ...actions];
  }, [q, dq, search.data, base, router, openAssistant, resolved, setPref]);

  React.useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- keep selection in range
    setActive((a) => Math.min(a, Math.max(items.length - 1, 0)));
  }, [items.length]);

  React.useEffect(() => {
    listRef.current?.querySelector(`[data-index="${active}"]`)?.scrollIntoView({ block: "nearest" });
  }, [active]);

  let lastGroup = "";
  return (
    <D.Root open={open} onOpenChange={(o) => (o ? onOpenChange(true) : close())}>
      <D.Portal>
        <D.Overlay className="fixed inset-0 z-50 bg-black/40" />
        <D.Content
          className="fixed top-[14vh] left-1/2 z-50 w-[calc(100vw-2rem)] max-w-xl -translate-x-1/2 overflow-hidden rounded-lg border border-border bg-elevated shadow-pop"
          aria-label="Command palette"
        >
          <D.Title className="sr-only">Command palette</D.Title>
          <D.Description className="sr-only">Navigate pages, jump to entities and commits</D.Description>
          <div className="flex items-center gap-2 border-b border-border px-3">
            <Search className="size-4 text-fg-subtle" aria-hidden />
            <input
              autoFocus
              value={q}
              onChange={(e) => {
                setQ(e.target.value);
                setActive(0);
              }}
              onKeyDown={(e) => {
                if (e.key === "ArrowDown") {
                  e.preventDefault();
                  setActive((a) => Math.min(a + 1, items.length - 1));
                } else if (e.key === "ArrowUp") {
                  e.preventDefault();
                  setActive((a) => Math.max(a - 1, 0));
                } else if (e.key === "Enter") {
                  e.preventDefault();
                  const it = items[active];
                  if (it) {
                    close();
                    it.run();
                  }
                }
              }}
              placeholder="Go to page, search entities, or paste a commit id…"
              aria-label="Command"
              aria-controls="palette-list"
              aria-activedescendant={items[active] ? `pal-${active}` : undefined}
              className="h-11 flex-1 bg-transparent text-[14px] outline-none placeholder:text-fg-subtle"
              data-testid="palette-input"
            />
            <kbd className="rounded border border-border px-1 font-mono text-[10px] text-fg-subtle">esc</kbd>
          </div>
          <ul id="palette-list" ref={listRef} role="listbox" className="max-h-[50vh] overflow-y-auto p-1">
            {items.map((it, i) => {
              const header = it.group !== lastGroup ? it.group : null;
              lastGroup = it.group;
              return (
                <React.Fragment key={it.id}>
                  {header ? (
                    <li role="presentation" className="px-2 pt-2 pb-1 text-[11px] font-medium text-fg-subtle uppercase">
                      {header}
                    </li>
                  ) : null}
                  <li
                    id={`pal-${i}`}
                    role="option"
                    aria-selected={i === active}
                    data-index={i}
                    onMouseMove={() => setActive(i)}
                    onClick={() => {
                      close();
                      it.run();
                    }}
                    className={cn(
                      "flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[13px] [&_svg]:size-3.5 [&_svg]:text-fg-subtle",
                      i === active && "bg-hover",
                    )}
                  >
                    {it.icon}
                    <span className="min-w-0 flex-1 truncate">{it.label}</span>
                    {it.hint ? <span className="font-mono text-[11px] text-fg-subtle">{it.hint}</span> : null}
                    {i === active ? <ArrowRight aria-hidden /> : null}
                  </li>
                </React.Fragment>
              );
            })}
            {dq.length >= 2 && search.isFetching ? (
              <li className="px-2 py-1.5 text-xs text-fg-subtle">Searching…</li>
            ) : null}
          </ul>
        </D.Content>
      </D.Portal>
    </D.Root>
  );
}
