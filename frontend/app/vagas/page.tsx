"use client";

import { useMemo, useState } from "react";
import { Card } from "@/components/Card";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { Field, Input, Select } from "@/components/Field";
import { JobCard } from "@/components/JobCard";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { Stagger } from "@/components/Reveal";
import { listJobs, type JobListItem, type JobSource } from "@/lib/api";
import { plural, SOURCE_LABELS } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { AddJob } from "./_components/AddJob";

const MIN_SCORE_OPTIONS = [
  { value: 0, label: "Qualquer nota" },
  { value: 55, label: "55% ou mais" },
  { value: 75, label: "75% ou mais" },
];

function matches(job: JobListItem, query: string, minScore: number, source: JobSource | "all"): boolean {
  const text = `${job.title} ${job.company ?? ""} ${job.location ?? ""}`.toLowerCase();
  const scoreOk = minScore === 0 || (job.best_score ?? 0) >= minScore;
  const sourceOk = source === "all" || job.source === source;
  return scoreOk && sourceOk && text.includes(query.trim().toLowerCase());
}

export default function JobsPage() {
  const { data: jobs, error, loading, reload } = useResource(listJobs);
  const [query, setQuery] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [sourceFilter, setSourceFilter] = useState<JobSource | "all">("all");

  const visibleJobs = useMemo(
    () => jobs?.filter((job) => matches(job, query, minScore, sourceFilter)) ?? [],
    [jobs, query, minScore, sourceFilter],
  );

  return (
    <>
      <PageHeader
        eyebrow="Vagas"
        title={["Vagas e sua", "compatibilidade"]}
        description="Busque em vários portais (Vagas.com, Catho, ProgramaThor, Remotive, RemoteOK e LinkedIn), importe um link ou cole a descrição."
      />
      <Card title="Adicionar vagas" tone="glow" className="mb-12">
        <AddJob onAdded={reload} />
      </Card>

      <section aria-labelledby="lista-vagas" className="space-y-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <h2 id="lista-vagas" className="font-display text-3xl uppercase tracking-wide">
            Vagas salvas
            {jobs && (
              <span className="ml-3 font-sans text-sm normal-case tracking-normal text-medium">
                {plural(visibleJobs.length, "vaga", "vagas")}
              </span>
            )}
          </h2>
          <div className="grid gap-3 sm:grid-cols-[minmax(0,14rem)_minmax(0,10rem)_minmax(0,10rem)]">
            <Field label="Buscar">
              <Input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Cargo, empresa ou local"
              />
            </Field>
            <Field label="Portal">
              <Select value={sourceFilter} onChange={(e) => setSourceFilter(e.target.value as JobSource | "all")}>
                <option value="all">Todos os portais</option>
                {(Object.entries(SOURCE_LABELS) as [JobSource, string][]).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </Select>
            </Field>
            <Field label="Nota mínima">
              <Select value={minScore} onChange={(e) => setMinScore(Number(e.target.value))}>
                {MIN_SCORE_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </Select>
            </Field>
          </div>
        </div>

        {loading && !jobs && <Loader />}
        {error && <ErrorMessage message={error} onRetry={reload} />}
        {jobs?.length === 0 && (
          <EmptyState
            title="Nenhuma vaga ainda"
            description="Use uma das abas acima para trazer a primeira vaga."
          />
        )}
        {jobs && jobs.length > 0 && visibleJobs.length === 0 && (
          <EmptyState title="Nada com esses filtros" description="Tente outro termo ou baixe a nota mínima." />
        )}
        {visibleJobs.length > 0 && (
          <Stagger className="grid gap-3">
            {visibleJobs.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </Stagger>
        )}
      </section>
    </>
  );
}
