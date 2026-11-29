"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";

export const ZONE_COOKIE = "viewer_tz";

export function ViewerZone({ current }: { current?: string }) {
  const router = useRouter();

  useEffect(() => {
    let zone = "";
    try {
      zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
    } catch {
      return;
    }
    if (!zone || zone === current) return;
    document.cookie = `${ZONE_COOKIE}=${encodeURIComponent(zone)}; path=/; max-age=31536000; samesite=lax`;
    router.refresh();
  }, [current, router]);

  return null;
}
