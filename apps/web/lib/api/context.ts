import { client, type Schemas, unwrap } from "@/lib/api";

export type ContextEntry = Schemas["EntryView"];
export type ContextEntries = Schemas["Entries"];
export type ContextEntryRequest = Schemas["EntryRequest"];
export type ContextEntryChange = Schemas["EntryChange"];
export type ContextProposals = Schemas["Proposals"];

type Filter = { q?: string; tag?: string };

const query = ({ q, tag }: Filter) => ({ ...(q ? { q } : {}), ...(tag ? { tag } : {}) });

export const context = {
  contextEntries: async (projectId: string, appId: string | null, filter: Filter = {}): Promise<ContextEntries> => {
    if (appId === null) {
      return unwrap(await client.GET("/api/v1/projects/{project_id}/context", { params: { path: { project_id: projectId }, query: query(filter) } }));
    }

    return unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/context", { params: { path: { project_id: projectId, app_id: appId }, query: query(filter) } }));
  },

  createContextEntry: async (projectId: string, appId: string | null, body: ContextEntryRequest): Promise<ContextEntry> => {
    if (appId === null) {
      return unwrap(await client.POST("/api/v1/projects/{project_id}/context", { params: { path: { project_id: projectId } }, body }));
    }

    return unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/context", { params: { path: { project_id: projectId, app_id: appId } }, body }));
  },

  changeContextEntry: async (projectId: string, appId: string | null, entryId: string, body: ContextEntryChange): Promise<ContextEntry> => {
    if (appId === null) {
      return unwrap(await client.PATCH("/api/v1/projects/{project_id}/context/{entry_id}", { params: { path: { project_id: projectId, entry_id: entryId } }, body }));
    }

    return unwrap(await client.PATCH("/api/v1/projects/{project_id}/apps/{app_id}/context/{entry_id}", { params: { path: { project_id: projectId, app_id: appId, entry_id: entryId } }, body }));
  },

  contextProposals: async (projectId: string, appId: string): Promise<ContextProposals> =>
    unwrap(await client.GET("/api/v1/projects/{project_id}/apps/{app_id}/context/proposals", { params: { path: { project_id: projectId, app_id: appId } } })),

  saveContextProposal: async (projectId: string, appId: string, entryId: string, body: ContextEntryChange): Promise<ContextEntry> =>
    unwrap(await client.POST("/api/v1/projects/{project_id}/apps/{app_id}/context/proposals/{entry_id}/save", { params: { path: { project_id: projectId, app_id: appId, entry_id: entryId } }, body })),

  discardContextProposal: async (projectId: string, appId: string, entryId: string) =>
    unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/context/proposals/{entry_id}", { params: { path: { project_id: projectId, app_id: appId, entry_id: entryId } } })),

  deleteContextEntry: async (projectId: string, appId: string | null, entryId: string) => {
    if (appId === null) {
      return unwrap(await client.DELETE("/api/v1/projects/{project_id}/context/{entry_id}", { params: { path: { project_id: projectId, entry_id: entryId } } }));
    }

    return unwrap(await client.DELETE("/api/v1/projects/{project_id}/apps/{app_id}/context/{entry_id}", { params: { path: { project_id: projectId, app_id: appId, entry_id: entryId } } }));
  },
};
