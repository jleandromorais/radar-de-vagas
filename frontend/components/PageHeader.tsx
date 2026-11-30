import type { ReactNode } from "react";
import { RevealText } from "@/components/Reveal";

type PageHeaderProps = {
  eyebrow: string;
  /** Cada item vira uma linha que sobe separadamente. */
  title: string[];
  description?: ReactNode;
  actions?: ReactNode;
};

export function PageHeader({ eyebrow, title, description, actions }: PageHeaderProps) {
  return (
    <header className="mb-12 flex flex-col gap-6 md:flex-row md:items-end md:justify-between">
      <div className="max-w-3xl">
        <p className="mb-3 text-xs font-semibold uppercase tracking-[0.25em] text-primary">{eyebrow}</p>
        <RevealText
          lines={title}
          className="font-display text-5xl uppercase leading-[1.08] tracking-wide sm:text-7xl"
        />
        {description && (
          <p className="mt-5 max-w-xl animate-rise text-base font-light leading-relaxed text-on-main/70 [--i:4]">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}
