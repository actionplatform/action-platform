import { client, unwrap } from "@/lib/api";

export type AiSettingsBody = { enabled: boolean; provider: string; model: string; monthly_token_limit: number; api_key?: string | null };

export const ai = {
  aiSettings: async () => unwrap(await client.GET("/api/v1/settings/ai")),
  setAiSettings: async (body: AiSettingsBody) => unwrap(await client.PUT("/api/v1/settings/ai", { body })),
  removeAiKey: async () => unwrap(await client.DELETE("/api/v1/settings/ai/key")),
};
