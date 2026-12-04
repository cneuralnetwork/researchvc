"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Popover } from "radix-ui";
import { Bot, Check, ChevronDown, Command, GitBranch, LogOut, Monitor, Moon, Search, Sun } from "lucide-react";
import { auth, projects as projectsApi, type SearchItem } from "@/lib/api";
import { useProject } from "@/lib/project-context";
import { useTheme, type ThemePref } from "@/lib/theme";
import { entityHref, commitHref } from "@/lib/entities";
import { shortHash } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  Dropdown,
  DropdownContent,
  DropdownItem,
  DropdownLabel,
  DropdownRadioGroup,
  DropdownRadioItem,
  DropdownSeparator,
  DropdownTrigger,
} from "@/components/ui/dropdown";
import { Button } from "@/components/ui/button";
import { TypeDot } from "@/components/common";

export function TopBar({ onOpenPalette, onToggleAssistant }: { onOpenPalette: () => void; onToggleAssistant: () => void }) {
  return (
    <header className="flex h-11 shrink-0 items-center gap-2 border-b border-border bg-bg px-3">
      <ProjectSwitcher />
      <span className="text-fg-subtle" aria-hidden>
        /
      </span>
      <BranchSelector />
      <div className="ml-auto flex items-center gap-1.5">
        <GlobalSearch />
        <Button size="sm" variant="secondary" onClick={onOpenPalette} aria-label="Open command palette" title="Command palette (Ctrl/⌘ K)">
          <Command />
          <span className="hidden font-mono text-[11px] text-fg-subtle lg:inline">K</span>
        </Button>
        <Button size="sm" variant="secondary" onClick={onToggleAssistant} aria-label="Open research assistant" data-testid="assistant-toggle">
          <Bot />
          <span className="hidden lg:inline">Assistant</span>
        </Button>
        <UserMenu />
      </div>
    </header>
  );
}

function ProjectSwitcher() {
  const { org, project, info } = useProject();
  const router = useRouter();
  const list = useQuery({ queryKey: ["projects"], queryFn: () => projectsApi.list() });
  return (
    <Dropdown>
      <DropdownTrigger asChild>
        <button
          type="button"
          className="flex min-w-0 items-center gap-1.5 rounded-md px-1.5 py-1 text-[13px] hover:bg-hover"
          aria-label="Switch project"
          data-testid="project-switcher"
        >
          <span className="truncate text-fg-muted">{org}</span>
          <span className="text-fg-subtle">/</span>
          <span className="max-w-[16rem] truncate font-medium">{info?.name ?? project}</span>
          <ChevronDown className="size-3.5 text-fg-subtle" aria-hidden />
        </button>
      </DropdownTrigger>
      <DropdownContent className="w-72">
        <DropdownLabel>Projects</DropdownLabel>
        {list.data?.map((p) => (
          <DropdownItem key={p.id} onSelect={() => router.push(`/${p.org}/${p.slug}`)}>
            <span className="min-w-0 flex-1 truncate">
              <span className="text-fg-subtle">{p.org}/</span>
              {p.slug}
            </span>
            {p.org === org && p.slug === project ? <Check className="text-accent" /> : null}
          </DropdownItem>
        ))}
        {list.isLoading ? <div className="px-2 py-1.5 text-fg-subtle">Loading…</div> : null}
        <DropdownSeparator />
        <DropdownItem onSelect={() => router.push("/projects")}>All projects…</DropdownItem>
      </DropdownContent>
    </Dropdown>
  );
}

function BranchSelector() {
  const { api, rev, setRev, info, base } = useProject();
  const branches = useQuery({ queryKey: ["p", api.base, "branches"], queryFn: () => api.branches() });
  const def = info?.default_branch ?? "main";
  const label = rev ?? def;
  const isCommit = rev !== undefined && !branches.data?.some((b) => b.name === rev);
  return (
    <Dropdown>
      <DropdownTrigger asChild>
        <button
          type="button"
          className="flex items-center gap-1.5 rounded-md border border-border px-2 py-0.5 text-[12px] hover:bg-hover"
          aria-label={`Revision: ${label}. Change revision`}
          data-testid="branch-selector"
        >
          <GitBranch className="size-3.5 text-fg-subtle" aria-hidden />
          <span className="max-w-[12rem] truncate font-mono">{isCommit ? shortHash(label, 10) : label}</span>
          {rev ? <span className="rounded bg-accent-soft px-1 text-[10px] text-accent">viewing</span> : null}
          <ChevronDown className="size-3 text-fg-subtle" aria-hidden />
        </button>
      </DropdownTrigger>
      <DropdownContent className="w-80">
        <DropdownLabel>Branches</DropdownLabel>
        <DropdownRadioGroup value={rev ?? ""} onValueChange={(v) => setRev(v === "" || v === def ? undefined : v)}>
          {branches.data?.map((b) => (
            <DropdownRadioItem key={b.name} value={b.default ? "" : b.name}>
              <span className="min-w-0 flex-1">
                <span className="block truncate font-mono text-[12px]">
                  {b.name}
                  {b.default ? <span className="ml-1.5 text-[10px] text-fg-subtle">default</span> : null}
                </span>
                <span className="block truncate text-[11px] text-fg-subtle">{b.subject}</span>
              </span>
              {b.ahead || b.behind ? (
                <span className="font-mono text-[10px] text-fg-subtle" title="ahead / behind default">
                  +{b.ahead ?? 0}/−{b.behind ?? 0}
                </span>
              ) : null}
            </DropdownRadioItem>
          ))}
        </DropdownRadioGroup>
        {branches.isLoading ? <div className="px-2 py-1.5 text-fg-subtle">Loading…</div> : null}
        {branches.data && branches.data.length === 0 ? <div className="px-2 py-1.5 text-fg-subtle">No branches yet</div> : null}
        {isCommit ? (
          <>
            <DropdownSeparator />
            <DropdownItem onSelect={() => setRev(undefined)}>Back to {def}</DropdownItem>
          </>
        ) : null}
        <DropdownSeparator />
        <DropdownItem asChild>
          <Link href={`${base}/history`}>Browse history…</Link>
        </DropdownItem>
      </DropdownContent>
    </Dropdown>
  );
}

export function useDebounced<T>(value: T, ms = 200): T {
  const [v, setV] = React.useState(value);
  React.useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function searchItemHref(base: string, it: SearchItem): string {
  return it.kind === "commit" ? commitHref(base, it.id) : entityHref(base, it.id);
}

function GlobalSearch() {
  const { api, base } = useProject();
  const router = useRouter();
  const [q, setQ] = React.useState("");
  const [open, setOpen] = React.useState(false);
  const [active, setActive] = React.useState(0);
  const dq = useDebounced(q.trim(), 200);
  const res = useQuery({
    queryKey: ["p", api.base, "search", dq],
    queryFn: ({ signal }) => api.search(dq, 12, signal),
    enabled: dq.length >= 2,
  });
  const items = res.data?.items ?? [];
  const go = (it: SearchItem) => {
    setOpen(false);
    setQ("");
    router.push(searchItemHref(base, it));
  };
  return (
    <Popover.Root open={open && q.trim().length >= 2} onOpenChange={setOpen}>
      <Popover.Anchor asChild>
        <div className="relative hidden md:block">
          <Search className="pointer-events-none absolute top-1/2 left-2 size-3.5 -translate-y-1/2 text-fg-subtle" aria-hidden />
          <input
            type="search"
            value={q}
            onChange={(e) => {
              setQ(e.target.value);
              setOpen(true);
              setActive(0);
            }}
            onFocus={() => setOpen(true)}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((a) => Math.min(a + 1, items.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((a) => Math.max(a - 1, 0));
              } else if (e.key === "Enter" && items[active]) {
                e.preventDefault();
                go(items[active]);
              } else if (e.key === "Escape") setOpen(false);
            }}
            placeholder="Search entities and commits"
            aria-label="Search entities and commits"
            className="h-7 w-56 rounded-md border border-border bg-subtle pr-2 pl-7 text-[12px] placeholder:text-fg-subtle focus:bg-bg lg:w-72"
            data-testid="global-search"
          />
        </div>
      </Popover.Anchor>
      <Popover.Portal>
        <Popover.Content
          align="start"
          sideOffset={4}
          onOpenAutoFocus={(e) => e.preventDefault()}
          className="z-50 w-[var(--radix-popover-trigger-width)] min-w-80 rounded-md border border-border bg-elevated p-1 shadow-pop"
        >
          {res.isFetching && !items.length ? <p className="px-2 py-1.5 text-xs text-fg-subtle">Searching…</p> : null}
          {!res.isFetching && res.data && !items.length ? <p className="px-2 py-1.5 text-xs text-fg-subtle">No matches</p> : null}
          <ul role="listbox" aria-label="Search results">
            {items.map((it, i) => (
              <li key={`${it.kind}:${it.id}`} role="option" aria-selected={i === active}>
                <button
                  type="button"
                  onMouseEnter={() => setActive(i)}
                  onClick={() => go(it)}
                  className={cn("flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-[13px]", i === active && "bg-hover")}
                >
                  {it.kind === "entity" ? <TypeDot type={it.type} /> : <GitBranch className="size-3 text-fg-subtle" aria-hidden />}
                  <span className="min-w-0 flex-1 truncate">{it.title}</span>
                  <span className="shrink-0 font-mono text-[11px] text-fg-subtle">
                    {it.kind === "commit" ? shortHash(it.id) : it.type}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

const THEMES: { value: ThemePref; label: string; icon: React.ReactNode }[] = [
  { value: "system", label: "System", icon: <Monitor /> },
  { value: "light", label: "Light", icon: <Sun /> },
  { value: "dark", label: "Dark", icon: <Moon /> },
];

export function UserMenu() {
  const { pref, setPref } = useTheme();
  const router = useRouter();
  const qc = useQueryClient();
  const me = useQuery({ queryKey: ["me"], queryFn: () => auth.me(), staleTime: 5 * 60_000 });
  const initials = (me.data?.user.name ?? "?")
    .split(/\s+/)
    .map((s) => s[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  return (
    <Dropdown>
      <DropdownTrigger asChild>
        <button
          type="button"
          className="flex size-7 items-center justify-center rounded-full bg-muted text-[11px] font-semibold text-fg-muted hover:bg-hover"
          aria-label="User menu"
          data-testid="user-menu"
        >
          {initials}
        </button>
      </DropdownTrigger>
      <DropdownContent align="end" className="w-60">
        {me.data ? (
          <div className="px-2 py-1.5">
            <div className="truncate font-medium">{me.data.user.name}</div>
            <div className="truncate text-xs text-fg-subtle">{me.data.user.email}</div>
          </div>
        ) : null}
        <DropdownSeparator />
        <DropdownLabel>Theme</DropdownLabel>
        <DropdownRadioGroup value={pref} onValueChange={(v) => setPref(v as ThemePref)}>
          {THEMES.map((t) => (
            <DropdownRadioItem key={t.value} value={t.value}>
              <span className="flex items-center gap-2 [&_svg]:size-3.5">
                {t.icon}
                {t.label}
              </span>
            </DropdownRadioItem>
          ))}
        </DropdownRadioGroup>
        <DropdownSeparator />
        <DropdownItem onSelect={() => router.push("/projects")}>All projects</DropdownItem>
        <DropdownItem
          data-testid="logout"
          onSelect={async () => {
            try {
              await auth.logout();
            } finally {
              qc.clear();
              router.replace("/login");
            }
          }}
        >
          <LogOut /> Log out
        </DropdownItem>
      </DropdownContent>
    </Dropdown>
  );
}
