import { scoreTone, TONE_TEXT } from "@/lib/score";

type ScoreBadgeProps = {
  score: number | null;
  size?: "sm" | "lg";
};

/** Nota de compatibilidade colorida (verde ≥ 75, âmbar ≥ 55, vermelho abaixo). */
export function ScoreBadge({ score, size = "sm" }: ScoreBadgeProps) {
  const sizing = size === "lg" ? "h-10 min-w-16 text-3xl" : "h-7 min-w-12 text-xl";
  if (score === null) {
    return (
      <span
        title="Sem nota: envie um currículo para comparar"
        className={`inline-flex items-center justify-center rounded-md border-[1.5px] border-border px-2 font-display leading-none text-medium ${sizing}`}
      >
        —
      </span>
    );
  }
  return (
    <span
      className={`inline-flex items-center justify-center rounded-md border-[1.5px] border-current/35 bg-current/5 px-2 pt-0.5 font-display leading-none tabular-nums ${TONE_TEXT[scoreTone(score)]} ${sizing}`}
    >
      {Math.round(score)}%
    </span>
  );
}
