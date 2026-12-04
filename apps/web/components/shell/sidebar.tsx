"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import { cn } from "@/lib/utils";
import { NAV } from "./nav";

export function Sidebar({
  base,
  collapsed,
  onToggle,
  projectName,
}: {
  base: string;
  collapsed: boolean;
  onToggle: () => void;
  projectName?: string;
}) {
  const pathname = usePathname();
  return (
    <aside
      className={cn(
        "flex shrink-0 flex-col border-r border-border bg-subtle transition-[width] duration-150",
        collapsed ? "w-12" : "w-56",
      )}
      aria-label="Project navigation"
    >
      <div className={cn("flex h-11 items-center border-b border-border", collapsed ? "justify-center" : "justify-between px-3")}>
        {!collapsed ? (
          <Link href="/projects" className="flex min-w-0 items-center gap-2 font-semibold">
            <Logo />
            <span className="truncate text-[13px]">ResearchVC</span>
          </Link>
        ) : null}
        <button
          type="button"
          onClick={onToggle}
          className="rounded p-1 text-fg-subtle hover:bg-hover hover:text-fg"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar ([)" : "Collapse sidebar ([)"}
        >
          {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
        </button>
      </div>
      {!collapsed && projectName ? (
        <div className="truncate px-3 pt-3 pb-1 text-[11px] font-medium tracking-wide text-fg-subtle uppercase" title={projectName}>
          {projectName}
        </div>
      ) : null}
      <nav className="flex-1 overflow-y-auto p-1.5">
        <ul className="space-y-px">
          {NAV.map((item) => {
            const href = `${base}${item.href}`;
            const active = item.href === "" ? pathname === base : pathname === href || pathname.startsWith(`${href}/`);
            const Icon = item.icon;
            return (
              <li key={item.label}>
                <Link
                  href={href}
                  aria-current={active ? "page" : undefined}
                  title={collapsed ? item.label : undefined}
                  className={cn(
                    "flex h-7 items-center gap-2 rounded-md px-2 text-[13px] text-fg-muted hover:bg-hover hover:text-fg",
                    active && "bg-hover font-medium text-fg",
                    collapsed && "justify-center px-0",
                  )}
                >
                  <Icon className={cn("size-4 shrink-0", active && "text-accent")} aria-hidden />
                  {collapsed ? <span className="sr-only">{item.label}</span> : <span className="truncate">{item.label}</span>}
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
    </aside>
  );
}

export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 16 16" className={cn("size-4 shrink-0 text-accent", className)} aria-hidden>
      <circle cx="4" cy="4" r="2" fill="currentColor" />
      <circle cx="4" cy="12" r="2" fill="currentColor" />
      <circle cx="12" cy="8" r="2" fill="currentColor" />
      <path d="M4 6v4M5.6 5.2 10.4 7.2" stroke="currentColor" strokeWidth="1.4" fill="none" />
    </svg>
  );
}
