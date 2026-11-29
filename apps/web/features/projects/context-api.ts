import { client, type Schemas, unwrap } from "@/lib/api";

export const projectContext = {
  prompt: async (projectId: string) =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/context/prompt", { params: { path: { project_id: projectId } }, headers: { Accept: "application/json" } })) as Schemas["BriefView"],
};
