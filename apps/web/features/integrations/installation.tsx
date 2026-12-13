"use client";

import { ExternalLink } from "lucide-react";
import { useState } from "react";
import { siGithub } from "simple-icons";
import { Badge } from "@/components/ui/badge";
import { BrandIcon } from "@/components/ui/brand-icon";
import type { InstallationStatus, Owner } from "@/lib/host-access";

const STATUS: Record<InstallationStatus, { label: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  created: { label: "Not installed", tone: "neutral" },
  installed_all: { label: "All repositories", tone: "success" },
  installed_selected: { label: "Selected repositories", tone: "success" },
  permissions_pending: { label: "Permissions pending", tone: "warning" },
  suspended: { label: "Suspended", tone: "danger" },
};

export function statusLabel(status: InstallationStatus): string {
  return STATUS[status].label;
}

export function AccountAvatar({ src }: { src?: string | null }) {
  const [failed, setFailed] = useState(false);

  if (!src || failed) {
    return (
      <span data-testid="avatar-fallback" className="inline-flex size-5 shrink-0 items-center justify-center rounded-full border border-border bg-surface">
        <BrandIcon icon={siGithub} mono className="size-3" />
      </span>
    );
  }

  return <img src={src} alt="" width={20} height={20} loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)} className="size-5 shrink-0 rounded-full border border-border" />;
}

export function Account({ installation }: { installation: Owner }) {
  return (
    <span className="inline-flex min-w-0 items-center gap-2">
      <AccountAvatar src={installation.avatar} />
      <span className="truncate font-mono">{installation.account}</span>
    </span>
  );
}

export function StatusBadge({ status }: { status?: InstallationStatus }) {
  if (!status) return <span className="text-muted-foreground">—</span>;

  const s = STATUS[status];

  return <Badge tone={s.tone} className="h-5 shrink-0 px-2 text-[11px]">{s.label}</Badge>;
}

export function ConfigureLink({ href, className }: { href?: string | null; className?: string }) {
  if (!href) return null;

  return (
    <a href={href} target="_blank" rel="noopener noreferrer" aria-label="Configure (opens GitHub)" className={className ?? "inline-flex items-center gap-1 text-secondary hover:text-foreground"}>
      Configure <ExternalLink className="size-3" strokeWidth={1.75} aria-hidden="true" />
    </a>
  );
}
