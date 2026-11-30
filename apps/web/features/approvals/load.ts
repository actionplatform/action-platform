import { v1 } from "@/lib/v1";
import { badgeCount } from "./model";

export async function toDecide(): Promise<number> {
  try {
    return badgeCount(await v1.approvalCounts());
  } catch {
    return 0;
  }
}
