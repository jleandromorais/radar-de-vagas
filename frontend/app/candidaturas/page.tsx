"use client";

import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/Button";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { Field, Input, Select } from "@/components/Field";
import { IconPlus, IconX } from "@/components/icons";
import { Loader, Spinner } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import {
  listApplications,
  listResumes,
  type ApplicationRead,
  type ApplicationStatus,
  type ResumeRead,
} from "@/lib/api";
import { plural, STATUS_OPTIONS } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { ApplicationsTable } from "./_components/ApplicationsTable";
import { NewApplicationForm } from "./_components/NewApplicationForm";

const SEARCH_DELAY_MS = 300;

export default function ApplicationsPage() {
  const [status, setStatus] = useState<ApplicationStatus | "">("");
  const [resumeId, setResumeId] = useState("");
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [creating, setCreating] = useState(false);

  // Espera o usuário parar de digitar antes de buscar.
  useEffect(() => {
    const timer = setTimeout(() => setQuery(search), SEARCH_DELAY_MS);
    return () => clearTimeout(timer);
  }, [search]);

  const load = useCallback(
    () =>
      listApplications({
        status: status || undefined,
        resumeId: resumeId ? Number(resumeId) : undefined,
        q: query,
      }),
    [status, resumeId, query],
  );
  const applications = useResource(load);
  const resumes = useResource(listResumes);
  const list = applications.data;

  function handleCreated() {
    setCreating(false);
    applications.reload();
  }

  function replaceRow(updated: ApplicationRead) {
    if (!list) return;
    applications.setData(list.map((row) => (row.id === updated.id ? updated : row)));
  }

  function removeRow(id: number) {
    if (!list) return;
    applications.setData(list.filter((row) => row.id !== id));
  }

  return (
    <>
      <PageHeader
        eyebrow="Candidaturas"
        title={["Tudo que você", "já enviou"]}
        description="Atualize o status conforme as empresas respondem. O painel calcula as taxas a partir daqui."
        actions={
          <Button
            variant="primary"
            icon={creating ? <IconX /> : <IconPlus />}
            onClick={() => setCreating((open) => !open)}
            aria-expanded={creating}
          >
            {creating ? "Fechar formulário" : "Nova candidatura"}
          </Button>
        }
      />

      {creating && (
        <NewApplicationForm resumes={resumes.data ?? []} onCreated={handleCreated} />
      )}

      <section aria-labelledby="lista-candidaturas" className="space-y-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <h2 id="lista-candidaturas" className="flex items-center gap-3 font-display text-3xl uppercase tracking-wide">
            Registro
            {list && (
              <span className="font-sans text-sm normal-case tracking-normal text-medium">
                {plural(list.length, "candidatura", "candidaturas")}
              </span>
            )}
            {applications.loading && list && <Spinner />}
          </h2>
          <Filters
            status={status}
            onStatus={setStatus}
            resumeId={resumeId}
            onResume={setResumeId}
            resumes={resumes.data ?? []}
            search={search}
            onSearch={setSearch}
          />
        </div>

        {applications.loading && !list && <Loader />}
        {applications.error && <ErrorMessage message={applications.error} onRetry={applications.reload} />}
        {list?.length === 0 && (
          <EmptyState
            title={status || resumeId || query ? "Nada com esses filtros" : "Nenhuma candidatura ainda"}
            description={
              status || resumeId || query
                ? "Tente limpar os filtros."
                : "Registre a partir da análise de uma vaga ou pelo botão Nova candidatura."
            }
          />
        )}
        {list && list.length > 0 && (
          <ApplicationsTable rows={list} onUpdated={replaceRow} onDeleted={removeRow} />
        )}
      </section>
    </>
  );
}

type FiltersProps = {
  status: ApplicationStatus | "";
  onStatus: (status: ApplicationStatus | "") => void;
  resumeId: string;
  onResume: (resumeId: string) => void;
  resumes: ResumeRead[];
  search: string;
  onSearch: (search: string) => void;
};

function Filters({ status, onStatus, resumeId, onResume, resumes, search, onSearch }: FiltersProps) {
  return (
    <div className="grid gap-3 sm:grid-cols-3 lg:w-[40rem]">
      <Field label="Buscar">
        <Input type="search" value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Empresa ou cargo" />
      </Field>
      <Field label="Status">
        <Select value={status} onChange={(e) => onStatus(e.target.value as ApplicationStatus | "")}>
          <option value="">Todos</option>
          {STATUS_OPTIONS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </Select>
      </Field>
      <Field label="Currículo">
        <Select value={resumeId} onChange={(e) => onResume(e.target.value)}>
          <option value="">Todos</option>
          {resumes.map((resume) => (
            <option key={resume.id} value={resume.id}>
              {resume.name}
            </option>
          ))}
        </Select>
      </Field>
    </div>
  );
}
