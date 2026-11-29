import { v1 } from "@/lib/v1";

export async function aiAvailable(): Promise<boolean> {
  try {
    return (await v1.aiSettings()).available;
  } catch {
    return false;
  }
}

export async function aiFixOf(projectId: string, appId: string, jobId: string) {
  return Promise.all([v1.aiFixRun(projectId, appId, jobId), v1.aiFixTranscript(projectId, appId, jobId)]);
}
