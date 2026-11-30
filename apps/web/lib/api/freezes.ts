import { client, type Schemas, unwrap } from "@/lib/api";

export const freezes = {
  freezes: async () => unwrap(await client.GET("/api/v1/freezes")),
  createFreeze: async (body: Schemas["FreezeRequest"]) => unwrap(await client.POST("/api/v1/freezes", { body })),
  changeFreeze: async (id: string, body: Schemas["FreezeChange"]) => unwrap(await client.PATCH("/api/v1/freezes/{freeze_id}", { params: { path: { freeze_id: id } }, body })),
  deleteFreeze: async (id: string) => unwrap(await client.DELETE("/api/v1/freezes/{freeze_id}", { params: { path: { freeze_id: id } } })),
  calendar: async (month?: string, app?: string) =>
    unwrap(await client.GET("/api/v1/calendar", { params: { query: { ...(month ? { month } : {}), ...(app ? { app } : {}) } } })),
  timezone: async () => unwrap(await client.GET("/api/v1/settings/timezone")),
  setTimezone: async (timezone: string) => unwrap(await client.PUT("/api/v1/settings/timezone", { body: { timezone } })),
};
