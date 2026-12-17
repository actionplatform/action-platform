export function repoBase(url: string | null, kind: string | null): string | null {
  if (!url || kind !== "github" || !/^https:\/\//.test(url)) return null;

  return url.replace(/\.git$/, "").replace(/\/+$/, "");
}

export function branchUrl(base: string | null, branch: string | null): string | null {
  if (!base || !branch) return null;

  return `${base}/tree/${branch.split("/").map(encodeURIComponent).join("/")}`;
}

export function issueUrl(base: string | null, issue: string | null): string | null {
  const number = issue?.trim().replace(/^#/, "");

  if (!base || !number || !/^\d+$/.test(number)) return null;

  return `${base}/issues/${number}`;
}
