"use client";

import * as React from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { isApiError, projectApi } from "@/lib/api";
import { ProjectProvider } from "@/lib/project-context";
import { ErrorState } from "@/components/common";
import { Sidebar } from "./sidebar";
import { TopBar } from "./topbar";
import { CommandPalette } from "./command-palette";
import { Inspector } from "./inspector";
import { AssistantPanel } from "./assistant";

const SIDEBAR_KEY = "rvc-sidebar-collapsed";

export function ProjectShell({ org, project, children }: { org: string; project: string; children: React.ReactNode }) {
  const [collapsed, setCollapsed] = React.useState(false);
  const [paletteOpen, setPaletteOpen] = React.useState(false);
  const [inspected, setInspected] = React.useState<string | null>(null);
  const [assistant, setAssistant] = React.useState<{ open: boolean; q?: string; n: number }>({ open: false, n: 0 });

  React.useEffect(() => {
    try {
      const v = localStorage.getItem(SIDEBAR_KEY);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restore UI preference after mount
      setCollapsed(v === null ? window.innerWidth < 1024 : v === "1");
    } catch {
      /* ignore */
    }
  }, []);

  const toggleSidebar = React.useCallback(() => {
    setCollapsed((c) => {
      try {
        localStorage.setItem(SIDEBAR_KEY, c ? "0" : "1");
      } catch {
        /* ignore */
      }
      return !c;
    });
  }, []);

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null;
      const typing = !!t && (t.tagName === "INPUT" || t.tagName === "TEXTAREA" || t.tagName === "SELECT" || t.isContentEditable);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      } else if (!typing && e.key === "[" && !e.metaKey && !e.ctrlKey) {
        toggleSidebar();
      } else if (e.key === "Escape" && !typing) {
        setInspected(null);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [toggleSidebar]);

  const openAssistant = React.useCallback((q?: string) => {
    setInspected(null);
    setAssistant((a) => ({ open: true, q, n: a.n + 1 }));
  }, []);
  const inspect = React.useCallback((id: string | null) => {
    setInspected(id);
    if (id) setAssistant((a) => ({ ...a, open: false }));
  }, []);

  const api = React.useMemo(() => projectApi(org, project), [org, project]);
  const info = useQuery({ queryKey: ["project", org, project], queryFn: () => api.get() });
  const notFound = isApiError(info.error) && info.error.status === 404;

  return (
    <ProjectProvider org={org} project={project} inspected={inspected} inspect={inspect} openAssistant={openAssistant}>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded focus:bg-bg focus:px-2 focus:py-1">
        Skip to content
      </a>
      <div className="flex h-screen overflow-hidden">
        <Sidebar base={`/${org}/${project}`} collapsed={collapsed} onToggle={toggleSidebar} projectName={info.data?.name} />
        <div className="flex min-w-0 flex-1 flex-col">
          <TopBar onOpenPalette={() => setPaletteOpen(true)} onToggleAssistant={() => (assistant.open ? setAssistant((a) => ({ ...a, open: false })) : openAssistant())} />
          <div className="relative flex min-h-0 flex-1">
            <main id="main" className="min-w-0 flex-1 overflow-y-auto px-5 py-4" tabIndex={-1}>
              {notFound ? (
                <div className="mx-auto max-w-md py-16 text-center">
                  <h1 className="text-base font-semibold">Project not found</h1>
                  <p className="mt-1 text-fg-muted">
                    <span className="font-mono">
                      {org}/{project}
                    </span>{" "}
                    does not exist or you do not have access to it.
                  </p>
                  <Link href="/projects" className="mt-3 inline-block text-accent hover:underline">
                    Back to projects
                  </Link>
                </div>
              ) : info.error && !isApiError(info.error) ? (
                <ErrorState error={info.error} retry={() => void info.refetch()} />
              ) : (
                children
              )}
            </main>
            {inspected ? <Inspector id={inspected} onClose={() => setInspected(null)} /> : null}
            {assistant.open && !inspected ? (
              <AssistantPanel key={assistant.n} initialQuestion={assistant.q} onClose={() => setAssistant((a) => ({ ...a, open: false }))} />
            ) : null}
          </div>
        </div>
      </div>
      <CommandPalette open={paletteOpen} onOpenChange={setPaletteOpen} />
    </ProjectProvider>
  );
}
