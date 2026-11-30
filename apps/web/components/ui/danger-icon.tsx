import { Trash2 } from "lucide-react";

export function DangerIcon() {
  return (
    <span
      className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#dc2626]/15 text-[#f87171]"
      aria-hidden="true"
    >
      <Trash2 className="size-4" strokeWidth={1.75} />
    </span>
  );
}
