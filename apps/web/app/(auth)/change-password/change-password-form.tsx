"use client";

import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { Logo } from "@/components/logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { changePassword } from "@/features/account/actions";
import { signOut } from "@/lib/auth-actions";

const MIN = 8;

export function ChangePasswordForm({ email }: { email: string }) {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const next = String(f.get("next"));
    setError(null);
    if (next !== String(f.get("confirm"))) return setError("the new passwords do not match");
    start(async () => {
      const r = await changePassword(String(f.get("current")), next);
      if (!r.ok) return setError(r.error);
      router.push("/projects");
      router.refresh();
    });
  }

  function leave() {
    start(async () => {
      await signOut();
      router.push("/login");
      router.refresh();
    });
  }

  return (
    <Card className="w-full max-w-sm">
      <CardContent className="space-y-4">
        <div className="flex items-center gap-2 font-semibold"><Logo className="size-5" /> action-platform</div>
        <form method="post" onSubmit={submit} className="space-y-3">
          <p className="text-sm text-muted-foreground">The password of {email} was chosen by someone else. Choose your own, at least {MIN} characters, to go on.</p>
          <Field name="current" label="Current password" autoComplete="current-password" />
          <Field name="next" label="New password" autoComplete="new-password" minLength={MIN} />
          <Field name="confirm" label="Repeat the new password" autoComplete="new-password" minLength={MIN} />
          {error && <div className="text-sm text-foreground border border-foreground rounded-md px-3 py-2" role="alert">{error}</div>}
          <Button type="submit" className="w-full" disabled={pending}>Change password</Button>
        </form>
        <Button variant="outline" className="w-full" disabled={pending} onClick={leave}>Sign out</Button>
      </CardContent>
    </Card>
  );
}

function Field({ name, label, autoComplete, minLength }: { name: string; label: string; autoComplete: string; minLength?: number }) {
  return (
    <label className="block text-sm">
      <span className="text-muted-foreground text-xs">{label}</span>
      <input name={name} type="password" required minLength={minLength} autoComplete={autoComplete} className="mt-1 w-full h-9 rounded-md border border-border bg-background px-3" />
    </label>
  );
}
