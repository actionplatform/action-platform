"use client";

import { Check, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";

export function FlashNotice({ message }: { message: string | null }) {
  const [shown, setShown] = useState(message);

  useEffect(() => {
    if (!message) return;

    setShown(message);
    const url = new URL(window.location.href);
    url.searchParams.delete("notice");
    window.history.replaceState(window.history.state, "", `${url.pathname}${url.search}`);
  }, [message]);

  if (!shown) return null;

  return (
    <div role="status" className="flex items-center gap-2 rounded-lg border border-status-ok/30 bg-status-ok/10 px-3 py-2 text-sm">
      <Check aria-hidden className="size-4 shrink-0 text-status-ok" strokeWidth={2} />
      <span className="min-w-0 flex-1">{shown}</span>
      <Button variant="ghost" size="icon" className="size-6" aria-label="Dismiss" title="Dismiss" onClick={() => setShown(null)}><X className="size-3.5" strokeWidth={1.75} /></Button>
    </div>
  );
}
