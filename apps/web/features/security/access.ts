type Grants = Record<string, boolean>;

export const canScan = (grants: Grants) => !!grants["app.sync"];
export const canAcceptRisk = (grants: Grants) => !!grants["project.manage"];
