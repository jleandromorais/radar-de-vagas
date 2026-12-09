"use client";

import { useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { Textarea } from "@/components/Field";
import { ErrorMessage } from "@/components/Feedback";
import { IconAlert, IconCheck, IconDownload, IconRefresh, IconSparkle } from "@/components/icons";
import { ScoreRing } from "@/components/ScoreRing";
import { useToast } from "@/components/Toast";
import { downloadTailoredPdf, errorMessage, requestAiReview, type AIReview, type AnalysisRead } from "@/lib/api";

type AiReviewSectionProps = {
  jobId: number;
  analysis: AnalysisRead;
  onUpdated: (updated: AnalysisRead) => void;
};

export function AiReviewSection({ jobId, analysis, onUpdated }: AiReviewSectionProps) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [downloadingPdf, setDownloadingPdf] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [editedSummary, setEditedSummary] = useState<string | null>(null);
  const review = analysis.ai_review;
  const activeSummary = editedSummary ?? review?.rewritten_summary ?? "";
  const hasCustomSummary = editedSummary !== null && editedSummary.trim() !== (review?.rewritten_summary ?? "").trim();

  async function runReview(force: boolean) {
    setBusy(true);
    setError(null);
    try {
      const updated = await requestAiReview(jobId, analysis.resume_id, force);
      setEditedSummary(null);
      onUpdated(updated);
      toast("success", "Revisão com IA concluída.");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function generatePdf() {
    setDownloadingPdf(true);
    setError(null);
    try {
      const filename = await downloadTailoredPdf(
        jobId,
        analysis.resume_id,
        hasCustomSummary ? editedSummary : undefined,
      );
      toast("success", `Currículo adaptado salvo: ${filename}`);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setDownloadingPdf(false);
    }
  }

  async function copySummary(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      toast("success", "Resumo copiado para a área de transferência.");
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      toast("error", "Não foi possível copiar automaticamente.");
    }
  }

  if (!review) {
    return (
      <Card tone="glow">
        <div className="space-y-4">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <p className="font-display text-2xl uppercase tracking-wide">Revisão com IA (Gemini)</p>
              <p className="text-sm font-light text-medium">
                Segunda opinião crítica do currículo frente à vaga, com sugestões reescritas e sem inventar experiência.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="primary" icon={<IconSparkle />} busy={busy} disabled={downloadingPdf} onClick={() => runReview(false)}>
                {busy ? "Analisando" : "Julgar com IA"}
              </Button>
              <Button icon={<IconDownload />} busy={downloadingPdf} disabled={busy} onClick={generatePdf}>
                {downloadingPdf ? "Gerando PDF" : "Gerar currículo em PDF"}
              </Button>
            </div>
          </div>
          {busy && (
            <p className="text-sm text-primary">
              O Gemini está lendo a vaga e o seu currículo. Isso costuma levar alguns segundos…
            </p>
          )}
          {downloadingPdf && (
            <p className="text-sm text-primary">
              O Gemini está adaptando o seu currículo para a vaga e montando o PDF ATS…
            </p>
          )}
          {error && <ErrorMessage message={error} onRetry={() => runReview(false)} />}
        </div>
      </Card>
    );
  }

  return (
    <Card
      title="Revisão com IA"
      tone="glow"
      aside={
        <div className="flex flex-wrap items-center gap-2">
          <Chip tone="neutral">
            {review.provider} · {review.model}
          </Chip>
          <Button variant="primary" icon={<IconDownload />} busy={downloadingPdf} disabled={busy} onClick={generatePdf}>
            {downloadingPdf ? "Gerando PDF" : "Baixar currículo em PDF"}
          </Button>
          <Button icon={<IconRefresh />} busy={busy} disabled={downloadingPdf} onClick={() => runReview(true)}>
            {busy ? "Reavaliando" : "Reavaliar"}
          </Button>
        </div>
      }
    >
      <div className="space-y-6">
        {downloadingPdf && (
          <p className="text-sm text-primary">
            Adaptando seu currículo com as sugestões da análise e montando o PDF pronto para ATS…
          </p>
        )}
        {error && <ErrorMessage message={error} onRetry={() => runReview(true)} />}

        <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
          <ScoreRing score={review.score} label="nota IA" />
          <div className="space-y-2">
            <p className="font-display text-3xl uppercase leading-none tracking-wide">{review.verdict}</p>
            <p className="text-sm font-light leading-relaxed text-on-main/80">{review.summary}</p>
          </div>
        </div>

        <ReviewHighlights review={review} />

        {review.rewritten_summary && (
          <div className="space-y-2.5 rounded-xl border-[1.5px] border-primary/35 bg-primary/5 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-widest text-primary">
                  Resumo profissional para esta vaga
                </h3>
                <p className="text-xs font-light text-medium">
                  Edite como preferir — se alterar aqui, o texto editado vai direto para o PDF.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {hasCustomSummary && (
                  <Button onClick={() => setEditedSummary(null)}>Restaurar sugestão</Button>
                )}
                <Button icon={<IconCheck />} onClick={() => copySummary(activeSummary)}>
                  {copied ? "Copiado" : "Copiar resumo"}
                </Button>
              </div>
            </div>
            <Textarea
              rows={4}
              aria-label="Resumo profissional para o PDF"
              value={activeSummary}
              onChange={(event) => setEditedSummary(event.target.value)}
            />
          </div>
        )}

        {review.edits.length > 0 && (
          <div className="space-y-3">
            <h3 className="text-xs font-semibold uppercase tracking-widest text-medium">
              O que ajustar com exemplos práticos
            </h3>
            <ul className="space-y-3">
              {review.edits.map((edit, index) => (
                <li
                  key={`${edit.section}-${index}`}
                  className="space-y-2 rounded-xl border-[1.5px] border-border bg-low-alpha p-4"
                >
                  <p className="text-xs font-semibold uppercase tracking-widest text-primary">{edit.section}</p>
                  <p className="text-sm font-light text-on-main/75">{edit.reason}</p>
                  <p className="rounded-lg border border-border bg-main/60 p-3 text-sm leading-relaxed text-on-main/90">
                    {edit.example}
                  </p>
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="text-xs font-light text-medium">
          A IA atua como segunda opinião e não inventa experiências — revise e adapte com suas palavras antes de enviar.
        </p>
      </div>
    </Card>
  );
}

function ReviewHighlights({ review }: { review: AIReview }) {
  return (
    <div className="grid gap-6 xl:grid-cols-2">
      <div className="space-y-2.5">
        <h3 className="text-xs font-semibold uppercase tracking-widest text-medium">Pontos fortes</h3>
        <ul className="space-y-2">
          {review.strengths.map((item, index) => (
            <li key={index} className="flex items-start gap-2.5 text-sm text-on-main/85">
              <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full border-[1.5px] border-score-high/50 text-score-high">
                <IconCheck className="size-3" />
              </span>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-2.5">
        <h3 className="text-xs font-semibold uppercase tracking-widest text-medium">Lacunas e pontos de atenção</h3>
        <ul className="space-y-2">
          {review.weaknesses.map((item, index) => (
            <li key={index} className="flex items-start gap-2.5 text-sm text-on-main/80">
              <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full border-[1.5px] border-score-mid/50 text-score-mid">
                <IconAlert className="size-3" />
              </span>
              <span>{item}</span>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
