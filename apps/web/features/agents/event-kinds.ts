import {
  Circle,
  CircleCheck,
  CircleDot,
  CircleX,
  Eye,
  FileText,
  FlaskConical,
  Flag,
  GitBranch,
  GitCommit,
  GitPullRequest,
  LoaderCircle,
  OctagonAlert,
  Scale,
  Upload,
  type LucideIcon,
} from "lucide-react";
import { toneOf } from "./status";

const KIND: Record<string, string> = {
  branch: "Branch",
  branch_created: "Branch created",
  commit: "Commit",
  push: "Push",
  pull_request: "Pull request",
  pull_request_opened: "Pull request opened",
  pull_request_merged: "Pull request merged",
  issue_created: "Issue created",
  ci_run: "CI run",
  test_result: "Tests",
  note: "Note",
  milestone: "Milestone",
  review: "Review",
  decision: "Decision",
  blocker: "Blocker",
};

const ICON: Record<string, LucideIcon> = {
  branch: GitBranch,
  branch_created: GitBranch,
  commit: GitCommit,
  push: Upload,
  pull_request: GitPullRequest,
  pull_request_opened: GitPullRequest,
  pull_request_merged: GitPullRequest,
  issue_created: CircleDot,
  test_result: FlaskConical,
  note: FileText,
  milestone: Flag,
  review: Eye,
  decision: Scale,
  blocker: OctagonAlert,
};

const LINK: Record<string, string> = {
  ci_run: "View run",
  pull_request: "View pull request",
  pull_request_opened: "View pull request",
  pull_request_merged: "View pull request",
};

export function kindLabel(kind: string): string {
  return KIND[kind] ?? kind.replace(/_/g, " ");
}

export function linkLabel(kind: string): string {
  return LINK[kind] ?? "Open";
}

export function kindIcon(kind: string, status: string | null): LucideIcon {
  if (kind === "ci_run") {
    const tone = toneOf(status);

    if (tone === "success") return CircleCheck;

    if (tone === "danger") return CircleX;

    if (tone === "info" || status === "pending" || status === "queued") return LoaderCircle;

    return Circle;
  }

  return ICON[kind] ?? Circle;
}
