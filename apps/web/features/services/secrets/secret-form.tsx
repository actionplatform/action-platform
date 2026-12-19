"use client";

import { KeyRound, Save } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { ActionField, ActionFields, ActionForm } from "@/components/ui/action-form";
import { Input, Textarea } from "@/components/ui/input";
import type { SecretRow } from "@/lib/v1";
import { RunAlert, summarize } from "@/features/deployments";
import { writeSecret } from "./actions";
import { SECRET_NAME } from "./catalog";

export function SecretForm({ projectId, appId, base, scopes, secret = null, canWrite }: {
  projectId: string;
  appId: string;
  base: string;
  scopes: string[];
  secret?: SecretRow | null;
  canWrite: boolean;
}) {
  const router = useRouter();
  const editing = secret !== null;
  const services = `${base}/services/secrets`;
  const [name, setName] = useState(secret?.name ?? "");
  const [value, setValue] = useState("");
  const [picked, setPicked] = useState<string[]>(() => secret?.scopes.map((s) => s.scope) ?? (scopes.length === 1 ? scopes : []));
  const [error, setError] = useState<string | null>(null);
  const [refused, setRefused] = useState<string[]>([]);
  const [pending, start] = useTransition();

  if (!canWrite) return <p className="text-sm text-secondary">Only someone with secrets.write can {editing ? "update" : "create"} secrets.</p>;

  const validName = editing || SECRET_NAME.test(name.trim());
  const blocker = !validName ? "Name: letters, digits, _ . -; starts with a letter or _." : value.length === 0 ? "Value: enter the secret value." : picked.length === 0 ? "Scopes: pick at least one." : null;

  const toggle = (scope: string) => setPicked((current) => (current.includes(scope) ? current.filter((s) => s !== scope) : [...current, scope]));

  const save = () => start(async () => {
    setError(null);
    setRefused([]);
    const r = await writeSecret(projectId, appId, { id: secret?.id ?? null, name, value, scopes: picked });

    if (!r.ok) {
      setError(r.error);
      return;
    }

    setValue("");
    const failed = r.data.scopes.filter((x) => x.state === "failed").map((x) => x.scope);

    if (failed.length > 0) {
      setRefused(failed);
      return;
    }

    router.push(`${services}?saved=${encodeURIComponent(r.data.name)}&v=${r.data.version}`);
    router.refresh();
  });

  return (
    <ActionForm
      title={editing ? `Update ${secret.name}` : "New secret"}
      primary={{ label: editing ? "Save new version" : "Create secret", icon: editing ? Save : KeyRound, onClick: save, disabled: !!blocker, busy: pending, busyLabel: "Saving…" }}
      blocker={error ? null : blocker}
      summary={[{ label: "Name", value: name || "—" }, { label: "Scopes", value: picked.join(", ") || "—" }]}
      alerts={
        error ? (
          <RunAlert tone="danger" title="Could not save the secret" summary={summarize(error)} log={error} />
        ) : refused.length > 0 ? (
          <div className="space-y-2">
            <RunAlert tone="danger" title="Saved, but the backend refused some scopes" summary={`${refused.join(", ")}: retry from the secret's menu.`} />
            <Link href={services} className="text-[13px] text-secondary underline hover:text-foreground">Back to Secrets</Link>
          </div>
        ) : undefined
      }
    >
      <p className="text-[13px] text-secondary">The value goes straight to the organization&apos;s secrets backend; the platform keeps only the name and never shows it again.</p>
      <ActionFields>
        {!editing && (
          <ActionField label="Name">
            <Input className="h-[42px] rounded-[7px] font-mono" value={name} onChange={(e) => setName(e.target.value)} placeholder="DATABASE_URL" autoComplete="off" spellCheck={false} autoFocus aria-label="Name" />
          </ActionField>
        )}
        <ActionField label="Value">
          <Textarea className="font-mono" value={value} onChange={(e) => setValue(e.target.value)} autoComplete="off" spellCheck={false} aria-label="Value" />
        </ActionField>
      </ActionFields>
      <fieldset>
        <legend className="mb-2 text-xs text-secondary">Scopes</legend>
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
        {editing && <p className="mt-2 text-xs text-muted-foreground">A scope left out loses its value.</p>}
      </fieldset>
    </ActionForm>
  );
}
