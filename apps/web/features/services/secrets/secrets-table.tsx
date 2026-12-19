"use client";

import { LockKeyhole, MoreHorizontal } from "lucide-react";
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

export function SecretsTable({ projectId, appId, secrets, canWrite, canDelete = false, saved = null }: { projectId: string; appId: string; secrets: SecretRow[]; canWrite: boolean; canDelete?: boolean; saved?: string | null }) {
  const router = useRouter();
  const page = usePaged(secrets);
  const base = `/projects/${projectId}/apps/${appId}/services/secrets`;
  const [removing, setRemoving] = useState<SecretRow | null>(null);
  const [notice, setNotice] = useState<string | null>(saved);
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
    ...(canWrite ? [{ label: "Update value", onSelect: () => router.push(`${base}/${encodeURIComponent(s.id)}`) }] : []),
    ...(canWrite ? s.scopes.filter((x) => x.state !== "applied").map((x) => ({ label: `Retry ${x.scope}`, onSelect: () => retry(s, x.scope) })) : []),
    ...(canDelete ? [{ label: "Delete", onSelect: () => { setError(null); setRemoving(s); } }] : []),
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
        newHref={canWrite ? `${base}/new` : null}
        newLabel="New secret"
        empty={{ icon: LockKeyhole, title: "No secrets yet", text: canWrite ? "Create one with New secret; its value goes straight to the backend." : "Someone with secrets.write creates them." }}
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
            render: (s) => canWrite || canDelete ? <Menu label={`Actions for ${s.name}`} items={actions(s)} trigger={({ toggle, open, id }) => <Button size="icon" variant="ghost" aria-label={`Actions for ${s.name}`} aria-haspopup="menu" aria-expanded={open} aria-controls={id} disabled={pending} onClick={toggle}><MoreHorizontal className="size-4" strokeWidth={1.75} /></Button>} /> : null,
          },
        ]}
      />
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
