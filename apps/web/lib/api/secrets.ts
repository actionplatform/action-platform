import { client, type Schemas, unwrap } from "@/lib/api";

const one = (id: string) => ({ params: { path: { connection_id: id } } });
const app = (projectId: string, appId: string) => ({ project_id: projectId, app_id: appId });
const secret = (projectId: string, appId: string, secretId: string) => ({ params: { path: { ...app(projectId, appId), secret_id: secretId } } });

export const secrets = {
  secretConnections: async () => unwrap(await client.GET("/api/v1/services/secrets/connections")),
  createSecretConnection: async (body: Schemas["ConnectionRequest"]) => unwrap(await client.POST("/api/v1/services/secrets/connections", { body })),
  changeSecretConnection: async (id: string, body: Schemas["ConnectionChange"]) => unwrap(await client.PATCH("/api/v1/services/secrets/connections/{connection_id}", { ...one(id), body })),
  defaultSecretConnection: async (id: string) => unwrap(await client.POST("/api/v1/services/secrets/connections/{connection_id}/default", one(id))),
  testSecretConnection: async (id: string) => unwrap(await client.POST("/api/v1/services/secrets/connections/{connection_id}/test", one(id))),
  appServices: async (projectId: string, appId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/services", { params: { path: app(projectId, appId) } })),
  enableService: async (projectId: string, appId: string, kind: string) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/services/{kind}", { params: { path: { ...app(projectId, appId), kind } }, body: {} })),
  disableService: async (projectId: string, appId: string, kind: string) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/services/{kind}", { params: { path: { ...app(projectId, appId), kind } } })),
  appSecrets: async (projectId: string, appId: string) => unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets", { params: { path: app(projectId, appId) } })),
  createSecret: async (projectId: string, appId: string, body: Schemas["SecretRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets", { params: { path: app(projectId, appId) }, body })),
  overwriteSecret: async (projectId: string, appId: string, secretId: string, body: Schemas["SecretWrite"]) =>
    unwrap(await client.PUT("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/{secret_id}", { ...secret(projectId, appId, secretId), body })),
  retrySecretScope: async (projectId: string, appId: string, secretId: string, scope: string) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/{secret_id}/scopes/{scope}/retry", { params: { path: { ...app(projectId, appId), secret_id: secretId, scope } }, body: {} })),
  deleteSecret: async (projectId: string, appId: string, secretId: string): Promise<Schemas["SecretView"] | null> => {
    const res = await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/{secret_id}", secret(projectId, appId, secretId));

    if (res.response.status === 409) return res.error as unknown as Schemas["SecretView"];

    unwrap(res);

    return null;
  },
  secretsAccessLog: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/access-log", { params: { path: app(projectId, appId), query: { limit: 100 } } })),
  runtimeTokens: async (projectId: string, appId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/runtime-tokens", { params: { path: app(projectId, appId) } })),
  issueRuntimeToken: async (projectId: string, appId: string, body: Schemas["RuntimeTokenRequest"]) =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/runtime-tokens", { params: { path: app(projectId, appId) }, body })),
  revokeRuntimeToken: async (projectId: string, appId: string, tokenId: string) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/services/secrets/runtime-tokens/{token_id}", { params: { path: { ...app(projectId, appId), token_id: tokenId } } })),
};
