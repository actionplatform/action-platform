import Link from "next/link";

export function AiUnavailable({ reason }: { reason: string }) {
  return (
    <p role="note" className="text-[13px] text-secondary">
      {reason} <Link href="/settings?tab=ai" className="underline underline-offset-4">Open Settings, AI</Link>
    </p>
  );
}
