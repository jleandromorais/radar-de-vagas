"use client";

import { Card } from "@/components/Card";
import { EmptyState, ErrorMessage } from "@/components/Feedback";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { Stagger } from "@/components/Reveal";
import { listResumes } from "@/lib/api";
import { plural } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { AddResume } from "./_components/AddResume";
import { ResumeItem } from "./_components/ResumeItem";

export default function ResumesPage() {
  const { data: resumes, error, loading, reload } = useResource(listResumes);

  return (
    <>
      <PageHeader
        eyebrow="Currículos"
        title={["Suas versões", "do currículo"]}
        description="Guarde uma versão para cada tipo de vaga. Toda vaga é comparada com todas elas."
      />
      <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
        <Card title="Adicionar" tone="glow" className="lg:sticky lg:top-24">
          <AddResume onCreated={reload} />
        </Card>

        <section aria-labelledby="lista-curriculos" className="space-y-4">
          <h2
            id="lista-curriculos"
            className="flex items-baseline justify-between font-display text-3xl uppercase tracking-wide"
          >
            Versões salvas
            {resumes && (
              <span className="font-sans text-sm normal-case tracking-normal text-medium">
                {plural(resumes.length, "versão", "versões")}
              </span>
            )}
          </h2>
          {loading && !resumes && <Loader />}
          {error && <ErrorMessage message={error} onRetry={reload} />}
          {resumes?.length === 0 && (
            <EmptyState
              title="Nenhum currículo ainda"
              description="Envie um arquivo PDF, DOCX ou TXT, ou cole o texto no formulário."
            />
          )}
          {resumes && resumes.length > 0 && (
            <Stagger className="space-y-4">
              {resumes.map((resume) => (
                <ResumeItem key={resume.id} resume={resume} onDeleted={reload} />
              ))}
            </Stagger>
          )}
        </section>
      </div>
    </>
  );
}
