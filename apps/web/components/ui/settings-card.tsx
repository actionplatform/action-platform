import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type Props = {
  icon: LucideIcon;
  title: string;
  description?: ReactNode;
  aside?: ReactNode;
  className?: string;
  bodyClassName?: string;
  children: ReactNode;
};

export function SettingsSectionHeader({ icon: Icon, title, description, aside }: Pick<Props, "icon" | "title" | "description" | "aside">) {
  return (
    <header className="flex min-h-[72px] flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-border px-5 py-4">
      <div className="flex min-w-0 items-center gap-3">
        <Icon className="size-5 shrink-0 text-secondary" strokeWidth={1.75} aria-hidden />
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-5">{title}</h2>
          {description && <p className="mt-0.5 text-[13px] text-secondary">{description}</p>}
        </div>
      </div>
      {aside}
    </header>
  );
}

export function SettingsCard({ icon, title, description, aside, className, bodyClassName, children }: Props) {
  return (
    <section aria-label={title} className={cn("flex min-w-0 flex-col overflow-hidden rounded-lg border border-border bg-surface", className)}>
      <SettingsSectionHeader icon={icon} title={title} description={description} aside={aside} />
      <div className={cn("flex min-w-0 flex-1 flex-col gap-5 p-5", bodyClassName)}>{children}</div>
    </section>
  );
}
