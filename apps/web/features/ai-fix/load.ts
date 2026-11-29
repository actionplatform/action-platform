import { v1 } from "@/lib/v1";

export async function aiAvailable(): Promise<boolean> {
  try {
    const settings = await v1.aiSettings();
    return settings.available && settings.sandbox?.status === "ready";
  } catch {
    return false;
  }
}

export async function aiFixOf(projectId: string, appId: string, jobId: string) {
  return Promise.all([v1.aiFixRun(projectId, appId, jobId), v1.aiFixTranscript(projectId, appId, jobId)]);
}
