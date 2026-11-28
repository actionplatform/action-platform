"use client";

import * as Sentry from "@sentry/nextjs";
import { TriangleAlert } from "lucide-react";
import { useEffect } from "react";
import { Button } from "@/components/ui/button";

export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  useEffect(() => {
    Sentry.captureException(error);
  }, [error]);

  return (
    <div className="flex min-h-[420px] flex-col items-center justify-center rounded-lg border border-dashed border-border px-6 text-center">
      <TriangleAlert className="size-6 text-secondary" strokeWidth={1.5} />
      <h1 className="mt-4 text-[17px] font-semibold">Something went wrong</h1>
      <p className="mt-1 max-w-md text-sm text-secondary">{error.digest ? `Reference ${error.digest}` : "The error was recorded."}</p>
      <Button className="mt-6" onClick={reset}>Try again</Button>
    </div>
  );
}
