"use client";

import { Loader2 } from "lucide-react";
import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { useScope } from "./scope";

export function PageTransition({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const { switchingTo } = useScope();
  const ref = useRef<HTMLDivElement>(null);
  const switching = switchingTo !== null;

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.classList.remove("page-in");
    void el.offsetWidth;
    el.classList.add("page-in");
  }, [pathname]);

  return (
    <>
      <div ref={ref} className={cn("page-in", switching && "hidden")} inert={switching}>{children}</div>
      {switching && (
        <div role="status" aria-live="polite" className="flex min-h-[50vh] flex-col items-center justify-center gap-3 text-sm text-secondary">
          <Loader2 className="size-5 animate-spin motion-reduce:animate-none" strokeWidth={1.75} aria-hidden="true" />
          Switching organization…
        </div>
      )}
    </>
  );
}
