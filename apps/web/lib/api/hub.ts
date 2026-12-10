import { client, type Schemas, unwrap } from "@/lib/api";

export type HubKind = Schemas["Kind"];
export type HubScope = Schemas["Visibility"];
export type HubItemRow = Schemas["ItemView"];
export type HubItemDetail = Schemas["ItemDetail"];
export type HubVersionRow = Schemas["VersionView"];
export type HubInstallPlan = Schemas["InstallPlan"];
export type HubPublished = Schemas["Published"];

export const hub = {
  hubItems: async () => unwrap(await client.GET("/api/v1/hub/items", { params: { query: {} } })).items,
  hubItem: async (id: string) => unwrap(await client.GET("/api/v1/hub/items/{item_id}", { params: { path: { item_id: id } } })),
  createHubItem: async (body: Schemas["ItemRequest"]) => unwrap(await client.POST("/api/v1/hub/items", { body })),
  publishHubVersion: async (id: string, body: Schemas["VersionUpload"]) =>
    unwrap(await client.POST("/api/v1/hub/items/{item_id}/versions", { params: { path: { item_id: id } }, body })),
  yankHubVersion: async (id: string, version: string) =>
    unwrap(await client.POST("/api/v1/hub/items/{item_id}/versions/{version}/yank", { params: { path: { item_id: id, version } } })),
  previewHubInstall: async (id: string, target: string, version?: string) =>
    unwrap(await client.POST("/api/v1/hub/items/{item_id}/install:preview", { params: { path: { item_id: id } }, body: { target, version: version ?? null } })),
  installHubItem: async (id: string, target: string, version?: string) =>
    unwrap(await client.POST("/api/v1/hub/items/{item_id}/install", { params: { path: { item_id: id } }, body: { target, version: version ?? null } })),
};
