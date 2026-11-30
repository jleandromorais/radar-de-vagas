"use client";

import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { JobCard } from "@/components/JobCard";
import { BarList, type BarItem } from "@/components/Meter";
import { Stagger } from "@/components/Reveal";
import type { ApplicationStatus, CountItem, Dashboard } from "@/lib/api";
import { formatMonth, formatPercent, plural, STATUS_LABELS } from "@/lib/format";

const statusLabel = (key: string) => STATUS_LABELS[key as ApplicationStatus] ?? key;

function toBars(items: CountItem[], label: (key: string) => string = (key) => key): BarItem[] {
  return items.map((item) => ({ key: item.key, label: label(item.key), value: item.count }));
}

function ChartOrEmpty({ items }: { items: BarItem[] }) {
  const hasData = items.some((item) => item.value > 0);
  if (!hasData) return <p className="text-sm text-medium">Nenhuma candidatura registrada ainda.</p>;
  return <BarList items={items} />;
}

export function ActivityCharts({ data }: { data: Dashboard }) {
  return (
    <div className="grid gap-6 md:grid-cols-3">
      <Card title="Por status">
        <ChartOrEmpty items={toBars(data.by_status, statusLabel)} />
      </Card>
      <Card title="Por mês">
        <ChartOrEmpty items={toBars(data.by_month, formatMonth)} />
      </Card>
      <Card title="Por canal">
        <ChartOrEmpty items={toBars(data.by_channel)} />
      </Card>
    </div>
  );
}

export function ResumeUsage({ rows }: { rows: Dashboard["by_resume"] }) {
  return (
    <Card title="Por currículo" tone="highlight">
      {rows.length === 0 ? (
        <p className="text-sm text-medium">Nenhum envio ainda.</p>
      ) : (
        <div className="-mx-2 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-widest text-medium">
              <tr>
                <th className="px-2 pb-3 font-semibold">Currículo</th>
                <th className="px-2 pb-3 text-right font-semibold">Enviados</th>
                <th className="px-2 pb-3 text-right font-semibold">Entrevistas</th>
                <th className="px-2 pb-3 text-right font-semibold">Conversão</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.resume_id ?? row.name} className="border-t border-border/70">
                  <td className="px-2 py-3">{row.name}</td>
                  <td className="px-2 py-3 text-right font-display text-xl tabular-nums">{row.sent}</td>
                  <td className="px-2 py-3 text-right font-display text-xl tabular-nums">
                    {row.interviews}
                  </td>
                  <td className="px-2 py-3 text-right text-medium tabular-nums">
                    {row.sent ? formatPercent(Math.round((row.interviews / row.sent) * 100)) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

export function MissingSkills({ skills }: { skills: Dashboard["top_missing_skills"] }) {
  return (
    <Card title="Habilidades que mais faltam" aside="nas vagas salvas">
      {skills.length === 0 ? (
        <p className="text-sm text-medium">Nada faltando por enquanto.</p>
      ) : (
        <ul className="flex flex-wrap gap-2">
          {skills.map((skill, index) => (
            <li key={skill.name}>
              <Chip tone="missing" index={index} title={skill.category}>
                {skill.name}
                <span className="text-xs text-medium">· {plural(skill.jobs, "vaga", "vagas")}</span>
              </Chip>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}

export function BestJobs({ jobs }: { jobs: Dashboard["best_unapplied_jobs"] }) {
  if (jobs.length === 0) {
    return <p className="text-sm text-medium">Nenhuma vaga pendente. Adicione vagas para ver as melhores aqui.</p>;
  }
  return (
    <Stagger className="grid gap-3">
      {jobs.map((job) => (
        <JobCard key={job.id} job={job} compact />
      ))}
    </Stagger>
  );
}
