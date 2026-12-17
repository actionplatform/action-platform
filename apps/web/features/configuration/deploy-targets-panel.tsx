"use client";

import { ArrowRightLeft, Cloud, MoreHorizontal, Package, Pencil, Plus, Trash2, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import { BrandIcon } from "@/components/ui/brand-icon";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { HeldNotice } from "@/components/ui/held-notice";
import { ListFooter } from "@/components/ui/list-footer";
import { Menu } from "@/components/ui/menu";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import { PluginIcon } from "@/components/ui/plugin-icon";
import type { Grants } from "@/lib/permissions";
import type { Held } from "@/lib/types";
import { usePaged } from "@/lib/use-paged";
import type { DeployTargetList, DeployTargetRow } from "@/lib/v1";
import { removeDeployTarget } from "./actions";
import { ChangeRunDialog } from "./change-run-dialog";
import type { ChangeFlow } from "./change-runs";
import { DeployTargetDialog } from "./deploy-target-dialog";
import { MigrateNameDialog } from "./migrate-name-dialog";
import { kindOf, OVERLAY_LABEL, overlaps, runnerLabel, scopesLabel } from "./deploy-targets";

type Props = { projectId: string; appId: string; data: DeployTargetList; can: boolean; grants: Grants; flow: ChangeFlow };

export function DeployTargetsPanel({ projectId, appId, data, can, grants, flow }: Props) {
  const router = useRouter();
  const page = usePaged(data.targets, "targets");
  const [editing, setEditing] = useState<DeployTargetRow | "new" | null>(null);
  const [removing, setRemoving] = useState<DeployTargetRow | null>(null);
  const [applying, setApplying] = useState<DeployTargetRow | null>(null);
  const [migrating, setMigrating] = useState<DeployTargetRow | null>(null);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [held, setHeld] = useState<Held | null>(null);
  const shared = overlaps(data);
  const reachable = data.kinds.some((k) => k.connected);
  const release = !!grants["app.release"];

  const remove = async () => {
    if (!removing) return;
    setPending(true);
    const r = await removeDeployTarget(projectId, appId, removing.name);
    setPending(false);
    setRemoving(null);
    if (r.ok) { setError(null); setHeld("held" in r ? r.held : null); router.refresh(); } else setError(r.error);
  };

  return (
    <Panel>
      <PanelHeader
        title="Deploy targets"
        description="Where each release goes, which scopes a target serves and who runs it."
        aside={can && <Button size="sm" onClick={() => setEditing("new")} disabled={!reachable} title={reachable ? undefined : "No deploy kind is connected yet. Connect a plugin first."}><Plus className="size-4" strokeWidth={1.75} /> Add target</Button>}
      />
      <PanelBody className="space-y-3">
        {data.targets.length === 0 ? (
          <p className="text-sm text-secondary">No deploy target. Add one, or apply a cloud overlay below.</p>
        ) : (
          <div className="overflow-hidden rounded-md border border-border">
            <ul className="divide-y divide-border-subtle" aria-label="Deploy targets">
              {page.items.map((t) => {
                const kind = kindOf(data, t.kind);
                const overlay = OVERLAY_LABEL[t.overlay];
                const legacy = t.legacy_names ?? [];
                const edit = can && (release || !t.guarded);
                const migrate = release && legacy.length > 0 ? [{ label: "Migrate name", icon: <ArrowRightLeft className="size-4" strokeWidth={1.75} />, onSelect: () => setMigrating(t) }] : [];
                return (
                  <li key={t.name} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-3 py-2.5 text-sm">
                    <div className="flex min-w-0 flex-1 basis-56 items-center gap-2.5">
                      {kind?.icon ? <BrandIcon src={kind.icon} title={kind.label} /> : <PluginIcon slug={t.kind} fallback={kind?.source === "plugin" ? <Cloud className="size-5 shrink-0 text-secondary" strokeWidth={1.5} /> : <Package className="size-5 shrink-0 text-secondary" strokeWidth={1.5} />} />}
                      <div className="min-w-0">
                        <div className="truncate font-mono">{t.name}</div>
                        <div className="truncate text-xs text-secondary">{kind?.label ?? t.kind}{kind && kind.label !== t.kind ? ` · ${t.kind}` : ""}</div>
                      </div>
                    </div>
                    <div className="basis-40 text-[13px]"><span className="block text-xs text-secondary">Scopes</span>{scopesLabel(t.stages)}</div>
                    <div className="basis-48 text-[13px]"><span className="block text-xs text-secondary">Runs on</span><span className="flex items-center gap-1.5"><PluginIcon slug={t.run_by} className="size-4" fallback={null} />{runnerLabel(t)}</span></div>
                    <div className="flex basis-36 flex-wrap gap-1.5">
                      <Badge tone={overlay.tone}>{overlay.label}</Badge>
                      {legacy.length > 0 && <Badge tone="warning">{`Old name in ${legacy.join(", ")}`}</Badge>}
                    </div>
                    {(edit || migrate.length > 0) && (
                      <Menu
                        label={`Actions for ${t.name}`}
                        trigger={({ toggle, id }) => <Button size="sm" variant="ghost" aria-label={`Actions for ${t.name}`} aria-haspopup="menu" aria-controls={id} onClick={toggle}><MoreHorizontal className="size-4" strokeWidth={1.75} /></Button>}
                        items={[
                          ...(edit ? [{ label: "Edit", icon: <Pencil className="size-4" strokeWidth={1.75} />, onSelect: () => setEditing(t) }] : []),
                          ...(edit && t.overlay === "missing" ? [{ label: "Apply overlay", icon: <Upload className="size-4" strokeWidth={1.75} />, onSelect: () => setApplying(t) }] : []),
                          ...migrate,
                          ...(edit ? ["separator" as const, { label: "Remove", danger: true, icon: <Trash2 className="size-4" strokeWidth={1.75} />, onSelect: () => setRemoving(t) }] : []),
                        ]}
                      />
                    )}
                  </li>
                );
              })}
            </ul>
            <ListFooter paging={page} shown={page.items.length} noun={["target", "targets"]} pageKey="targets" />
          </div>
        )}
        {shared.length > 0 && (
          <p className="text-xs text-secondary">
            {shared.map((s) => `${s.scope} is served by ${s.targets.join(" and ")}`).join("; ")}. A deploy to a scope runs every target that serves it.
          </p>
        )}
        {held && <HeldNotice held={held} />}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </PanelBody>
      {editing && (
        <DeployTargetDialog
          open
          key={editing === "new" ? "new" : editing.name}
          onClose={() => setEditing(null)}
          projectId={projectId}
          appId={appId}
          data={data}
          row={editing === "new" ? null : editing}
          release={release}
          onSaved={(next) => { setEditing(null); setError(null); setHeld(next); router.refresh(); }}
        />
      )}
      {migrating && <MigrateNameDialog open onClose={() => setMigrating(null)} projectId={projectId} appId={appId} target={migrating} />}
      {applying && <ChangeRunDialog open onClose={() => setApplying(null)} projectId={projectId} appId={appId} can={grants} overlay={applying.name} defaultMode={flow.defaultMode} scopes={flow.scopes} />}
      <ConfirmDialog
        open={!!removing}
        onClose={() => setRemoving(null)}
        title={`Remove ${removing?.name ?? "target"}?`}
        description="The target leaves the platform's configuration. Files an overlay added stay in the repository; releases already deployed are not touched."
        confirmLabel="Remove target"
        danger
        pending={pending}
        onConfirm={remove}
      />
    </Panel>
  );
}
