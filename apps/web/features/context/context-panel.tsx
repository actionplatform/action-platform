"use client";

import { NotebookPen, Plus, Search } from "lucide-react";
import { usePathname, useRouter } from "next/navigation";
import { type FormEvent, useState, useTransition } from "react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { ListFooter } from "@/components/ui/list-footer";
import { Panel, PanelBody, PanelHeader } from "@/components/ui/panel";
import type { ContextEntries, ContextEntry } from "@/lib/api/context";
import { relativeTime } from "@/lib/time";
import { usePaged } from "@/lib/use-paged";
import { EntryEditor } from "./entry-editor";
import { Markdown } from "./markdown";
import { deleteEntry } from "./actions";

type Editing = { entry: ContextEntry | null } | null;

export function ContextPanel({ projectId, appId, entries, q, tag }: { projectId: string; appId: string | null; entries: ContextEntries; q: string; tag: string }) {
  const router = useRouter();
  const pathname = usePathname();
  const page = usePaged(entries.items, "entries");
  const [search, setSearch] = useState(q);
  const [editing, setEditing] = useState<Editing>(null);
  const [removing, setRemoving] = useState<ContextEntry | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const filtered = q !== "" || tag !== "";
  const tags = Array.from(new Set([...entries.items.flatMap((e) => e.tags), ...(tag ? [tag] : [])])).sort();

  const go = (nextQ: string, nextTag: string) => {
    const params = new URLSearchParams();

    if (nextQ) params.set("q", nextQ);
    if (nextTag) params.set("tag", nextTag);

    const qs = params.toString();
    router.push(qs ? `${pathname}?${qs}` : pathname);
  };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    go(search.trim(), tag);
  };

  const remove = () => start(async () => {
    if (!removing) return;

    const r = await deleteEntry(projectId, appId, removing.id);

    if (!r.ok) {
      setError(r.error);
      return;
    }

    setRemoving(null);
    router.refresh();
  });

  return (
    <>
      <Panel>
        <PanelHeader
          title="Context"
          description="Short Markdown notes kept on the platform for this project or app."
          aside={entries.can_write ? <Button size="sm" onClick={() => setEditing({ entry: null })}><Plus className="size-4" />New entry</Button> : undefined}
        />
        <PanelBody className="flex flex-col gap-3">
          <form role="search" onSubmit={submit} className="flex gap-2">
            <Input aria-label="Search context" type="search" placeholder="Search title and body" value={search} onChange={(e) => setSearch(e.target.value)} maxLength={200} />
            <Button type="submit" variant="outline"><Search className="size-4" />Search</Button>
          </form>
          {tags.length > 0 && (
            <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by tag">
              {tags.map((t) => (
                <button key={t} type="button" aria-pressed={t === tag} onClick={() => go(q, t === tag ? "" : t)} className="rounded-full focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-foreground">
                  <Badge tone={t === tag ? "inverse" : "neutral"}>{t}</Badge>
                </button>
              ))}
            </div>
          )}
        </PanelBody>
      </Panel>
      {entries.items.length === 0 ? (
        <EmptyState
          icon={NotebookPen}
          title={filtered ? "No entries match" : "No context entries yet"}
          text={filtered ? "Nothing matches this search or tag." : entries.can_write ? "Add one with New entry." : undefined}
        />
      ) : (
        <ul className="mt-4 flex flex-col gap-3">
          {page.items.map((e) => (
            <li key={e.id}>
              <Panel>
                <PanelHeader
                  title={e.title}
                  description={`Updated ${relativeTime(e.updated_at)}`}
                  aside={(entries.can_write || entries.can_delete) ? (
                    <div className="flex gap-2">
                      {entries.can_write && <Button size="sm" variant="outline" onClick={() => setEditing({ entry: e })} aria-label={`Edit ${e.title}`}>Edit</Button>}
                      {entries.can_delete && <Button size="sm" variant="destructive" onClick={() => { setError(null); setRemoving(e); }} aria-label={`Delete ${e.title}`}>Delete</Button>}
                    </div>
                  ) : undefined}
                />
                <PanelBody className="flex flex-col gap-3">
                  {e.tags.length > 0 && <div className="flex flex-wrap gap-1.5">{e.tags.map((t) => <Badge key={t}>{t}</Badge>)}</div>}
                  <Markdown source={e.body} />
                </PanelBody>
              </Panel>
            </li>
          ))}
        </ul>
      )}
      <ListFooter framed paging={page} shown={page.items.length} noun={["entry", "entries"]} pageKey="entries" />
      {editing && (
        <EntryEditor
          key={editing.entry?.id ?? "new"}
          projectId={projectId}
          appId={appId}
          entry={editing.entry}
          onClose={() => setEditing(null)}
          onSaved={() => { setEditing(null); router.refresh(); }}
        />
      )}
      <ConfirmDialog
        open={removing !== null}
        onClose={() => { if (!pending) setRemoving(null); }}
        title={removing ? `Delete ${removing.title}?` : ""}
        description="The entry is removed for everyone."
        confirmLabel="Delete entry"
        danger
        pending={pending}
        onConfirm={remove}
      >
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </ConfirmDialog>
    </>
  );
}
