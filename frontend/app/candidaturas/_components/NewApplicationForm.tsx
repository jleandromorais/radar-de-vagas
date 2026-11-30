"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Field, Input, Select, Textarea } from "@/components/Field";
import { IconPlus } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { createApplication, errorMessage, type ApplicationStatus, type ResumeRead } from "@/lib/api";
import { CHANNELS, STATUS_OPTIONS, todayIso } from "@/lib/format";

type NewApplicationFormProps = {
  resumes: ResumeRead[];
  onCreated: () => void;
};

/** Candidatura feita fora do app (sem vaga cadastrada): empresa e cargo são obrigatórios. */
export function NewApplicationForm({ resumes, onCreated }: NewApplicationFormProps) {
  const [company, setCompany] = useState("");
  const [role, setRole] = useState("");
  const [url, setUrl] = useState("");
  const [resumeId, setResumeId] = useState("");
  const [channel, setChannel] = useState<string>(CHANNELS[0]);
  const [appliedAt, setAppliedAt] = useState(todayIso);
  const [status, setStatus] = useState<ApplicationStatus>("enviado");
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      await createApplication({
        company: company.trim(),
        role: role.trim(),
        url: url.trim() || undefined,
        resume_id: resumeId ? Number(resumeId) : undefined,
        channel,
        applied_at: appliedAt,
        status,
        notes: notes.trim() || undefined,
      });
      toast("success", `Candidatura para ${company.trim()} registrada.`);
      onCreated();
    } catch (error) {
      toast("error", errorMessage(error));
      setBusy(false);
    }
  }

  return (
    <Card title="Nova candidatura" tone="highlight" className="mb-12">
      <form onSubmit={handleSubmit} className="space-y-5">
        <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Empresa" required>
            <Input required value={company} onChange={(e) => setCompany(e.target.value)} />
          </Field>
          <Field label="Cargo" required>
            <Input required value={role} onChange={(e) => setRole(e.target.value)} />
          </Field>
          <Field label="Link da vaga" className="sm:col-span-2">
            <Input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://..." />
          </Field>
          <Field label="Currículo">
            <Select value={resumeId} onChange={(e) => setResumeId(e.target.value)}>
              <option value="">Não informado</option>
              {resumes.map((resume) => (
                <option key={resume.id} value={resume.id}>
                  {resume.name}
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
          <Field label="Status">
            <Select value={status} onChange={(e) => setStatus(e.target.value as ApplicationStatus)}>
              {STATUS_OPTIONS.map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Notas" className="sm:col-span-2 lg:col-span-4">
            <Textarea rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
          </Field>
        </fieldset>
        <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy}>
          Registrar candidatura
        </Button>
      </form>
    </Card>
  );
}
