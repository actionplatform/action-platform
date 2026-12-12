import { client, type Schemas, unwrap } from "@/lib/api";

const one = (id: string) => ({ params: { path: { connection_id: id } } });

export const secrets = {
  secretConnections: async () => unwrap(await client.GET("/api/v1/services/secrets/connections")),
  createSecretConnection: async (body: Schemas["ConnectionRequest"]) => unwrap(await client.POST("/api/v1/services/secrets/connections", { body })),
  changeSecretConnection: async (id: string, body: Schemas["ConnectionChange"]) => unwrap(await client.PATCH("/api/v1/services/secrets/connections/{connection_id}", { ...one(id), body })),
  defaultSecretConnection: async (id: string) => unwrap(await client.POST("/api/v1/services/secrets/connections/{connection_id}/default", one(id))),
  testSecretConnection: async (id: string) => unwrap(await client.POST("/api/v1/services/secrets/connections/{connection_id}/test", one(id))),
};
