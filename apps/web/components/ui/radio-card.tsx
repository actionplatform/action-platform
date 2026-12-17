"use client";

import type { LucideIcon } from "lucide-react";
import { useId } from "react";
import { cn } from "@/lib/utils";

export type RadioCardOption<T extends string> = { id: T; label: string; description: string; icon: LucideIcon };

type Props<T extends string> = {
  legend: string;
  value: T;
  options: RadioCardOption<T>[];
  onChange: (value: T) => void;
  disabled?: boolean;
  columns?: 1 | 2;
};

export function RadioCardGroup<T extends string>({ legend, value, options, onChange, disabled = false, columns = 2 }: Props<T>) {
  const name = useId();

  return (
    <fieldset disabled={disabled} className="m-0 min-w-0 border-0 p-0">
      <legend className="mb-2 p-0 text-[13px] font-medium text-secondary">{legend}</legend>
      <div className={cn("grid grid-cols-1 gap-3", columns === 2 && "sm:grid-cols-2")}>
        {options.map((o) => (
          <RadioCard key={o.id} name={name} option={o} checked={value === o.id} onSelect={() => onChange(o.id)} />
        ))}
      </div>
    </fieldset>
  );
}

function RadioCard<T extends string>({ name, option, checked, onSelect }: { name: string; option: RadioCardOption<T>; checked: boolean; onSelect: () => void }) {
  const Icon = option.icon;

  return (
    <label
      className={cn(
        "relative flex min-h-[72px] min-w-0 cursor-pointer items-center gap-3 rounded-lg border px-4 py-3 transition-colors duration-150 motion-reduce:transition-none",
        "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-status-run/60 has-[:disabled]:cursor-not-allowed has-[:disabled]:opacity-50",
        checked ? "border-status-run bg-status-run/5" : "border-border hover:border-border-hover hover:bg-surface-hover has-[:disabled]:hover:border-border has-[:disabled]:hover:bg-transparent",
      )}
    >
      <input type="radio" name={name} value={option.id} checked={checked} onChange={onSelect} className="sr-only" />
      <Icon className={cn("size-5 shrink-0", checked ? "text-status-run" : "text-secondary")} strokeWidth={1.75} aria-hidden />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold leading-5 text-foreground">{option.label}</span>
        <span className="block break-words text-[13px] leading-5 text-secondary">{option.description}</span>
      </span>
      <span aria-hidden className={cn("flex size-4 shrink-0 items-center justify-center rounded-full border transition-colors duration-150 motion-reduce:transition-none", checked ? "border-status-run bg-status-run" : "border-border-hover")}>
        {checked && <span className="size-1.5 rounded-full bg-background" />}
      </span>
    </label>
  );
}
