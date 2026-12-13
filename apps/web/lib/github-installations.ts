import type { Schemas } from "./api";
import type { InstallationStatus, Owner } from "./host-access";
import { v1 } from "./v1";

export type Installations = { ok: true; installations: Owner[] } | { ok: false; error: string };

const STATUSES: InstallationStatus[] = ["created", "installed_all", "installed_selected", "permissions_pending", "suspended"];

function asStatus(value: string): InstallationStatus | undefined {
  return STATUSES.find((s) => s === value);
}

export function toOwner(row: Schemas["InstallationRow"]): Owner {
  return {
    ...row,
    kind: row.kind === "org" ? "org" : "user",
    repositories: row.repositories === "selected" ? "selected" : "all",
    targetType: row.targetType === "Organization" || row.targetType === "User" ? row.targetType : null,
    status: asStatus(row.status),
  };
}

export async function githubInstallations(): Promise<Installations> {
  try {
    const rows = await v1.githubInstallations();

    return { ok: true, installations: rows.map(toOwner) };
  } catch (e) {
    return { ok: false, error: (e as Error).message };
  }
}

export async function installationsVersion(): Promise<number | null> {
  try {
    return (await v1.githubInstallationsVersion()).version;
  } catch {
    return null;
  }
}
