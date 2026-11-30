"use client";

import { useCountUp } from "@/lib/useCountUp";
import { useInView } from "@/lib/useInView";

type StatProps = {
  label: string;
  value: number | null;
  /** Como mostrar o número (ex.: com "%"). */
  format?: (value: number) => string;
  hint?: string;
  highlight?: boolean;
};

/** Número grande em Bebas que conta de 0 até o valor quando aparece na tela. */
export function Stat({ label, value, format = (v) => String(Math.round(v)), hint, highlight }: StatProps) {
  const [ref, visible] = useInView<HTMLDivElement>();
  const shown = useCountUp(value ?? 0, visible);
  const surface = highlight
    ? "border-primary/40 bg-linear-to-br from-secondary to-secondary-darken"
    : "border-border bg-low-alpha";

  return (
    <div
      ref={ref}
      className={`flex h-full flex-col justify-between gap-6 rounded-xl border-[1.5px] p-5 backdrop-blur-sm ${surface}`}
    >
      <p className="text-xs font-semibold uppercase tracking-[0.2em] text-medium">{label}</p>
      <div>
        <p className="font-display text-6xl leading-none tabular-nums sm:text-7xl">
          {value === null ? "—" : format(shown)}
        </p>
        {hint && <p className="mt-2 text-xs font-light text-medium">{hint}</p>}
      </div>
    </div>
  );
}
