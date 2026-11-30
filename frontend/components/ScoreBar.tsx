"use client";

import { Meter } from "@/components/Meter";
import { formatPercent } from "@/lib/format";
import { scoreTone, TONE_FILL, TONE_TEXT } from "@/lib/score";
import { useInView } from "@/lib/useInView";

type ScoreBarProps = {
  label: string;
  /** De 0 a 100. */
  value: number;
  /** Peso do componente na nota final, em %. */
  weight?: number;
  index?: number;
};

export function ScoreBar({ label, value, weight, index = 0 }: ScoreBarProps) {
  const [ref, visible] = useInView<HTMLDivElement>();
  const tone = scoreTone(value);
  return (
    <div ref={ref} className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-sm text-on-main/85">
          {label}
          {weight !== undefined && <span className="ml-2 text-xs text-medium">peso {weight}%</span>}
        </span>
        <span className={`font-display text-xl leading-none tabular-nums ${TONE_TEXT[tone]}`}>
          {formatPercent(Math.round(value))}
        </span>
      </div>
      <Meter fraction={value / 100} fillClass={TONE_FILL[tone]} active={visible} index={index} />
    </div>
  );
}
