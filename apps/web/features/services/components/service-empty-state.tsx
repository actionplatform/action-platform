"use client";

import { SearchX, ServerOff, ShieldOff, Blocks } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";

const FRAME = "rounded-lg border border-dashed border-border";

export function ServiceNoServices() {
  return <EmptyState className={FRAME} icon={Blocks} title="No services yet" text="Services this platform offers for apps show up here." />;
}

export function ServiceNoResults({ onClear }: { onClear: () => void }) {
  return <EmptyState className={FRAME} icon={SearchX} title="No services found" text="Nothing matches the search and category." action={<Button variant="outline" size="sm" onClick={onClear}>Clear filters</Button>} />;
}

export function ServiceLoadError({ message = "The services could not be loaded." }: { message?: string }) {
  const router = useRouter();
  const [pending, start] = useTransition();

  return (
    <div role="alert">
      <EmptyState className={FRAME} icon={ServerOff} title="Could not load services" text={message} action={<Button size="sm" loading={pending} onClick={() => start(() => router.refresh())}>Try again</Button>} />
    </div>
  );
}

export function ServiceNoAccess({ text }: { text: string }) {
  return <EmptyState className={FRAME} icon={ShieldOff} title="You do not have access" text={text} />;
}
