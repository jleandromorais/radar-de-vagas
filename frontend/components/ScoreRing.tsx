"use client";

import { scoreTone, TONE_TEXT } from "@/lib/score";
import { useCountUp } from "@/lib/useCountUp";
import { useInView } from "@/lib/useInView";

const RADIUS = 52;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

type ScoreRingProps = {
  score: number;
  label?: string;
};

/** Medidor circular que se preenche até a nota, com o número contando junto. */
export function ScoreRing({ score, label = "compatível" }: ScoreRingProps) {
  const [ref, visible] = useInView<HTMLDivElement>();
  const shown = useCountUp(score, visible);
  const offset = visible ? CIRCUMFERENCE * (1 - score / 100) : CIRCUMFERENCE;
  const tone = TONE_TEXT[scoreTone(score)];

  return (
    <div
      ref={ref}
      role="img"
      aria-label={`${Math.round(score)}% de compatibilidade`}
      className={`relative grid size-40 shrink-0 place-items-center ${tone}`}
    >
      <svg viewBox="0 0 120 120" className="absolute inset-0 -rotate-90" aria-hidden="true">
        <circle cx="60" cy="60" r={RADIUS} fill="none" strokeWidth="4" className="stroke-border" />
        <circle
          cx="60"
          cy="60"
          r={RADIUS}
          fill="none"
          strokeWidth="4"
          strokeLinecap="round"
          stroke="currentColor"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
          className="transition-[stroke-dashoffset] duration-1000 ease-reveal"
        />
      </svg>
      <div className="text-center" aria-hidden="true">
        <span className="block font-display text-5xl leading-none tabular-nums">
          {Math.round(shown)}%
        </span>
        <span className="text-xs uppercase tracking-widest text-medium">{label}</span>
      </div>
    </div>
  );
}
