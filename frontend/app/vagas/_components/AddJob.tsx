"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Checkbox, Field, Input, Select, Textarea } from "@/components/Field";
import { ErrorMessage } from "@/components/Feedback";
import { IconPlus, IconSearch } from "@/components/icons";
import { RadarLoader } from "@/components/RadarLoader";
import { Tabs } from "@/components/Tabs";
import { useToast } from "@/components/Toast";
import {
  ApiError,
  createManualJob,
  errorMessage,
  importJobFromUrl,
  searchJobs,
  getLinkedInStatus,
  type JobDetail,
  type JobSearchPeriod,
} from "@/lib/api";
import { useResource } from "@/lib/useResource";
import { LinkedInConnect } from "./LinkedInConnect";

type Mode = "linkedin" | "link" | "colar";

const MAX_PUBLIC = 25;
const MAX_LOGGED = 15; // com a conta logada, poucas vagas por busca protegem o perfil

const PASTE_TIP = "Dica: abra a vaga no navegador, copie a descrição e use a aba “Colar descrição”.";

export function AddJob({ onAdded }: { onAdded: () => void }) {
  const [mode, setMode] = useState<Mode>("linkedin");
  return (
    <Tabs<Mode>
      label="Como adicionar vagas"
      active={mode}
      onChange={setMode}
      items={[
        { key: "linkedin", label: "Buscar no LinkedIn", content: <SearchForm onAdded={onAdded} /> },
        { key: "link", label: "Importar link", content: <ImportForm /> },
        { key: "colar", label: "Colar descrição", content: <ManualForm /> },
      ]}
    />
  );
}

/** Mensagem de erro; quando o LinkedIn bloqueia ou falha, sugere colar a descrição. */
function JobError({ error }: { error: unknown }) {
  const blocked = error instanceof ApiError && (error.status === 429 || error.status === 502);
  return <ErrorMessage message={errorMessage(error)}>{blocked && PASTE_TIP}</ErrorMessage>;
}

function SearchForm({ onAdded }: { onAdded: () => void }) {
  const [term, setTerm] = useState("");
  const [location, setLocation] = useState("Brasil");
  const [period, setPeriod] = useState<JobSearchPeriod>("7d");
  const [remote, setRemote] = useState(false);
  const [limit, setLimit] = useState(10);
  const linkedin = useResource(getLinkedInStatus);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  const connected = linkedin.data?.status === "conectado";
  const maxLimit = connected ? MAX_LOGGED : MAX_PUBLIC;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await searchJobs({
        term: term.trim(),
        location: location.trim(),
        period,
        remote,
        limit: Math.min(limit, maxLimit),
      });
      toast(
        "success",
        `Encontradas ${result.found} · novas ${result.created} · já salvas ${result.already_saved}.`,
      );
      onAdded();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <LinkedInConnect resource={linkedin} />
      <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
        <Field label="Cargo ou termo" required className="sm:col-span-2 lg:col-span-2">
          <Input required minLength={2} value={term} onChange={(e) => setTerm(e.target.value)} placeholder="Analista de dados" />
        </Field>
        <Field label="Local" className="lg:col-span-2">
          <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="São Paulo" />
        </Field>
        <Field label="Publicadas em">
          <Select value={period} onChange={(e) => setPeriod(e.target.value as JobSearchPeriod)}>
            <option value="24h">Últimas 24 horas</option>
            <option value="7d">Últimos 7 dias</option>
            <option value="30d">Últimos 30 dias</option>
          </Select>
        </Field>
        <Field label="Quantidade">
          <Input
            type="number"
            min={1}
            max={maxLimit}
            value={limit}
            onChange={(e) => setLimit(Math.min(maxLimit, Math.max(1, Number(e.target.value) || 1)))}
          />
        </Field>
      </fieldset>
      <div className="flex flex-wrap items-center gap-4">
        <Checkbox label="Só vagas remotas" checked={remote} disabled={busy} onChange={(e) => setRemote(e.target.checked)} />
        <Button type="submit" variant="primary" icon={<IconSearch />} busy={busy}>
          {busy ? "Buscando" : "Buscar vagas"}
        </Button>
      </div>
      {busy && (
        <RadarLoader
          label="Buscando no LinkedIn"
          hint={
            connected
              ? "O Chrome abre com a sua conta e lê vaga por vaga, com pausas. Pode levar de 1 a 2 minutos — não feche a janela."
              : "Lendo cada vaga e comparando com seus currículos. Pode levar de 30 a 45 segundos."
          }
        />
      )}
      {error !== null && <JobError error={error} />}
    </form>
  );
}

/** Envio que cria uma vaga e abre a análise dela. */
function useCreateJob() {
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function create(save: () => Promise<JobDetail>) {
    setBusy(true);
    setError(null);
    try {
      const detail = await save();
      toast("success", `Vaga "${detail.job.title}" salva e analisada.`);
      router.push(`/vagas/${detail.job.id}`);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return { busy, error, create };
}

function ImportForm() {
  const [url, setUrl] = useState("");
  const { busy, error, create } = useCreateJob();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create(() => importJobFromUrl(url.trim()));
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <Field label="Link da vaga no LinkedIn" required>
        <Input
          type="url"
          required
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://www.linkedin.com/jobs/view/..."
        />
      </Field>
      <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy}>
        {busy ? "Importando" : "Importar vaga"}
      </Button>
      {error !== null && <JobError error={error} />}
    </form>
  );
}

function ManualForm() {
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [url, setUrl] = useState("");
  const [description, setDescription] = useState("");
  const { busy, error, create } = useCreateJob();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create(() =>
      createManualJob({
        title: title.trim(),
        description,
        company: company.trim() || undefined,
        location: location.trim() || undefined,
        url: url.trim() || undefined,
      }),
    );
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2">
        <Field label="Cargo" required>
          <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Analista de BI" />
        </Field>
        <Field label="Empresa">
          <Input value={company} onChange={(e) => setCompany(e.target.value)} />
        </Field>
        <Field label="Local">
          <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Remoto" />
        </Field>
        <Field label="Link (opcional)">
          <Input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://..." />
        </Field>
        <Field label="Descrição da vaga" required className="sm:col-span-2">
          <Textarea
            required
            rows={10}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Cole aqui a descrição completa: responsabilidades, requisitos, diferenciais…"
          />
        </Field>
      </fieldset>
      <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy}>
        {busy ? "Analisando" : "Salvar e analisar"}
      </Button>
      {error !== null && <JobError error={error} />}
    </form>
  );
}
