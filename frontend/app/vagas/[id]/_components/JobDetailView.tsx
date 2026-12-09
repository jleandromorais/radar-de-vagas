"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useState } from "react";
import { Button, ButtonLink } from "@/components/Button";
import { ConfirmDelete } from "@/components/ConfirmDelete";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { IconArrowLeft, IconExternal, IconFile, IconRefresh, IconSend } from "@/components/icons";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { useToast } from "@/components/Toast";
import { analyzeJob, deleteJob, errorMessage, getJob, type AnalysisRead, type JobDetail } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { AnalysisPanel } from "./AnalysisPanel";
import { ApplyForm } from "./ApplyForm";
import { JobDescription } from "./JobDescription";
import { ResumeRanking } from "./ResumeRanking";

export function JobDetailView() {
  const { id } = useParams<{ id: string }>();
  const jobId = Number(id);
  const load = useCallback(() => getJob(jobId), [jobId]);
  const { data, error, loading, reload, setData } = useResource(load);

  return (
    <>
      <Link
        href="/vagas"
        className="mb-8 inline-flex items-center gap-2 text-sm text-medium transition-colors hover:text-on-main focus-visible:outline-2 focus-visible:outline-on-main"
      >
        <IconArrowLeft /> Todas as vagas
      </Link>
      {loading && !data && <Loader label="Analisando" />}
      {error && <ErrorMessage message={error} onRetry={reload} />}
      {data && <JobDetailContent key={data.job.id} detail={data} onChange={setData} />}
    </>
  );
}

type JobDetailContentProps = {
  detail: JobDetail;
  onChange: (detail: JobDetail) => void;
};

function JobDetailContent({ detail, onChange }: JobDetailContentProps) {
  const { job, analyses, recommended_resume_id: recommendedId } = detail;
  const router = useRouter();
  const toast = useToast();
  const [selectedId, setSelectedId] = useState(recommendedId ?? analyses[0]?.resume_id ?? null);
  const [applying, setApplying] = useState(false);
  const [reanalyzing, setReanalyzing] = useState(false);
  const selected = analyses.find((analysis) => analysis.resume_id === selectedId) ?? analyses[0];

  async function reanalyze() {
    setReanalyzing(true);
    try {
      onChange(await analyzeJob(job.id));
      toast("success", "Análise atualizada com os currículos atuais.");
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setReanalyzing(false);
    }
  }

  async function remove() {
    await deleteJob(job.id);
    toast("success", `Vaga "${job.title}" apagada.`);
    router.push("/vagas");
  }

  function handleAnalysisUpdated(updated: AnalysisRead) {
    onChange({
      ...detail,
      analyses: analyses.map((item) => (item.resume_id === updated.resume_id ? updated : item)),
    });
  }

  const meta = [job.company, job.location, job.posted_at && `publicada: ${job.posted_at}`].filter(Boolean);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow={`Vaga · ${SOURCE_LABELS[job.source]}`}
        title={[job.title]}
        description={meta.join(" · ") || undefined}
      />
      <div className="-mt-4 flex flex-wrap items-center gap-2">
        <Button variant="primary" icon={<IconSend />} onClick={() => setApplying((open) => !open)} aria-expanded={applying}>
          Registrar candidatura
        </Button>
        <Button icon={<IconRefresh />} busy={reanalyzing} onClick={reanalyze}>
          Reanalisar
        </Button>
        {job.url && (
          <ButtonLink href={job.url} external icon={<IconExternal />}>
            Ver anúncio
          </ButtonLink>
        )}
        <ConfirmDelete question="Apagar esta vaga e suas análises?" label="Apagar vaga" onConfirm={remove} />
      </div>

      {applying && (
        <ApplyForm
          jobId={job.id}
          analyses={analyses}
          defaultResumeId={selected?.resume_id ?? null}
          onClose={() => setApplying(false)}
        />
      )}

      {analyses.length === 0 ? (
        <EmptyState
          title="Nenhum currículo para comparar"
          description="Envie pelo menos um currículo e clique em Reanalisar para ver a compatibilidade."
          action={
            <ButtonLink href="/curriculos" variant="primary" icon={<IconFile />}>
              Enviar currículo
            </ButtonLink>
          }
        />
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,4fr)_minmax(0,8fr)]">
          <ResumeRanking
            analyses={analyses}
            recommendedId={recommendedId}
            selectedId={selected.resume_id}
            onSelect={setSelectedId}
          />
          <AnalysisPanel
            key={selected.resume_id}
            jobId={job.id}
            analysis={selected}
            onAnalysisUpdated={handleAnalysisUpdated}
            onJobUpdated={onChange}
          />
        </div>
      )}

      <JobDescription description={job.description} />
    </div>
  );
}
