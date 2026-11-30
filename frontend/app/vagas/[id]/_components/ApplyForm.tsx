"use client";

import { useState, type FormEvent } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { Card } from "@/components/Card";
import { Field, Input, Select, Textarea } from "@/components/Field";
import { ErrorMessage } from "@/components/Feedback";
import { IconSend } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { ApiError, createApplication, errorMessage, type AnalysisRead } from "@/lib/api";
import { CHANNELS, todayIso } from "@/lib/format";

type ApplyFormProps = {
  jobId: number;
  analyses: AnalysisRead[];
  defaultResumeId: number | null;
  onClose: () => void;
};

type Outcome = { kind: "idle" } | { kind: "done" } | { kind: "duplicate"; message: string } | { kind: "error"; message: string };

export function ApplyForm({ jobId, analyses, defaultResumeId, onClose }: ApplyFormProps) {
  const [resumeId, setResumeId] = useState(defaultResumeId ? String(defaultResumeId) : "");
  const [channel, setChannel] = useState<string>(CHANNELS[0]);
  const [appliedAt, setAppliedAt] = useState(todayIso);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [outcome, setOutcome] = useState<Outcome>({ kind: "idle" });
  const toast = useToast();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      await createApplication({
        job_id: jobId,
        resume_id: resumeId ? Number(resumeId) : undefined,
        channel,
        applied_at: appliedAt,
        notes: notes.trim() || undefined,
      });
      toast("success", "Candidatura registrada. Boa sorte!");
      setOutcome({ kind: "done" });
    } catch (error) {
      const message = errorMessage(error);
      const duplicate = error instanceof ApiError && error.status === 409;
      setOutcome(duplicate ? { kind: "duplicate", message } : { kind: "error", message });
    } finally {
      setBusy(false);
    }
  }

  if (outcome.kind === "done" || outcome.kind === "duplicate") {
    return (
      <Card title={outcome.kind === "done" ? "Candidatura registrada" : "Já registrada"} tone="highlight">
        <div className="flex flex-wrap items-center gap-3">
          <p className="text-sm text-on-main/80">
            {outcome.kind === "done"
              ? "Acompanhe o status na página de candidaturas."
              : outcome.message}
          </p>
          <ButtonLink href="/candidaturas" variant="primary" icon={<IconSend />}>
            Ver candidaturas
          </ButtonLink>
          <Button onClick={onClose}>Fechar</Button>
        </div>
      </Card>
    );
  }

  return (
    <Card title="Registrar candidatura" tone="highlight">
      <form onSubmit={handleSubmit} className="space-y-5">
        <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-3">
          <Field label="Currículo enviado">
            <Select value={resumeId} onChange={(e) => setResumeId(e.target.value)}>
              {analyses.length === 0 && <option value="">Não informado</option>}
              {analyses.map((analysis) => (
                <option key={analysis.resume_id} value={analysis.resume_id}>
                  {analysis.resume_name} ({Math.round(analysis.score)}%)
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Canal">
            <Select value={channel} onChange={(e) => setChannel(e.target.value)}>
              {CHANNELS.map((option) => (
                <option key={option}>{option}</option>
              ))}
            </Select>
          </Field>
          <Field label="Data do envio">
            <Input type="date" required value={appliedAt} onChange={(e) => setAppliedAt(e.target.value)} />
          </Field>
          <Field label="Notas" className="sm:col-span-3">
            <Textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Recrutador, salário combinado, próximos passos…" />
          </Field>
        </fieldset>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="primary" icon={<IconSend />} busy={busy}>
            Registrar
          </Button>
          <Button onClick={onClose} disabled={busy}>
            Cancelar
          </Button>
        </div>
        {outcome.kind === "error" && <ErrorMessage message={outcome.message} />}
      </form>
    </Card>
  );
}
