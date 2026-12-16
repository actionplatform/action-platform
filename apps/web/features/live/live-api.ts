import { liveSnapshot, liveTask } from "./actions";
import type { LiveApi } from "./use-live-stream";

export function liveApi(projectId: string | null): LiveApi {
  return {
    snapshot: async () => {
      const r = await liveSnapshot(projectId);

      return r.ok ? r.data : null;
    },
    task: async (key) => {
      const r = await liveTask(key);

      return r.ok ? r.data : null;
    },
  };
}
