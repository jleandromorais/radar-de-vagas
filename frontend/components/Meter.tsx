"use client";

import type { CSSProperties } from "react";
import { staggerIndex } from "@/components/Reveal";
import { useInView } from "@/lib/useInView";

type MeterProps = {
  /** De 0 a 1. */
  fraction: number;
  fillClass?: string;
  active: boolean;
  /** Posição numa lista, para escalonar o crescimento. */
  index?: number;
};

/** Linha fina cinza preenchida da esquerda para a direita. */
export function Meter({ fraction, fillClass = "bg-primary", active, index = 0 }: MeterProps) {
  const style = {
    ...staggerIndex(index),
    "--fill": Math.max(0, Math.min(1, fraction)),
  } as CSSProperties;
  return (
    <div className="h-1 w-full overflow-hidden rounded-full bg-border" style={style}>
      <div
        className={`h-full origin-left rounded-full transition-[scale] delay-[calc(var(--i)*60ms)] duration-1000 ease-reveal ${fillClass} ${active ? "scale-x-(--fill)" : "scale-x-0"}`}
      />
    </div>
  );
}

export type BarItem = { key: string; label: string; value: number };

type BarListProps = {
  items: BarItem[];
  /** Texto do valor; por padrão o próprio número. */
  formatValue?: (value: number) => string;
};

/** Gráfico de barras horizontal simples; as barras crescem escalonadas ao aparecer. */
export function BarList({ items, formatValue = String }: BarListProps) {
  const [ref, visible] = useInView<HTMLUListElement>();
  const max = Math.max(1, ...items.map((item) => item.value));
  return (
    <ul ref={ref} className="space-y-4">
      {items.map((item, index) => (
        <li key={item.key} className="space-y-1.5">
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className="truncate text-on-main/80">{item.label}</span>
            <span className="font-display text-lg leading-none tabular-nums">
              {formatValue(item.value)}
            </span>
          </div>
          <Meter fraction={item.value / max} active={visible} index={index} />
        </li>
      ))}
    </ul>
  );
}
