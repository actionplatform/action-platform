import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function StickyActions({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <div className={cn("sticky bottom-[calc(76px+env(safe-area-inset-bottom))] z-10 -mx-4 border-t border-border bg-surface px-4 py-3 md:bottom-0", className)}>
      {children}
    </div>
  );
}
