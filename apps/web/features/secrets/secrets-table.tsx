"use client";

import { LockKeyhole, MoreHorizontal, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Cell, DataTable } from "@/components/ui/data-table";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Menu } from "@/components/ui/menu";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import type { SecretRow } from "@/lib/v1";
import { removeSecret, retrySecret } from "./actions";
import { scopeTone } from "./catalog";
import { SecretDialog } from "./secret-dialog";

export function SecretsTable({ projectId, appId, secrets, scopes, canManage }: { projectId: string; appId: string; secrets: SecretRow[]; scopes: string[]; canManage: boolean }) {
  const router = useRouter();
  const page = usePaged(secrets);
  const [editing, setEditing] = useState<SecretRow | "new" | null>(null);
  const [removing, setRemoving] = useState<SecretRow | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const retry = (secret: SecretRow, scope: string) => {
    setNotice(null);
    start(async () => {
      const r = await retrySecret(projectId, appId, secret.id, scope);
      setNotice(r.ok ? `${secret.name} written again to ${scope}.` : r.error);
      router.refresh();
    });
  };

  const actions = (s: SecretRow) => [
    { label: "Update value", onSelect: () => setEditing(s) },
    ...s.scopes.filter((x) => x.state !== "applied").map((x) => ({ label: `Retry ${x.scope}`, onSelect: () => retry(s, x.scope) })),
    { label: "Delete", onSelect: () => { setError(null); setRemoving(s); } },
  ];

  return (
    <>
      {notice && <p role="status" className="mb-4 rounded-md border border-border px-3 py-2 text-sm">{notice}</p>}
      <DataTable
        title="Secrets"
        description="Names and where each is applied; values live only in the organization's secrets backend."
        rows={page.items}
        paging={page}
        rowKey={(s) => s.id}
        noun={["secret", "secrets"]}
        action={canManage ? <Button size="sm" onClick={() => setEditing("new")}><Plus className="size-4" strokeWidth={1.75} aria-hidden="true" /> New secret</Button> : undefined}
        empty={{ icon: LockKeyhole, title: "No secrets yet", text: canManage ? "Create one with New secret; its value goes straight to the backend." : "Someone with secrets.manage creates them." }}
        columns={[
          { key: "name", label: "Name", width: 28, render: (s) => <Cell mono className="font-medium">{s.name}</Cell> },
          {
            key: "scopes",
            label: "Scopes",
            width: 38,
            render: (s) => (
              <div className="flex min-w-0 flex-wrap gap-1.5">
                {s.scopes.map((x) => <Badge key={x.scope} tone={scopeTone(x.state)} title={x.error || undefined} className="max-w-full break-all">{x.scope} · {x.state}</Badge>)}
              </div>
            ),
          },
          { key: "version", label: "Version", width: 10, numeric: true, hideBelow: "md", render: (s) => <Cell muted>v{s.version}</Cell> },
          { key: "updated", label: "Updated", width: 16, hideBelow: "md", render: (s) => <Cell muted>{relativeTime(s.updated_at)}</Cell> },
          {
            key: "actions",
            label: "Actions",
            width: 8,
            actions: true,
            render: (s) => canManage ? <Menu label={`Actions for ${s.name}`} items={actions(s)} trigger={({ toggle, open, id }) => <Button size="icon" variant="ghost" aria-label={`Actions for ${s.name}`} aria-haspopup="menu" aria-expanded={open} aria-controls={id} disabled={pending} onClick={toggle}><MoreHorizontal className="size-4" strokeWidth={1.75} /></Button>} /> : null,
          },
        ]}
      />
      {editing && (
        <SecretDialog
          projectId={projectId}
          appId={appId}
          scopes={scopes}
          secret={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(row) => {
            setEditing(null);
            const failed = row.scopes.filter((x) => x.state === "failed").map((x) => x.scope);
            setNotice(failed.length ? `${row.name} saved; the backend refused ${failed.join(", ")}: retry from its menu.` : `${row.name} saved as v${row.version}.`);
            router.refresh();
          }}
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        onClose={() => { if (!pending) setRemoving(null); }}
        title={removing ? `Delete secret ${removing.name}?` : ""}
        description="Its value is removed from every scope in the backend, then the secret goes."
        confirmLabel="Delete secret"
        danger
        pending={pending}
        onConfirm={() => start(async () => {
          if (!removing) return;

          const r = await removeSecret(projectId, appId, removing.id);

          if (!r.ok) {
            setError(r.error);
            return;
          }

          if (r.data) setNotice(`The backend kept ${removing.name} in ${r.data.scopes.map((x) => x.scope).join(", ")}; delete again to retry.`);

          setRemoving(null);
          router.refresh();
        })}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </ConfirmDialog>
    </>
  );
}
