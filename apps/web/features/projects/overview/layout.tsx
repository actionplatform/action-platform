import type { ReactNode } from "react";

export function OverviewColumns({ health, branch, scopes = null, activity, side }: { health: ReactNode; branch: ReactNode; scopes?: ReactNode; activity: ReactNode; side: ReactNode }) {
  return (
    <div className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)]">
      <div className="min-w-0 space-y-4">
        {health}
        {branch}
        {scopes}
        {activity}
      </div>
      <div className="min-w-0 space-y-4">{side}</div>
    </div>
  );
}
