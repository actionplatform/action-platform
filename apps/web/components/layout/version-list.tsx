export type Versions = { web: string; api: string; lib: string };

export function VersionList({ versions }: { versions: Versions }) {
  return (
    <>
      <span>web {versions.web}</span>
      <span>api {versions.api}</span>
      <span>lib {versions.lib}</span>
    </>
  );
}
