"use client";

import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { Meter } from "@/components/Meter";
import { staggerIndex } from "@/components/Reveal";
import { ScoreBadge } from "@/components/ScoreBadge";
import type { AnalysisRead } from "@/lib/api";
import { scoreTone, TONE_FILL } from "@/lib/score";
import { useInView } from "@/lib/useInView";

type ResumeRankingProps = {
  analyses: AnalysisRead[];
  recommendedId: number | null;
  selectedId: number;
  onSelect: (resumeId: number) => void;
};

/** Currículos da maior para a menor nota; clicar escolhe qual análise ver. */
export function ResumeRanking({ analyses, recommendedId, selectedId, onSelect }: ResumeRankingProps) {
  const [ref, visible] = useInView<HTMLOListElement>();
  return (
    <Card title="Qual enviar" className="lg:sticky lg:top-24">
      <ol ref={ref} className="space-y-2.5">
        {analyses.map((analysis, index) => {
          const selected = analysis.resume_id === selectedId;
          const recommended = analysis.resume_id === recommendedId;
          return (
            <li key={analysis.resume_id} style={staggerIndex(index)} className="animate-rise">
              <button
                type="button"
                aria-pressed={selected}
                onClick={() => onSelect(analysis.resume_id)}
                className={`w-full space-y-3 rounded-lg border-[1.5px] p-3.5 text-left transition-[border-color,background-color,translate] duration-300 ease-reveal hover:-translate-y-0.5 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main ${selected ? "border-primary bg-primary/10" : "border-border hover:border-on-main/40"}`}
              >
                <span className="flex items-start justify-between gap-3">
                  <span className="min-w-0 space-y-1.5">
                    <span className="block font-display text-xl uppercase leading-tight tracking-wide">
                      <span className="mr-2 text-medium">{index + 1}.</span>
                      {analysis.resume_name}
                    </span>
                    {recommended && <Chip tone="primary">Envie este</Chip>}
                  </span>
                  <ScoreBadge score={analysis.score} />
                </span>
                <Meter
                  fraction={analysis.score / 100}
                  fillClass={TONE_FILL[scoreTone(analysis.score)]}
                  active={visible}
                  index={index}
                />
              </button>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
