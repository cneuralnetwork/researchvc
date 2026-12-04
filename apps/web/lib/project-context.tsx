"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { auth, projectApi, type Me, type Project, type ProjectApi, type Role, ROLE_RANK } from "./api";

export interface ProjectCtx {
  org: string;
  project: string;
  /** "/org/project" — prefix for in-app links */
  base: string;
  api: ProjectApi;
  info: Project | undefined;
  me: Me | undefined;
  role: Role | null;
  can: (min: Role) => boolean;
  /** Selected revision (branch name, tag or commit). undefined = default branch. */
  rev: string | undefined;
  setRev: (rev: string | undefined) => void;
  /** Key fragment for queries that depend on the selected revision. */
  revKey: string;
  inspect: (entityId: string | null) => void;
  inspected: string | null;
  openAssistant: (question?: string) => void;
}

const Ctx = React.createContext<ProjectCtx | null>(null);

export function useProject(): ProjectCtx {
  const v = React.useContext(Ctx);
  if (!v) throw new Error("useProject must be used inside a project route");
  return v;
}

export function useOptionalProject(): ProjectCtx | null {
  return React.useContext(Ctx);
}

export function ProjectProvider({
  org,
  project,
  children,
  inspected,
  inspect,
  openAssistant,
}: {
  org: string;
  project: string;
  children: React.ReactNode;
  inspected: string | null;
  inspect: (id: string | null) => void;
  openAssistant: (q?: string) => void;
}) {
  const api = React.useMemo(() => projectApi(org, project), [org, project]);
  const storageKey = `rvc-rev:${org}/${project}`;
  const [rev, setRevState] = React.useState<string | undefined>(undefined);

  React.useEffect(() => {
    try {
      const fromUrl = new URLSearchParams(window.location.search).get("rev");
      const v = fromUrl ?? sessionStorage.getItem(storageKey);
      // eslint-disable-next-line react-hooks/set-state-in-effect -- restore persisted selection after mount
      setRevState(v || undefined);
    } catch {
      /* ignore */
    }
  }, [storageKey]);

  const setRev = React.useCallback(
    (r: string | undefined) => {
      setRevState(r);
      try {
        if (r) sessionStorage.setItem(storageKey, r);
        else sessionStorage.removeItem(storageKey);
      } catch {
        /* ignore */
      }
    },
    [storageKey],
  );

  const info = useQuery({ queryKey: ["project", org, project], queryFn: () => api.get() });
  const me = useQuery({ queryKey: ["me"], queryFn: () => auth.me(), staleTime: 5 * 60_000 });
  const role = info.data?.role ?? null;
  const can = React.useCallback((min: Role) => role !== null && ROLE_RANK[role] >= ROLE_RANK[min], [role]);

  const value = React.useMemo<ProjectCtx>(
    () => ({
      org,
      project,
      base: `/${org}/${project}`,
      api,
      info: info.data,
      me: me.data,
      role,
      can,
      rev,
      setRev,
      revKey: rev ?? "@default",
      inspect,
      inspected,
      openAssistant,
    }),
    [org, project, api, info.data, me.data, role, can, rev, setRev, inspect, inspected, openAssistant],
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
