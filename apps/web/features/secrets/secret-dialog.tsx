"use client";

import { useState, useTransition } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import type { SecretRow } from "@/lib/v1";
import { writeSecret } from "./actions";
import { SECRET_NAME } from "./catalog";

export function SecretDialog({ projectId, appId, scopes, secret, onClose, onSaved }: { projectId: string; appId: string; scopes: string[]; secret: SecretRow | null; onClose: () => void; onSaved: (row: SecretRow) => void }) {
  const [name, setName] = useState(secret?.name ?? "");
  const [value, setValue] = useState("");
  const [picked, setPicked] = useState<string[]>(() => secret?.scopes.map((s) => s.scope) ?? (scopes.length === 1 ? scopes : []));
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();
  const validName = SECRET_NAME.test(name.trim());
  const ready = (secret !== null || validName) && value.length > 0 && picked.length > 0;

  const toggle = (scope: string) => setPicked((current) => (current.includes(scope) ? current.filter((s) => s !== scope) : [...current, scope]));

  const submit = () => {
    setError(null);
    start(async () => {
      const r = await writeSecret(projectId, appId, { id: secret?.id ?? null, name, value, scopes: picked });

      if (!r.ok) {
        setError(r.error);
        return;
      }

      setValue("");
      onSaved(r.data);
    });
  };

  return (
    <Dialog
      open
      onClose={onClose}
      title={secret ? `Update ${secret.name}` : "New secret"}
      description="The value goes straight to the organization's secrets backend; the platform keeps only the name and never shows it again."
      footer={
        <>
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={submit} disabled={pending || !ready}>{pending ? "Saving…" : secret ? "Save new version" : "Create secret"}</Button>
        </>
      }
    >
      <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); if (ready) submit(); }}>
        {secret === null && (
          <Field label="Name" hint="Letters, digits, _ . -; starts with a letter or _.">
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="DATABASE_URL" autoComplete="off" spellCheck={false} className="font-mono" autoFocus />
          </Field>
        )}
        <Field label="Value" hint="Write-only: it is never answered back.">
          <Textarea value={value} onChange={(e) => setValue(e.target.value)} autoComplete="off" spellCheck={false} className="font-mono" />
        </Field>
        <fieldset>
          <legend className="mb-1 text-xs text-secondary">Scopes</legend>
          {scopes.length === 0 ? (
            <p className="text-[13px] text-secondary">The app has no scope yet: create one under Scopes first.</p>
          ) : (
            <div className="flex flex-wrap gap-x-4 gap-y-2">
              {scopes.map((scope) => (
                <label key={scope} className="flex min-w-0 items-center gap-2 text-sm">
                  <input type="checkbox" checked={picked.includes(scope)} onChange={() => toggle(scope)} />
                  <span className="break-all font-mono">{scope}</span>
                </label>
              ))}
            </div>
          )}
          {secret && <p className="mt-1 text-xs text-muted-foreground">A scope left out loses its value.</p>}
        </fieldset>
        {error && <p role="alert" className="text-sm text-status-bad">{error}</p>}
      </form>
    </Dialog>
  );
}
