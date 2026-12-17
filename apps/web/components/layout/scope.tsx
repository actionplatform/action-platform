"use client";

import { createContext, type ReactNode, useContext, useEffect, useState } from "react";

export type AppScope = { projectId: string; projectName: string; appId: string; appName: string };

export type ProjectScope = { projectId: string; teamId: string | null; manage: boolean };

type ScopeState = {
  scope: AppScope | null;
  setScope: (s: AppScope | null) => void;
  project: ProjectScope | null;
  setProject: (p: ProjectScope | null) => void;
  switchingTo: string | null;
  setSwitchingTo: (orgId: string | null) => void;
  navOpen: boolean;
  setNavOpen: (open: boolean) => void;
};

const Ctx = createContext<ScopeState>({ scope: null, setScope: () => {}, project: null, setProject: () => {}, switchingTo: null, setSwitchingTo: () => {}, navOpen: false, setNavOpen: () => {} });

export function ScopeProvider({ children }: { children: ReactNode }) {
  const [scope, setScope] = useState<AppScope | null>(null);
  const [project, setProject] = useState<ProjectScope | null>(null);
  const [switchingTo, setSwitchingTo] = useState<string | null>(null);
  const [navOpen, setNavOpen] = useState(false);

  return <Ctx.Provider value={{ scope, setScope, project, setProject, switchingTo, setSwitchingTo, navOpen, setNavOpen }}>{children}</Ctx.Provider>;
}

export function useScope() {
  return useContext(Ctx);
}

export function AppScopeMarker(scope: AppScope) {
  const { setScope } = useScope();
  const { projectId, projectName, appId, appName } = scope;
  useEffect(() => {
    setScope({ projectId, projectName, appId, appName });
    return () => setScope(null);
  }, [projectId, projectName, appId, appName, setScope]);
  return null;
}

export function ProjectScopeMarker({ projectId, teamId, manage }: ProjectScope) {
  const { setProject } = useScope();

  useEffect(() => {
    setProject({ projectId, teamId, manage });
    return () => setProject(null);
  }, [projectId, teamId, manage, setProject]);

  return null;
}
