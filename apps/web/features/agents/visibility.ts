import type { AgentVisibility } from "@/lib/api/agents";

export const VISIBILITIES: { id: AgentVisibility; label: string; hint: string; sentence: string }[] = [
  { id: "project", label: "Project", hint: "everyone who sees it", sentence: "Everyone who can see the project sees its agent sessions." },
  { id: "maintainers", label: "Maintainers", hint: "project.manage only", sentence: "Only maintainers, organization owners and admins see agent sessions. Everyone else gets an empty list." },
  { id: "owner", label: "Owner", hint: "who opened it", sentence: "Each person sees the sessions they opened. Maintainers, organization owners and admins see all of them." },
];

export function visibilitySentence(visibility: AgentVisibility): string {
  return VISIBILITIES.find((v) => v.id === visibility)?.sentence ?? "";
}
