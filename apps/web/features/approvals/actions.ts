"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type ApprovalRow } from "@/lib/v1";

export async function decideApproval(id: string, decision: "approve" | "reject", note: string): Promise<Result<ApprovalRow>> {
  await requireOrg();
  const text = note.trim() || null;
  try {
    const data = decision === "approve" ? await v1.approve(id, text) : await v1.reject(id, text);
    revalidatePath("/", "layout");
    return { ok: true, data };
  } catch (e) {
    revalidatePath("/", "layout");
    return failed(e);
  }
}
