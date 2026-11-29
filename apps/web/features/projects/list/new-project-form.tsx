"use client";

import { Plus } from "lucide-react";
import { useActionState, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Dialog } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { TeamChoice } from "./project-dialogs";
import { newProject } from "./actions";

export function NewProjectForm({ teams, anyTeam }: { teams: TeamChoice[]; anyTeam: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button size="lg" className="h-12 w-full whitespace-nowrap md:h-[42px] md:w-auto" onClick={() => setOpen(true)}><Plus className="size-4" strokeWidth={2} /> New project</Button>
      <NewProjectDialog open={open} onClose={() => setOpen(false)} teams={teams} anyTeam={anyTeam} />
    </>
  );
}

export function NewProjectDialog({ open, onClose, teams, anyTeam }: { open: boolean; onClose: () => void; teams: TeamChoice[]; anyTeam: boolean }) {
  const [state, action, pending] = useActionState(newProject, null);
  const [teamId, setTeamId] = useState(teams[0]?.id ?? "");

  useEffect(() => {
    if (state && state.error === undefined) onClose();
  }, [state, onClose]);

  return (
    <Dialog open={open} onClose={onClose} title="New project" description="A project groups apps that ship together.">
      <form action={action} className="space-y-3">
        <Field label="Name"><Input name="name" placeholder="Orders platform" required autoFocus /></Field>
        <Field label="Description"><Input name="description" placeholder="What ships from here" /></Field>
        <label className="block text-sm"><span className="mb-1 block text-xs text-secondary">Owning team</span>
          <input type="hidden" name="team_id" value={teamId} />
          <Select value={teamId} onChange={setTeamId} aria-label="Owning team" options={[...(anyTeam ? [{ value: "", label: "No team" }] : []), ...teams.map((t) => ({ value: t.id, label: t.name }))]} />
        </label>
        <p className="text-xs text-muted-foreground">{teamId ? "Only members of this team, owners and admins can see the project." : "Without a team, only owners and admins can see the project."}</p>
        {state?.error && <div className="rounded-md border border-foreground px-3 py-2 text-sm text-foreground">{state.error}</div>}
        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
          <Button type="submit" disabled={pending || (!anyTeam && !teamId)}>{pending ? "Creating…" : "Create project"}</Button>
        </div>
      </form>
    </Dialog>
  );
}
