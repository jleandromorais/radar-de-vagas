"use client";

import { useState, type ReactNode } from "react";
import { Card } from "@/components/Card";
import { Chip, ChipList } from "@/components/Chip";
import { IconAlert, IconCheck, IconPlus, IconX } from "@/components/icons";
import { ScoreBar } from "@/components/ScoreBar";
import { ScoreRing } from "@/components/ScoreRing";
import { useToast } from "@/components/Toast";
import {
  analyzeJob,
  createSkill,
  errorMessage,
  type AnalysisDetails,
  type AnalysisRead,
  type ComponentKey,
  type JobDetail,
} from "@/lib/api";
import { COMPONENT_LABELS, plural } from "@/lib/format";
import { AiReviewSection } from "./AiReviewSection";
import { EditSuggestions } from "./EditSuggestions";

const COMPONENT_ORDER: ComponentKey[] = ["skills", "keywords", "similarity", "sections", "format"];

type AnalysisPanelProps = {
  jobId: number;
  analysis: AnalysisRead;
  onAnalysisUpdated: (updated: AnalysisRead) => void;
  onJobUpdated: (updated: JobDetail) => void;
};

export function AnalysisPanel({ jobId, analysis, onAnalysisUpdated, onJobUpdated }: AnalysisPanelProps) {
  const { details } = analysis;
  return (
    <div className="space-y-6">
      <Verdict analysis={analysis} />
      <Card title="Como a nota foi feita">
        <div className="space-y-5">
          {COMPONENT_ORDER.filter((key) => details.components[key] !== undefined).map((key, index) => (
            <ScoreBar
              key={key}
              label={COMPONENT_LABELS[key]}
              value={details.components[key] ?? 0}
              weight={details.weights[key]}
              index={index}
            />
          ))}
        </div>
      </Card>
      <div className="grid gap-6 xl:grid-cols-2">
        <Skills details={details} />
        <Keywords jobId={jobId} details={details} onJobUpdated={onJobUpdated} />
      </div>
      <Checklist details={details} />
      <EditSuggestions suggestions={details.suggestions} />
      <AiReviewSection jobId={jobId} analysis={analysis} onUpdated={onAnalysisUpdated} />
    </div>
  );
}

function Verdict({ analysis }: { analysis: AnalysisRead }) {
  const { details } = analysis;
  const { required_years: required, resume_years: resumeYears } = details.experience;
  const lacksExperience = required !== null && (resumeYears ?? 0) < required;

  return (
    <Card tone="glow">
      <div className="flex flex-col gap-6 sm:flex-row sm:items-center">
        <ScoreRing score={analysis.score} />
        <div className="space-y-3">
          <p className="text-xs font-semibold uppercase tracking-[0.25em] text-primary">{analysis.resume_name}</p>
          <p className="font-display text-4xl uppercase leading-none tracking-wide">{details.verdict.label}</p>
          <p className="text-sm font-light text-on-main/75">
            {details.title_in_resume
              ? "O nome do cargo aparece no seu currículo."
              : "O nome do cargo da vaga não aparece no currículo — vale citá-lo no resumo."}
          </p>
          {lacksExperience && (
            <p
              role="note"
              className="flex items-start gap-2 rounded-lg border-[1.5px] border-score-mid/40 bg-score-mid/5 p-3 text-sm"
            >
              <IconAlert className="mt-0.5 size-4 text-score-mid" />
              <span>
                A vaga pede {plural(required, "ano", "anos")} de experiência;{" "}
                {resumeYears === null
                  ? "não encontramos datas suficientes no currículo para estimar a sua."
                  : `estimamos ${plural(resumeYears, "ano", "anos")} no currículo.`}
              </span>
            </p>
          )}
        </div>
      </div>
    </Card>
  );
}

function ChipGroup({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="space-y-2.5">
      <h3 className="text-xs font-semibold uppercase tracking-widest text-medium">{title}</h3>
      {children}
    </div>
  );
}

function Skills({ details }: { details: AnalysisDetails }) {
  const { matched, missing, extra_in_resume: extra } = details.skills;
  if (matched.length + missing.length === 0) {
    return (
      <Card title="Habilidades">
        <p className="text-sm text-medium">A vaga não cita habilidades técnicas conhecidas.</p>
      </Card>
    );
  }
  return (
    <Card title="Habilidades" aside={`${matched.length} de ${matched.length + missing.length}`}>
      <div className="space-y-5">
        <ChipGroup title="Faltando no currículo">
          <ChipList tone="missing" items={missing.map((s) => s.name)} empty="Nenhuma — ótimo!" />
        </ChipGroup>
        <ChipGroup title="Encontradas">
          <ChipList tone="match" items={matched.map((s) => s.name)} empty="Nenhuma ainda." />
        </ChipGroup>
        {extra.length > 0 && (
          <ChipGroup title="No currículo, mas a vaga não pede">
            <ChipList tone="neutral" items={extra} empty="" />
          </ChipGroup>
        )}
      </div>
    </Card>
  );
}

function formatSkillName(term: string): string {
  if (term.length <= 4 && /^[a-z]+$/i.test(term)) return term.toUpperCase();
  return term
    .split(" ")
    .map((part) => (part ? part[0].toUpperCase() + part.slice(1) : ""))
    .join(" ");
}

function PromotableKeywords({
  items,
  tone,
  empty,
  busyTerm,
  onPromote,
}: {
  items: string[];
  tone: "missing" | "match";
  empty: string;
  busyTerm: string | null;
  onPromote: (term: string) => void;
}) {
  if (items.length === 0) return <p className="text-sm text-medium">{empty}</p>;
  return (
    <ul className="flex flex-wrap gap-2">
      {items.map((term, index) => (
        <li key={term}>
          <Chip tone={tone} index={index}>
            <span>{term}</span>
            <button
              type="button"
              disabled={busyTerm !== null}
              onClick={() => onPromote(term)}
              title={`Adicionar "${term}" ao catálogo de habilidades e reanalisar`}
              aria-label={`Adicionar ${term} ao catálogo de habilidades`}
              className="ml-1 inline-grid size-4 place-items-center rounded-full border border-current/35 opacity-75 transition hover:bg-on-main/15 hover:opacity-100 disabled:opacity-40"
            >
              <IconPlus className="size-2.5" />
            </button>
          </Chip>
        </li>
      ))}
    </ul>
  );
}

function Keywords({
  jobId,
  details,
  onJobUpdated,
}: {
  jobId: number;
  details: AnalysisDetails;
  onJobUpdated: (updated: JobDetail) => void;
}) {
  const toast = useToast();
  const [busyTerm, setBusyTerm] = useState<string | null>(null);
  const { matched, missing } = details.keywords;

  async function promote(term: string) {
    setBusyTerm(term);
    try {
      const name = formatSkillName(term);
      await createSkill({ name, category: "Outros", aliases: [term], source: "discovered" });
      onJobUpdated(await analyzeJob(jobId));
      toast("success", `"${name}" adicionada ao catálogo e vaga reanalisada.`);
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setBusyTerm(null);
    }
  }

  return (
    <Card title="Palavras-chave" aside={`${matched.length} de ${matched.length + missing.length}`}>
      <div className="space-y-5">
        <ChipGroup title="Faltando">
          <PromotableKeywords
            tone="missing"
            items={missing}
            empty="Nenhuma faltando."
            busyTerm={busyTerm}
            onPromote={promote}
          />
        </ChipGroup>
        <ChipGroup title="Encontradas">
          <PromotableKeywords
            tone="match"
            items={matched}
            empty="Nenhuma encontrada."
            busyTerm={busyTerm}
            onPromote={promote}
          />
        </ChipGroup>
        {matched.length + missing.length > 0 && (
          <p className="text-xs font-light text-medium">
            Clique em <strong className="font-semibold text-on-main">+</strong> em qualquer termo técnico para
            adicioná-lo ao catálogo de habilidades e recalcular esta vaga na hora.
          </p>
        )}
      </div>
    </Card>
  );
}

function CheckItem({ ok, children }: { ok: boolean; children: ReactNode }) {
  return (
    <li className="flex items-center gap-2.5 text-sm">
      <span
        className={`grid size-5 place-items-center rounded-full border-[1.5px] ${ok ? "border-score-high/50 text-score-high" : "border-score-low/50 text-score-low"}`}
      >
        {ok ? <IconCheck className="size-3" /> : <IconX className="size-3" />}
      </span>
      <span className={ok ? "text-on-main/90" : "text-on-main/65"}>{children}</span>
      <span className="sr-only">{ok ? "(tem)" : "(falta)"}</span>
    </li>
  );
}

function Checklist({ details }: { details: AnalysisDetails }) {
  const { format } = details;
  return (
    <Card title="Checklist do currículo" tone="highlight">
      <div className="grid gap-8 sm:grid-cols-2">
        <ChipGroup title="Seções">
          <ul className="space-y-2.5">
            {Object.entries(details.sections).map(([section, present]) => (
              <CheckItem key={section} ok={present}>
                {section}
              </CheckItem>
            ))}
          </ul>
        </ChipGroup>
        <ChipGroup title="Formato e contato">
          <ul className="space-y-2.5">
            <CheckItem ok={format.email}>E-mail</CheckItem>
            <CheckItem ok={format.phone}>Telefone</CheckItem>
            <CheckItem ok={format.linkedin}>Perfil do LinkedIn</CheckItem>
            <CheckItem ok={format.quantified_results > 0}>
              {plural(format.quantified_results, "resultado com número", "resultados com números")}
            </CheckItem>
          </ul>
          <div className="pt-2">
            <Chip tone="neutral">{plural(format.word_count, "palavra", "palavras")}</Chip>
          </div>
        </ChipGroup>
      </div>
    </Card>
  );
}

