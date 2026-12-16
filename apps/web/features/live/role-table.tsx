import { Panel, PanelHeader } from "@/components/ui/panel";
import { ROLE_ROWS } from "./model";

export function RoleTable() {
  return (
    <Panel aria-label="What each role sees">
      <PanelHeader title="What each role sees" description="Within the audience you choose above. Roles come from Team settings." />
      <dl>
        {ROLE_ROWS.map((r) => (
          <div key={r.role} className="grid grid-cols-1 gap-1 border-b border-border-subtle px-4 py-3 text-sm last:border-b-0 sm:grid-cols-[160px_minmax(0,1fr)] sm:gap-4">
            <dt className="font-medium">{r.role}</dt>
            <dd className="text-secondary">{r.sees}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}
