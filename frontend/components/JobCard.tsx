import Link from "next/link";
import type { ReactNode } from "react";
import { Chip } from "@/components/Chip";
import { ScoreBadge } from "@/components/ScoreBadge";
import type { JobListItem } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";

type JobCardProps = {
  job: JobListItem;
  /** Versão enxuta para o painel: sem origem e data. */
  compact?: boolean;
  /** Vaga que chegou na última busca e ainda não tinha sido vista. */
  isNew?: boolean;
  /** Botões de ação rápida; ficam por cima do link do card. */
  actions?: ReactNode;
};

export function JobCard({ job, compact = false, isNew = false, actions }: JobCardProps) {
  const place = [job.company, job.location].filter(Boolean).join(" · ");
  return (
    <article className="group/job relative flex items-center gap-4 rounded-xl border-[1.5px] border-border bg-low-alpha p-4 backdrop-blur-sm transition-[translate,border-color,box-shadow] duration-300 ease-reveal hover:-translate-y-1 hover:border-primary/70 hover:shadow-[0_18px_40px_-24px_var(--color-primary)] has-[a:focus-visible]:outline-2 has-[a:focus-visible]:outline-offset-2 has-[a:focus-visible]:outline-on-main sm:p-5">
      <div className="min-w-0 flex-1 space-y-1.5">
        {/* O ::after estica o link sobre o card inteiro; as ações ficam acima dele (z-10). */}
        <Link
          href={`/vagas/${job.id}`}
          className="block truncate font-display text-xl uppercase leading-tight tracking-wide outline-none transition-colors after:absolute after:inset-0 after:rounded-xl group-hover/job:text-primary sm:text-2xl"
        >
          {job.title}
        </Link>
        {place && <p className="truncate text-sm text-on-main/70">{place}</p>}
        <div className="flex flex-wrap items-center gap-2 pt-1 text-xs text-medium">
          {job.favorite && <Chip tone="primary">★ Favorita</Chip>}
          {isNew && <Chip tone="match">Nova</Chip>}
          {!compact && <Chip>{SOURCE_LABELS[job.source]}</Chip>}
          {!compact && job.posted_at && <span>Publicada: {job.posted_at}</span>}
          {job.best_resume_name ? (
            <span>
              Envie: <strong className="font-semibold text-on-main/90">{job.best_resume_name}</strong>
            </span>
          ) : (
            <span>Sem currículo para comparar</span>
          )}
          {job.applied && <Chip tone="primary">Já candidatado</Chip>}
        </div>
        {actions && <div className="relative z-10 flex flex-wrap gap-2 pt-2">{actions}</div>}
      </div>
      <ScoreBadge score={job.best_score} size="lg" />
    </article>
  );
}
