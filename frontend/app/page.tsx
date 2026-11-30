"use client";

import { ButtonLink } from "@/components/Button";
import { Card } from "@/components/Card";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { IconFile } from "@/components/icons";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { Stagger } from "@/components/Reveal";
import { Stat } from "@/components/Stat";
import { getDashboard, type Dashboard } from "@/lib/api";
import { formatPercent, plural } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { ActivityCharts, BestJobs, MissingSkills, ResumeUsage } from "./_components/DashboardSections";

export default function DashboardPage() {
  const { data, error, loading, reload } = useResource(getDashboard);

  return (
    <>
      <PageHeader
        eyebrow="Painel"
        title={["Sua busca", "em números"]}
        description="Quantos currículos você enviou, quem respondeu e quais vagas ainda valem a pena."
      />
      {loading && !data && <Loader />}
      {error && <ErrorMessage message={error} onRetry={reload} />}
      {data && <DashboardContent data={data} />}
    </>
  );
}

function DashboardContent({ data }: { data: Dashboard }) {
  if (data.total_resumes === 0) {
    return (
      <EmptyState
        title="Comece pelo seu currículo"
        description="Envie a primeira versão do seu currículo. Depois é só adicionar vagas para ver a compatibilidade de cada uma."
        action={
          <ButtonLink href="/curriculos" variant="primary" icon={<IconFile />}>
            Enviar currículo
          </ButtonLink>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <Stagger as="div" className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-5">
        <Stat label="Enviados" value={data.total_applications} highlight />
        <Stat label="Últimos 7 dias" value={data.sent_last_7_days} />
        <Stat label="Taxa de resposta" value={data.response_rate} format={formatRate} />
        <Stat label="Taxa de entrevista" value={data.interview_rate} format={formatRate} />
        <Stat
          label="Nota média"
          value={data.average_score}
          format={formatRate}
          hint={
            data.average_score === null
              ? `sem envios com nota · ${plural(data.total_jobs, "vaga analisada", "vagas analisadas")}`
              : plural(data.total_jobs, "vaga analisada", "vagas analisadas")
          }
        />
      </Stagger>
      <ActivityCharts data={data} />
      <div className="grid gap-6 lg:grid-cols-2">
        <ResumeUsage rows={data.by_resume} />
        <MissingSkills skills={data.top_missing_skills} />
      </div>
      <Card title="Melhores vagas sem candidatura" tone="glow">
        <BestJobs jobs={data.best_unapplied_jobs} />
      </Card>
    </div>
  );
}

const formatRate = (value: number) => formatPercent(Math.round(value));
