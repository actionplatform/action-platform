"use client";

import { usePathname } from "next/navigation";
import { type ReactNode, useEffect, useRef } from "react";

export function PageTransition({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.classList.remove("page-in");
    void el.offsetWidth;
    el.classList.add("page-in");
  }, [pathname]);

  return <div ref={ref} className="page-in">{children}</div>;
}
