import type { ReactNode } from "react";
import { staggerIndex } from "@/components/Reveal";

export type ChipTone = "match" | "missing" | "neutral" | "primary" | "warning";

const TONES: Record<ChipTone, string> = {
  match: "border-score-high/35 text-score-high",
  missing: "border-score-low/40 text-score-low",
  warning: "border-score-mid/40 text-score-mid",
  primary: "border-primary/60 bg-primary/10 text-primary",
  neutral: "border-border text-on-main/75",
};

type ChipProps = {
  tone?: ChipTone;
  /** Posição numa lista: os chips entram com um "pop" escalonado. */
  index?: number;
  title?: string;
  children: ReactNode;
};

export function Chip({ tone = "neutral", index = 0, title, children }: ChipProps) {
  return (
    <span
      title={title}
      style={staggerIndex(index)}
      className={`inline-flex animate-pop items-center gap-1 rounded-full border-[1.5px] px-2.5 py-0.5 text-sm leading-5 ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

type ChipListProps = {
  items: string[];
  tone: ChipTone;
  empty: string;
};

export function ChipList({ items, tone, empty }: ChipListProps) {
  if (items.length === 0) return <p className="text-sm text-medium">{empty}</p>;
  return (
    <ul className="flex flex-wrap gap-2">
      {items.map((item, index) => (
        <li key={item}>
          <Chip tone={tone} index={index}>
            {item}
          </Chip>
        </li>
      ))}
    </ul>
  );
}
