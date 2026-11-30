"use client";

import { Save, Target } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { ActionField, ActionFields, ActionForm } from "@/components/ui/action-form";
import { HeldNotice } from "@/components/ui/held-notice";
import { Hint } from "@/components/ui/hint";
import { Input } from "@/components/ui/input";
import { SegmentedControl } from "@/components/ui/segmented";
import { Select } from "@/components/ui/select";
import { ACCEPTS, CRITICALITY, type Criticality, type Scope, type Scopes } from "@/lib/scope-kinds";
import type { Held } from "@/lib/types";
import { RunAlert, summarize } from "@/features/deployments";
import { CriticalityBadge } from "./criticality-badge";
import { createScope, updateScope } from "./actions";

const SLUG = /^[a-z0-9][a-z0-9-]{0,62}$/;

export function ScopeForm({ projectId, appId, base, vocabulary, scope = null, canEdit, canManage }: {
  projectId: string;
  appId: string;
  base: string;
  vocabulary: Pick<Scopes, "kinds" | "criticalities" | "default_kind">;
  scope?: Scope | null;
  canEdit: boolean;
  canManage: boolean;
}) {
  const router = useRouter();
  const editing = scope !== null;
  const [name, setName] = useState(scope?.name ?? "");
  const [kind, setKind] = useState(scope?.kind ?? vocabulary.default_kind);
  const [criticality, setCriticality] = useState<Criticality>((scope?.criticality as Criticality) ?? "low");
  const [error, setError] = useState<string | null>(null);
  const [held, setHeld] = useState<Held | null>(null);
  const [pending, start] = useTransition();

  const validName = SLUG.test(name.trim());
  const blocker = !canEdit ? "Your role cannot change the configuration." : !validName ? "Name: lowercase letters, digits and hyphens." : null;
  const meta = CRITICALITY[criticality];

  const save = () => start(async () => {
    setError(null);
    setHeld(null);
    const body = { name: name.trim(), kind, criticality };
    const r = editing ? await updateScope(projectId, appId, scope!.name, body) : await createScope(projectId, appId, body);
    if (!r.ok) { setError(r.error); return; }
    if ("held" in r) { setHeld(r.held); return; }
    router.push(`${base}/scopes`);
    router.refresh();
  });

  return (
    <ActionForm
      title={editing ? `Edit scope ${scope!.name}` : "New scope"}
      primary={{ label: editing ? "Save scope" : "Create scope", icon: editing ? Save : Target, onClick: save, disabled: !!blocker || !!held, busy: pending, busyLabel: "Saving…" }}
      blocker={error ? null : blocker}
      summary={[{ label: "Name", value: name || "—" }, { label: "Kind", value: kind }, { label: "Criticality", value: meta.label }, { label: "Accepts", value: ACCEPTS[criticality].join(", ") }]}
      alerts={error ? <RunAlert tone="danger" title="Could not save the scope" summary={summarize(error)} log={error} /> : held ? <HeldNotice held={held} /> : undefined}
    >
      <ActionFields>
        <ActionField label="Name" hint={<Hint text="Unique within the app: dev, staging, prod-eu, nightly-jobs. The plugin sees it as the stage — aws/lambda names the stack <prefix>-<name>." />}>
          <Input className="h-[42px] rounded-[7px] font-mono" value={name} onChange={(e) => setName(e.target.value)} placeholder="staging" disabled={editing || !canEdit} autoFocus={!editing} />
        </ActionField>
        <ActionField label="Kind" hint={<Hint text="What runs there: web answers HTTP, job runs to completion, worker consumes a queue, static is files behind a CDN, library is published to a registry or released as binaries or app builds. A new scope starts on the kind of the app's project type." />}>
          <Select size="lg" mono value={kind} onChange={setKind} options={vocabulary.kinds.map((k) => ({ value: k, label: k }))} disabled={!canEdit} />
        </ActionField>
        <ActionField label="Criticality" hint={<Hint text={canManage ? meta.hint : `${meta.hint} Only a maintainer, an admin or an owner changes it.`} />}>
          {canManage ? (
            <SegmentedControl label="Criticality" value={criticality} onChange={setCriticality} options={vocabulary.criticalities.map((c) => ({ id: c as Criticality, label: CRITICALITY[c as Criticality]?.label ?? c }))} />
          ) : (
            <div className="flex h-[42px] items-center"><CriticalityBadge value={criticality} /></div>
          )}
        </ActionField>
      </ActionFields>
    </ActionForm>
  );
}
