"use client";

import { useMemo, useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { Checkbox, Field, Input, Select } from "@/components/Field";
import { JobCard } from "@/components/JobCard";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { Stagger } from "@/components/Reveal";
import { listJobs, type JobListItem, type JobSearchResult, type JobSource } from "@/lib/api";
import { plural, SOURCE_LABELS } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { AddJob } from "./_components/AddJob";
import { JobActions } from "./_components/JobActions";

const MIN_SCORE_OPTIONS = [
  { value: 0, label: "Qualquer nota" },
  { value: 55, label: "55% ou mais" },
  { value: 75, label: "75% ou mais" },
];

type SortKey = "score" | "recent";

const SORTERS: Record<SortKey, (a: JobListItem, b: JobListItem) => number> = {
  score: (a, b) => (b.best_score ?? -1) - (a.best_score ?? -1),
  recent: (a, b) => b.created_at.localeCompare(a.created_at),
};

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
  const [sortKey, setSortKey] = useState<SortKey>("score");
  const [hideApplied, setHideApplied] = useState(true);
  const [onlyFavorites, setOnlyFavorites] = useState(false);
  // IDs das vagas da última busca; null = mostrar todas as vagas salvas.
  const [searchIds, setSearchIds] = useState<Set<number> | null>(null);
  const [newIds, setNewIds] = useState<Set<number>>(new Set());

  function showSearchResult(result: JobSearchResult) {
    setSearchIds(new Set(result.jobs.map((job) => job.id)));
    setNewIds(new Set(result.new_ids));
    reload();
  }

  const visibleJobs = useMemo(
    () =>
      (jobs ?? [])
        .filter(
          (job) =>
            (!searchIds || searchIds.has(job.id)) &&
            !(hideApplied && job.applied) &&
            (!onlyFavorites || job.favorite) &&
            matches(job, query, minScore, sourceFilter),
        )
        .sort(SORTERS[sortKey]),
    [jobs, searchIds, hideApplied, onlyFavorites, query, minScore, sourceFilter, sortKey],
  );

  return (
    <>
      <PageHeader
        eyebrow="Vagas"
        title={["Vagas e sua", "compatibilidade"]}
        description="Busque em paralelo em 10 portais (Gupy, Vagas.com, Catho, ProgramaThor, GitHub Vagas BR, Remotive, RemoteOK, Arbeitnow, We Work Remotely e LinkedIn), importe um link ou cole a descrição."
      />
      <Card title="Adicionar vagas" tone="glow" className="mb-12">
        <AddJob onAdded={showSearchResult} />
      </Card>

      <section aria-labelledby="lista-vagas" className="space-y-5">
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <h2 id="lista-vagas" className="font-display text-3xl uppercase tracking-wide">
            {searchIds ? "Resultado da busca" : "Vagas salvas"}
            {jobs && (
              <span className="ml-3 font-sans text-sm normal-case tracking-normal text-medium">
                {plural(visibleJobs.length, "vaga", "vagas")}
              </span>
            )}
          </h2>
          {searchIds && (
            <Button onClick={() => setSearchIds(null)} className="self-start md:self-end">
              Ver todas as salvas
            </Button>
          )}
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-[minmax(0,14rem)_minmax(0,10rem)_minmax(0,10rem)_minmax(0,9rem)]">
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
            <Field label="Ordenar">
              <Select value={sortKey} onChange={(e) => setSortKey(e.target.value as SortKey)}>
                <option value="score">Maior nota</option>
                <option value="recent">Mais recentes</option>
              </Select>
            </Field>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-6">
          <Checkbox
            label="Ocultar vagas em que já me candidatei"
            checked={hideApplied}
            onChange={(e) => setHideApplied(e.target.checked)}
          />
          <Checkbox
            label="Mostrar só favoritas"
            checked={onlyFavorites}
            onChange={(e) => setOnlyFavorites(e.target.checked)}
          />
        </div>

        {loading && !jobs && <Loader />}
        {error && <ErrorMessage message={error} onRetry={reload} />}
        {jobs?.length === 0 && (
          <EmptyState
            title="Nenhuma vaga ainda"
            description="Use uma das abas acima para trazer a primeira vaga."
          />
        )}
        {searchIds?.size === 0 && (
          <EmptyState
            title="A busca não trouxe vagas"
            description="Tente outro termo, mais dias em “Publicadas em” ou outros portais."
          />
        )}
        {jobs && jobs.length > 0 && visibleJobs.length === 0 && searchIds?.size !== 0 && (
          <EmptyState title="Nada com esses filtros" description="Tente outro termo ou baixe a nota mínima." />
        )}
        {visibleJobs.length > 0 && (
          <Stagger className="grid gap-3">
            {visibleJobs.map((job) => (
              <JobCard
                key={job.id}
                job={job}
                isNew={newIds.has(job.id)}
                actions={<JobActions job={job} onChanged={reload} />}
              />
            ))}
          </Stagger>
        )}
      </section>
    </>
  );
}
