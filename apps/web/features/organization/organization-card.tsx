"use client";

import { Pencil } from "lucide-react";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Field, Input } from "@/components/ui/input";
import { Panel, PanelHeader } from "@/components/ui/panel";
import { StickyActions } from "@/components/ui/sticky-actions";
import { updateOrganization } from "./actions";

const SLUG = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

export function OrganizationCard({ name, slug, role, canManage }: { name: string; slug: string; role: string; canManage: boolean }) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(name);
  const [draftSlug, setDraftSlug] = useState(slug);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const trimmed = draft.trim();
  const nextSlug = draftSlug.trim();
  const slugChanged = nextSlug !== slug;
  const valid = trimmed.length >= 1 && trimmed.length <= 100 && nextSlug.length >= 2 && nextSlug.length <= 63 && SLUG.test(nextSlug);
  const changed = trimmed !== name || slugChanged;

  function open() {
    setDraft(name);
    setDraftSlug(slug);
    setError(null);
    setEditing(true);
  }

  function save() {
    start(async () => {
      setError(null);
      const r = await updateOrganization({ ...(trimmed !== name ? { name: trimmed } : {}), ...(slugChanged ? { slug: nextSlug } : {}) });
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
        <form className="p-4" onSubmit={(e) => { e.preventDefault(); if (valid && changed) save(); }}>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <Field label="Name"><Input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={100} autoFocus required /></Field>
            <Field label="Slug" hint="Lowercase letters, digits and single hyphens."><Input value={draftSlug} onChange={(e) => setDraftSlug(e.target.value)} maxLength={63} className="font-mono" required /></Field>
          </div>
          {slugChanged && (
            <div className="mt-3 rounded-md border border-border px-3 py-2 text-[13px] text-secondary">
              Links and scripts that use <span className="font-mono text-foreground">{slug}</span> keep working: the old slug stays as an alias of this organization. It cannot be taken by another organization.
            </div>
          )}
          <StickyActions className="mt-3 flex items-center gap-2">
            <Button size="sm" type="submit" disabled={pending || !valid || !changed}>{pending ? "Saving…" : "Save"}</Button>
            <Button size="sm" type="button" variant="outline" disabled={pending} onClick={() => setEditing(false)}>Cancel</Button>
          </StickyActions>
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
