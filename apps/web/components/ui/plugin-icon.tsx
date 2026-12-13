import { Plug } from "lucide-react";
import type { ReactNode } from "react";
import { BrandIcon } from "@/components/ui/brand-icon";
import { pluginIcon } from "@/lib/plugin-icons";
import { cn } from "@/lib/utils";

type Props = { slug: string; className?: string; fallback?: ReactNode };

export function PluginIcon({ slug, className, fallback = <Plug className={cn("size-5 shrink-0 text-secondary", className)} strokeWidth={1.75} aria-hidden="true" /> }: Props) {
  const brand = pluginIcon(slug);

  return brand ? <BrandIcon icon={brand} className={cn("size-5", className)} /> : <>{fallback}</>;
}
