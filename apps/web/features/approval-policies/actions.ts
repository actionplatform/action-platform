"use server";

import { revalidatePath } from "next/cache";
import { failed, type Result } from "@/lib/result";
import { requireOrg } from "@/lib/session";
import { v1, type ApprovalPolicies, type ApprovalPoliciesChange } from "@/lib/v1";

export async function savePolicies(project: string | null, change: ApprovalPoliciesChange): Promise<Result<ApprovalPolicies>> {
  await requireOrg();
  try {
    const data = await v1.saveApprovalPolicies(project, change);
    revalidatePath("/policies");
    return { ok: true, data };
  } catch (e) {
    return failed(e);
  }
}

export async function dropOverride(project: string): Promise<Result> {
  await requireOrg();
  try {
    await v1.dropApprovalPolicies(project);
    revalidatePath("/policies");
    return { ok: true, data: null };
  } catch (e) {
    return failed(e);
  }
}
