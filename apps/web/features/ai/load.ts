import { v1 } from "@/lib/v1";
import { aiStatusFailed, aiStatusOf, type AiStatus } from "./reason";

export async function aiStatus(): Promise<AiStatus> {
  try {
    return aiStatusOf(await v1.aiSettings());
  } catch (e) {
    return aiStatusFailed(e);
  }
}
