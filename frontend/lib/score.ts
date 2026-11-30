type ScoreTone = "high" | "mid" | "low";

/** Verde a partir de 75, âmbar a partir de 55, vermelho abaixo. */
export function scoreTone(score: number): ScoreTone {
  if (score >= 75) return "high";
  if (score >= 55) return "mid";
  return "low";
}

export const TONE_TEXT: Record<ScoreTone, string> = {
  high: "text-score-high",
  mid: "text-score-mid",
  low: "text-score-low",
};

export const TONE_FILL: Record<ScoreTone, string> = {
  high: "bg-score-high",
  mid: "bg-score-mid",
  low: "bg-score-low",
};
