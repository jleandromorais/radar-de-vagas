import Link from "next/link";
import { Chip } from "@/components/Chip";
import { ScoreBadge } from "@/components/ScoreBadge";
import type { JobListItem } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";

type JobCardProps = {
  job: JobListItem;
  /** Versão enxuta para o painel: sem origem e data. */
  compact?: boolean;
};

export function JobCard({ job, compact = false }: JobCardProps) {
  const place = [job.company, job.location].filter(Boolean).join(" · ");
  return (
    <Link
      href={`/vagas/${job.id}`}
      className="group/job flex items-center gap-4 rounded-xl border-[1.5px] border-border bg-low-alpha p-4 backdrop-blur-sm transition-[translate,border-color,box-shadow] duration-300 ease-reveal hover:-translate-y-1 hover:border-primary/70 hover:shadow-[0_18px_40px_-24px_var(--color-primary)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main sm:p-5"
    >
      <div className="min-w-0 flex-1 space-y-1.5">
        <p className="truncate font-display text-xl uppercase leading-tight tracking-wide transition-colors group-hover/job:text-primary sm:text-2xl">
          {job.title}
        </p>
        {place && <p className="truncate text-sm text-on-main/70">{place}</p>}
        <div className="flex flex-wrap items-center gap-2 pt-1 text-xs text-medium">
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
      </div>
      <ScoreBadge score={job.best_score} size="lg" />
    </Link>
  );
}
