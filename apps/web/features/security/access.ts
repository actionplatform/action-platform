type Grants = Record<string, boolean>;

export const canScan = (grants: Grants) => !!grants["app.sync"];
export const canOpenFixPr = (grants: Grants) => !!grants["app.flow"];
export const canAcceptRisk = (grants: Grants) => !!grants["project.manage"];
