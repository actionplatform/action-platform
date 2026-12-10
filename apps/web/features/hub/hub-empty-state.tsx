"use client";

import { Package, SearchX, TriangleAlert } from "lucide-react";
import { useRouter } from "next/navigation";
import { type ReactNode, useTransition } from "react";
import { Button } from "@/components/ui/button";

function Shell({ icon, title, text, children }: { icon: ReactNode; title: string; text: string; children?: ReactNode }) {
  return (
    <div className="flex min-h-[360px] flex-col items-center justify-center rounded-lg border border-dashed border-border px-6 text-center">
      {icon}
      <h2 className="mt-4 text-[17px] font-semibold">{title}</h2>
      <p className="mt-1 max-w-sm text-sm text-secondary">{text}</p>
      {children && <div className="mt-6">{children}</div>}
    </div>
  );
}

export function HubNoneState({ action }: { action?: ReactNode }) {
  return <Shell icon={<Package aria-hidden className="size-6 text-secondary" strokeWidth={1.5} />} title="Nothing published yet" text="Skills, plugins and assets your organization publishes will appear here.">{action}</Shell>;
}

export function HubNoResults({ onClear }: { onClear: () => void }) {
  return (
    <Shell icon={<SearchX aria-hidden className="size-6 text-secondary" strokeWidth={1.5} />} title="No packages found" text="No packages match your current filters.">
      <Button variant="outline" onClick={onClear}>Clear filters</Button>
    </Shell>
  );
}

export function HubErrorState() {
  const router = useRouter();
  const [pending, start] = useTransition();

  return (
    <Shell icon={<TriangleAlert aria-hidden className="size-6 text-secondary" strokeWidth={1.5} />} title="Couldn’t load the registry" text="Something went wrong while loading the packages.">
      <Button variant="outline" disabled={pending} onClick={() => start(() => router.refresh())}>{pending ? "Retrying…" : "Try again"}</Button>
    </Shell>
  );
}
