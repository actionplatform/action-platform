import { Shield } from "lucide-react";
import Link from "next/link";
import { SettingsCard } from "@/components/ui/settings-card";
import { ROLE_ROWS } from "./model";

export function RoleTable({ teamHref, className }: { teamHref: string; className?: string }) {
  return (
    <SettingsCard icon={Shield} title="Role permissions" description="Maximum access when full logs are enabled. Viewers never see log lines." className={className}>
      <table className="w-full table-fixed text-sm">
        <thead>
          <tr className="text-left text-xs text-muted-foreground">
            <th scope="col" className="h-8 w-[45%] font-medium">Role</th>
            <th scope="col" className="h-8 font-medium">Access</th>
          </tr>
        </thead>
        <tbody>
          {ROLE_ROWS.map((r) => (
            <tr key={r.role} className="h-11 border-t border-border-subtle">
              <th scope="row" className="break-words pr-3 text-left font-medium">{r.role}</th>
              <td className="break-words text-secondary">{r.access}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <Link href={teamHref} className="mt-auto inline-flex min-h-11 items-center gap-1 self-start text-sm text-secondary underline-offset-4 hover:text-foreground hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
        Team settings <span aria-hidden>↗</span>
      </Link>
    </SettingsCard>
  );
}
