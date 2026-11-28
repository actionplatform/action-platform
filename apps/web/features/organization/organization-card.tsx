"use client";

import { Pencil } from "lucide-react";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { renameOrganization } from "./actions";

export function OrganizationCard({ name, slug, role, canManage }: { name: string; slug: string; role: string; canManage: boolean }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const trimmed = draft.trim();
  const valid = trimmed.length >= 1 && trimmed.length <= 100;

  function open() {
    setDraft(name);
    setError(null);
    setEditing(true);
  }

  function save() {
    start(async () => {
      setError(null);
      const r = await renameOrganization(trimmed);
      if (r.ok) setEditing(false);
      else setError(r.error);
    });
  }

  return (
    <Panel>
      <PanelHeader
        title="Organization"
        aside={canManage && !editing ? <Button size="sm" variant="outline" onClick={open}><Pencil className="size-3.5" strokeWidth={1.75} /> Edit</Button> : undefined}
      />
      {editing ? (
        <form className="p-4" onSubmit={(e) => { e.preventDefault(); if (valid && trimmed !== name) save(); }}>
          <Field label="Name"><Input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={100} autoFocus required /></Field>
          <div className="mt-3 flex items-center gap-2">
            <Button size="sm" type="submit" disabled={pending || !valid || trimmed === name}>{pending ? "Saving…" : "Save"}</Button>
            <Button size="sm" type="button" variant="outline" disabled={pending} onClick={() => setEditing(false)}>Cancel</Button>
          </div>
          {error && <div className="mt-3 rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
        </form>
      ) : (
        <dl className="grid grid-cols-1 gap-4 p-4 text-sm sm:grid-cols-2">
          <div><dt className="text-xs text-secondary">Name</dt><dd className="mt-0.5 font-medium">{name}</dd></div>
          <div><dt className="text-xs text-secondary">Slug</dt><dd className="mt-0.5 font-mono">{slug}</dd></div>
          <div><dt className="text-xs text-secondary">Your role</dt><dd className="mt-0.5">{role}</dd></div>
        </dl>
      )}
    </Panel>
  );
}
