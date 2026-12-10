"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { type HubInstallPlan, type HubKind, type HubVersionRow } from "@/lib/api/hub";
import { v1 } from "@/lib/v1";
import { MAX_PACKAGE_BYTES } from "./hub-item";

export type PublishReport = {
  score: number;
  band: string;
  minimum: number;
  accepted: boolean;
  findings: { rule: string; severity: string; message: string; fix: string; detail: string }[];
};

export type PublishOutcome = { itemId: string; version: string; report: PublishReport | null };

function text(form: FormData, key: string): string {
  const value = form.get(key);

  return typeof value === "string" ? value.trim() : "";
}

function listOf(value: string): string[] {
  return value.split(/[\s,]+/).filter(Boolean);
}

function reportOf(raw: Record<string, unknown>): PublishReport | null {
  if (typeof raw.score !== "number") return null;

  return raw as unknown as PublishReport;
}

export async function publishPackage(form: FormData): Promise<Result<PublishOutcome>> {
  await requireOrg();

  const file = form.get("package");

  if (!(file instanceof File) || file.size === 0) return { ok: false, error: "Choose a zip archive to upload." };

  if (file.size > MAX_PACKAGE_BYTES) return { ok: false, error: "The archive is larger than 8 MB." };

  try {
    let itemId = text(form, "itemId");

    if (!itemId) {
      const created = await v1.createHubItem({
        kind: text(form, "kind") as HubKind,
        slug: text(form, "slug"),
        name: text(form, "name"),
        description: text(form, "description"),
      });

      itemId = created.id;
    }

    const content = Buffer.from(await file.arrayBuffer()).toString("base64");
    const published = await v1.publishHubVersion(itemId, {
      version: text(form, "version"),
      changelog: text(form, "changelog"),
      targets: listOf(text(form, "targets")),
      content,
    });

    revalidatePath("/hub");
    revalidatePath(`/hub/${itemId}`);

    return { ok: true, data: { itemId, version: published.version.version, report: reportOf(published.report) } };
  } catch (e) {
    return failed(e);
  }
}

export async function previewInstall(itemId: string, target: string, version?: string): Promise<Result<HubInstallPlan>> {
  await requireOrg();

  try {
    return { ok: true, data: await v1.previewHubInstall(itemId, target, version) };
  } catch (e) {
    return failed(e);
  }
}

export async function installItem(itemId: string, target: string, version?: string): Promise<Result<HubInstallPlan>> {
  await requireOrg();

  try {
    const plan = await v1.installHubItem(itemId, target, version);

    revalidatePath(`/hub/${itemId}`);

    return { ok: true, data: plan };
  } catch (e) {
    return failed(e);
  }
}

export async function yankVersion(itemId: string, version: string): Promise<Result<HubVersionRow>> {
  await requireOrg();

  try {
    const row = await v1.yankHubVersion(itemId, version);

    revalidatePath("/hub");
    revalidatePath(`/hub/${itemId}`);

    return { ok: true, data: row };
  } catch (e) {
    return failed(e);
  }
}
