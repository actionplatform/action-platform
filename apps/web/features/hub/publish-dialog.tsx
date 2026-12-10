"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { HubKind } from "@/lib/api/hub";
import { publishPackage } from "./actions";
import { KIND_LABEL, MAX_PACKAGE_BYTES, slugOf } from "./hub-item";

export type PublishTarget = { id: string; name: string };

const field = "rounded-md border border-border bg-transparent";

export function PublishDialog({ open, onClose, item }: { open: boolean; onClose: () => void; item?: PublishTarget }) {
  const router = useRouter();
  const [kind, setKind] = useState<HubKind>("skill");
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [description, setDescription] = useState("");
  const [version, setVersion] = useState("");
  const [targets, setTargets] = useState("");
  const [changelog, setChangelog] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  const fresh = !item;
  const tooBig = file !== null && file.size > MAX_PACKAGE_BYTES;
  const ready = file !== null && !tooBig && version.trim() !== "" && (!fresh || (name.trim() !== "" && slug.trim() !== ""));

  const close = () => {
    if (!pending) onClose();
  };

  const submit = () => {
    if (!file) return;

    const form = new FormData();

    form.set("package", file);
    form.set("version", version);
    form.set("targets", targets);
    form.set("changelog", changelog);

    if (item) form.set("itemId", item.id);
    else {
      form.set("kind", kind);
      form.set("name", name);
      form.set("slug", slug);
      form.set("description", description);
    }

    start(async () => {
      setError(null);

      const r = await publishPackage(form);

      if (!r.ok) {
        setError(r.error);

        return;
      }

      onClose();
      router.push(`/hub/${r.data.itemId}`);
      router.refresh();
    });
  };

  return (
    <Dialog
      open={open}
      onClose={close}
      title={item ? `Publish a version of ${item.name}` : "Publish to the Registry"}
      description="Upload the package as a zip archive. It is linted first and refused when it scores below the minimum."
      footer={<><Button variant="ghost" onClick={close} disabled={pending}>Cancel</Button><Button onClick={submit} loading={pending} disabled={!ready || pending}>{pending ? "Publishing…" : "Publish"}</Button></>}
    >
      <div className="space-y-3">
        {fresh && (
          <>
            <label className="block text-sm">
              <span className="mb-1 block text-xs text-secondary">Kind</span>
              <Select aria-label="Kind" size="lg" value={kind} onChange={(v) => setKind(v as HubKind)} options={(Object.keys(KIND_LABEL) as HubKind[]).map((k) => ({ value: k, label: KIND_LABEL[k] }))} />
            </label>
            <Field label="Name">
              <Input autoFocus className={field} value={name} maxLength={120} onChange={(e) => { setName(e.target.value); setSlug(slugOf(e.target.value)); }} />
            </Field>
            <Field label="Slug" hint="Lowercase letters, digits and dashes.">
              <Input className={`${field} font-mono`} value={slug} maxLength={64} onChange={(e) => setSlug(e.target.value)} />
            </Field>
            <Field label="Description">
              <Textarea className={field} value={description} maxLength={1024} onChange={(e) => setDescription(e.target.value)} />
            </Field>
          </>
        )}
        <Field label="Version">
          <Input className={`${field} font-mono`} placeholder="1.0.0" value={version} maxLength={64} onChange={(e) => setVersion(e.target.value)} />
        </Field>
        <Field label="Targets" hint="Space or comma separated, for example claude, cursor. Empty means any.">
          <Input className={`${field} font-mono`} value={targets} onChange={(e) => setTargets(e.target.value)} />
        </Field>
        <Field label="Changelog">
          <Textarea className={field} value={changelog} maxLength={20000} onChange={(e) => setChangelog(e.target.value)} />
        </Field>
        <Field label="Package (zip)" hint="Up to 8 MB.">
          <input type="file" accept=".zip,application/zip" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm text-secondary file:mr-3 file:h-9 file:cursor-pointer file:rounded-md file:border file:border-border file:bg-transparent file:px-3 file:text-sm file:text-foreground" />
        </Field>
        {tooBig && <p role="alert" className="text-sm text-status-bad">The archive is larger than 8 MB.</p>}
        {error && <div role="alert" className="rounded-md border border-foreground px-3 py-2 text-sm">{error}</div>}
      </div>
    </Dialog>
  );
}
