import Link from "next/link";

export function SettingsHeader({ projectId, name }: { projectId: string; name: string }) {
  return (
    <header className="mb-6 min-w-0">
      <nav aria-label="Breadcrumb" className="mb-3 text-xs text-secondary">
        <ol className="flex min-w-0 flex-wrap items-center gap-1.5">
          <li><Link href="/projects" className="hover:text-foreground">Projects</Link></li>
          <li aria-hidden>/</li>
          <li className="min-w-0 truncate"><Link href={`/projects/${projectId}`} className="hover:text-foreground">{name}</Link></li>
          <li aria-hidden>/</li>
          <li aria-current="page" className="text-foreground">Settings</li>
        </ol>
      </nav>
      <h1 className="text-[28px] font-semibold leading-9 md:text-[32px] md:leading-10">Project settings</h1>
      <p className="mt-1.5 break-words text-[15px] text-secondary">Manage ownership and live activity for <span className="font-semibold text-foreground">{name}</span>.</p>
    </header>
  );
}
