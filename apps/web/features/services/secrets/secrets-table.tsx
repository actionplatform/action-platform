"use client";

import { LockKeyhole, MoreHorizontal, SearchX } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMemo, useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Cell, DataTable } from "@/components/ui/data-table";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Hint } from "@/components/ui/hint";
import { Menu, type MenuItem } from "@/components/ui/menu";
import { useResetPage } from "@/lib/use-page-reset";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import type { SecretRow } from "@/lib/v1";
import { removeSecret, retrySecret } from "./actions";
import { filterSecrets, scopesOf, scopeTone, SHOWN_SCOPES } from "./catalog";
import { FilterBar } from "../components/filter-bar";
import { useSearchAndPick } from "../hooks/use-url-filters";

const ALL = "all";

function ScopeBadges({ secret }: { secret: SecretRow }) {
  const shown = secret.scopes.slice(0, SHOWN_SCOPES);
  const rest = secret.scopes.slice(SHOWN_SCOPES);

  return (
    <div className="flex min-w-0 flex-wrap items-center gap-1.5">
      {shown.map((x) => <Badge key={x.scope} tone={scopeTone(x.state)} title={x.error || undefined} className="max-w-full break-all">{x.scope} · {x.state}</Badge>)}
      {rest.length > 0 && (
        <Hint text={rest.map((x) => `${x.scope} · ${x.state}`).join(", ")}>
          <Badge tabIndex={0} aria-label={`${rest.length} more scopes: ${rest.map((x) => `${x.scope} ${x.state}`).join(", ")}`} className="cursor-default focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">+{rest.length}</Badge>
        </Hint>
      )}
    </div>
  );
}

export function SecretsTable({ projectId, appId, secrets, canWrite, canDelete = false, saved = null }: { projectId: string; appId: string; secrets: SecretRow[]; canWrite: boolean; canDelete?: boolean; saved?: string | null }) {
  const router = useRouter();
  const params = useSearchParams();
  const { search, setSearch, pick, setPick, query, dirty, clear } = useSearchAndPick(params.get("q") ?? "", params.get("scope") ?? "", "scope");
  const filtered = useMemo(() => filterSecrets(secrets, query, pick), [secrets, query, pick]);
  const scopes = useMemo(() => scopesOf(secrets), [secrets]);
  const page = usePaged(filtered);
  const base = `/projects/${projectId}/apps/${appId}/services/secrets`;
  const [removing, setRemoving] = useState<SecretRow | null>(null);
  const [notice, setNotice] = useState<string | null>(saved);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  useResetPage("", query, pick);

  const retry = (secret: SecretRow, scope: string) => {
    setNotice(null);
    start(async () => {
      const r = await retrySecret(projectId, appId, secret.id, scope);
      setNotice(r.ok ? `${secret.name} written again to ${scope}.` : r.error);
      router.refresh();
    });
  };

  const actions = (s: SecretRow): (MenuItem | "separator")[] => {
    const edit = `${base}/${encodeURIComponent(s.id)}`;
    const safe: MenuItem[] = canWrite
      ? [
          { label: "Update value", onSelect: () => router.push(edit) },
          { label: "Manage scopes", onSelect: () => router.push(edit) },
          ...s.scopes.filter((x) => x.state !== "applied").map((x) => ({ label: `Apply to ${x.scope}`, onSelect: () => retry(s, x.scope) })),
        ]
      : [];
    const danger: MenuItem[] = canDelete ? [{ label: "Delete", danger: true, onSelect: () => { setError(null); setRemoving(s); } }] : [];

    return safe.length > 0 && danger.length > 0 ? [...safe, "separator", ...danger] : [...safe, ...danger];
  };

  return (
    <div className="space-y-4">
      {notice && <p role="status" className="rounded-lg border border-border px-3 py-2 text-sm">{notice}</p>}
      {secrets.length > 0 && (
        <FilterBar
          search={search}
          onSearch={setSearch}
          placeholder="Search secrets..."
          searchLabel="Search secrets"
          selectLabel="Filter by scope"
          value={pick || ALL}
          onSelect={(v) => setPick(v === ALL ? "" : v)}
          options={[{ value: ALL, label: "All scopes" }, ...scopes.map((s) => ({ value: s, label: s }))]}
          dirty={dirty}
          onClear={clear}
        />
      )}
      <DataTable
        headless
        title="Secrets"
        rows={page.items}
        paging={page}
        rowKey={(s) => s.id}
        noun={["secret", "secrets"]}
        empty={
          secrets.length === 0
            ? { icon: LockKeyhole, title: "No secrets yet", text: canWrite ? "Create one with New secret; its value goes straight to the backend." : "Someone with secrets.write creates them." }
            : { icon: SearchX, title: "No secrets found", text: "Nothing matches the search and scope.", action: <Button variant="outline" size="sm" onClick={clear}>Clear filters</Button> }
        }
        columns={[
          { key: "name", label: "Name", width: 28, render: (s) => <Cell mono className="font-medium">{s.name}</Cell> },
          { key: "scopes", label: "Scopes", width: 38, render: (s) => <ScopeBadges secret={s} /> },
          { key: "version", label: "Version", width: 10, numeric: true, hideBelow: "md", render: (s) => <Cell muted>v{s.version}</Cell> },
          { key: "updated", label: "Updated", width: 16, hideBelow: "md", render: (s) => <Cell muted>{relativeTime(s.updated_at)}</Cell> },
          {
            key: "actions",
            label: "Actions",
            width: 8,
            actions: true,
            render: (s) => {
              const items = actions(s);

              return items.length > 0 ? <Menu label={`Actions for ${s.name}`} items={items} trigger={({ toggle, open, id }) => <Button size="icon" variant="ghost" aria-label={`Actions for ${s.name}`} title={`Actions for ${s.name}`} aria-haspopup="menu" aria-expanded={open} aria-controls={id} disabled={pending} onClick={toggle}><MoreHorizontal className="size-4" strokeWidth={1.75} /></Button>} /> : null;
            },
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
    </div>
  );
}
