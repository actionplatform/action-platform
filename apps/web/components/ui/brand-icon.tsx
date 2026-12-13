import Image from "next/image";
import type { Mark } from "@/components/ui/brand-marks";
import { cn } from "@/lib/utils";

type Props = { icon?: Mark; src?: string; className?: string; title?: string; mono?: boolean };

export function BrandIcon({ icon, src, className, title, mono }: Props) {
  if (src) return <Image src={src} alt={title ?? ""} width={20} height={20} unoptimized className={cn("size-5 shrink-0 object-contain", className)} />;
  if (!icon) return null;

  const fill = mono || !readable(icon.hex) ? "currentColor" : `#${icon.hex}`;

  return (
    <svg viewBox="0 0 24 24" role="img" aria-label={title ?? icon.title} className={cn("size-5 shrink-0", className)} style={{ fill }}>
      <path d={icon.path} fillRule="evenodd" />
    </svg>
  );
}

function readable(hex: string): boolean {
  const n = parseInt(hex, 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((c) => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.08;
}
