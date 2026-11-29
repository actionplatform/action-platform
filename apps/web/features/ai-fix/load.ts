import { aiStatusFailed, aiStatusOf, type AiStatus } from "@/features/ai";
import { v1 } from "@/lib/v1";

export async function aiFixStatus(): Promise<AiStatus> {
  try {
    const settings = await v1.aiSettings();
    const status = aiStatusOf(settings);
    if (!status.available || settings.mode !== "sandbox" || settings.sandbox?.status === "ready") return status;
    return { available: false, reason: `Fix with AI is in sandbox mode and no sandbox is ready: ${settings.sandbox?.reason || "no worker reported one"}.` };
  } catch (e) {
    return aiStatusFailed(e);
  }
}

export async function aiFixOf(projectId: string, appId: string, jobId: string) {
  return Promise.all([v1.aiFixRun(projectId, appId, jobId), v1.aiFixTranscript(projectId, appId, jobId)]);
}
