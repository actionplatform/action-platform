"use client";

import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import type { ContextEntry } from "@/lib/api/context";
import { Markdown } from "./markdown";
import { changeEntry, createEntry, saveProposal } from "./actions";

export const MAX_BODY_BYTES = 8 * 1024;
const MAX_TAGS = 10;
const TAG = /^[A-Za-z0-9._-]{1,32}$/;

export function parseTags(raw: string): string[] {
  return Array.from(new Set(raw.split(/[\s,]+/).filter(Boolean).map((t) => t.toLowerCase())));
}

export function byteLength(text: string): number {
  return new TextEncoder().encode(text).length;
}

function blockerOf(title: string, body: string, tags: string[]): string | null {
  if (!title.trim()) return "Give the entry a title.";
  if (byteLength(body) > MAX_BODY_BYTES) return `The body is over ${MAX_BODY_BYTES / 1024} KB.`;
  if (tags.length > MAX_TAGS) return `At most ${MAX_TAGS} tags.`;
  if (tags.some((t) => !TAG.test(t))) return "Tags use letters, digits, dots, underscores and hyphens, up to 32 characters.";

  return null;
}

export function EntryEditor({ projectId, appId, entry, onClose, onSaved }: { projectId: string; appId: string | null; entry: ContextEntry | null; onClose: () => void; onSaved: () => void }) {
  const [title, setTitle] = useState(entry?.title ?? "");
  const [body, setBody] = useState(entry?.body ?? "");
  const [tagText, setTagText] = useState(entry?.tags.join(", ") ?? "");
  const [preview, setPreview] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const tags = parseTags(tagText);
  const blocker = blockerOf(title, body, tags);
  const size = byteLength(body);

  const save = () => start(async () => {
    setError(null);
    const payload = { title: title.trim(), body, tags };
    const r = entry?.state === "proposed" && appId
      ? await saveProposal(projectId, appId, entry.id, payload)
      : entry ? await changeEntry(projectId, appId, entry.id, payload) : await createEntry(projectId, appId, payload);

    if (!r.ok) {
      setError(r.error);
      return;
    }

    onSaved();
  });

  return (
    <Dialog
      open
      onClose={() => { if (!pending) onClose(); }}
      title={entry?.state === "proposed" ? "Review proposed entry" : entry ? "Edit entry" : "New entry"}
      className="max-w-2xl"
      footer={
        <>
          <Button variant="outline" onClick={onClose} disabled={pending}>Cancel</Button>
          <Button onClick={save} disabled={blocker !== null} loading={pending}>{entry?.state === "proposed" ? "Save to context" : entry ? "Save entry" : "Create entry"}</Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <Field label="Title">
          <Input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
        </Field>
        <Field label="Tags" hint="Separate with commas. Letters, digits, dots, underscores and hyphens; saved in lower case.">
          <Input value={tagText} onChange={(e) => setTagText(e.target.value)} />
        </Field>
        <div className="flex items-center justify-between">
          <div className="flex gap-1" role="group" aria-label="Editor mode">
            <Button size="sm" variant={preview ? "ghost" : "outline"} aria-pressed={!preview} onClick={() => setPreview(false)}>Write</Button>
            <Button size="sm" variant={preview ? "outline" : "ghost"} aria-pressed={preview} onClick={() => setPreview(true)}>Preview</Button>
          </div>
          <span className={size > MAX_BODY_BYTES ? "text-xs text-status-bad" : "text-xs text-secondary"}>{size} / {MAX_BODY_BYTES} bytes</span>
        </div>
        {preview ? (
          <div aria-label="Preview" className="min-h-[200px] rounded-md border border-border p-3">
            {body.trim() ? <Markdown source={body} /> : <p className="text-sm text-secondary">Nothing to preview.</p>}
          </div>
        ) : (
          <Field label="Body">
            <Textarea value={body} onChange={(e) => setBody(e.target.value)} className="min-h-[200px] font-mono" />
          </Field>
        )}
        {blocker && <p className="text-xs text-secondary">{blocker}</p>}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </div>
    </Dialog>
  );
}
