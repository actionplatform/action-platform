import type { ReactNode } from "react";

export function OverviewColumns({ health, branch, activity, side }: { health: ReactNode; branch: ReactNode; activity: ReactNode; side: ReactNode }) {
  return (
    <div className="mt-4 grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,2fr)_minmax(320px,1fr)]">
      <div className="min-w-0 space-y-4">
        {health}
        {branch}
        {activity}
      </div>
      <div className="min-w-0 space-y-4">{side}</div>
    </div>
  );
}
