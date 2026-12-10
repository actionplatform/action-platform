"use client";

import { Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { ActionField, ActionFields, ActionForm } from "@/components/ui/action-form";
import { Input, Textarea } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { HubKind } from "@/lib/api/hub";
import { RunAlert, summarize } from "@/features/deployments";
import { publishPackage } from "./actions";
import { KIND_LABEL, MAX_PACKAGE_BYTES, slugOf } from "./hub-item";

export type PublishTarget = { id: string; name: string };

const field = "h-[42px] rounded-[7px]";

export function PublishForm({ item }: { item?: PublishTarget }) {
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
  const blocker = tooBig ? "The archive is larger than 8 MB." : !ready ? "Fill the required fields and choose a zip archive." : null;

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

      router.push(`/hub/${r.data.itemId}`);
      router.refresh();
    });
  };

  return (
    <ActionForm
      title={item ? `Publish a version of ${item.name}` : "Publish to the Registry"}
      primary={{ label: "Publish", icon: Upload, onClick: submit, disabled: !ready, busy: pending, busyLabel: "Publishing…" }}
      blocker={error ? null : blocker}
      alerts={error ? <RunAlert tone="danger" title="Could not publish the package" summary={summarize(error)} log={error} /> : undefined}
    >
      <ActionFields>
        {fresh && (
          <>
            <ActionField label="Kind">
              <Select size="lg" value={kind} onChange={(v) => setKind(v as HubKind)} options={(Object.keys(KIND_LABEL) as HubKind[]).map((k) => ({ value: k, label: KIND_LABEL[k] }))} />
            </ActionField>
            <ActionField label="Name">
              <Input className={field} autoFocus value={name} maxLength={120} onChange={(e) => { setName(e.target.value); setSlug(slugOf(e.target.value)); }} />
            </ActionField>
            <ActionField label="Slug">
              <Input className={`${field} font-mono`} value={slug} maxLength={64} onChange={(e) => setSlug(e.target.value)} placeholder="lowercase-letters-digits-dashes" />
            </ActionField>
          </>
        )}
        <ActionField label="Version">
          <Input className={`${field} font-mono`} placeholder="1.0.0" value={version} maxLength={64} onChange={(e) => setVersion(e.target.value)} autoFocus={!fresh} />
        </ActionField>
        <ActionField label="Targets">
          <Input className={`${field} font-mono`} value={targets} onChange={(e) => setTargets(e.target.value)} placeholder="claude, cursor (empty means any)" />
        </ActionField>
        <ActionField label="Package (zip, up to 8 MB)">
          <input type="file" accept=".zip,application/zip" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm text-secondary file:mr-3 file:h-[42px] file:cursor-pointer file:rounded-[7px] file:border file:border-border file:bg-transparent file:px-3 file:text-sm file:text-foreground" />
        </ActionField>
      </ActionFields>
      {fresh && (
        <ActionField label="Description">
          <Textarea className="rounded-[7px]" value={description} maxLength={1024} onChange={(e) => setDescription(e.target.value)} />
        </ActionField>
      )}
      <ActionField label="Changelog">
        <Textarea className="rounded-[7px]" value={changelog} maxLength={20000} onChange={(e) => setChangelog(e.target.value)} />
      </ActionField>
    </ActionForm>
  );
}
