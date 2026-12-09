"use client";

import { useCallback, useState } from "react";
import { Button } from "@/components/Button";
import { ErrorMessage } from "@/components/Feedback";
import { IconRefresh } from "@/components/icons";
import { Loader } from "@/components/Loader";
import { PageHeader } from "@/components/PageHeader";
import { useToast } from "@/components/Toast";
import {
  errorMessage,
  getSkillSuggestions,
  listSkillCategories,
  listSkills,
  reanalyzeAllJobs,
  type SkillEntry,
  type SkillSuggestion,
} from "@/lib/api";
import { plural } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { AddSkillForm } from "./_components/AddSkillForm";
import { SkillList } from "./_components/SkillList";
import { SkillSuggestionsCard } from "./_components/SkillSuggestionsCard";

type CatalogBundle = {
  skills: SkillEntry[];
  categories: string[];
  suggestions: SkillSuggestion[];
};

export default function SkillsPage() {
  const toast = useToast();
  const [reanalyzing, setReanalyzing] = useState(false);
  const [dirtyCatalog, setDirtyCatalog] = useState(false);

  const load = useCallback(async (): Promise<CatalogBundle> => {
    const [skills, categories, suggestions] = await Promise.all([
      listSkills(),
      listSkillCategories(),
      getSkillSuggestions(),
    ]);
    return { skills, categories, suggestions };
  }, []);

  const { data, error, loading, reload, setData } = useResource(load);

  async function handleReanalyzeAll() {
    setReanalyzing(true);
    try {
      const result = await reanalyzeAllJobs();
      setDirtyCatalog(false);
      await reload();
      toast(
        "success",
        `${plural(result.jobs_reanalyzed, "vaga reanalisada", "vagas reanalisadas")} com o catálogo atual.`,
      );
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setReanalyzing(false);
    }
  }

  function handleCreated(skill: SkillEntry, fromTerm?: string) {
    setDirtyCatalog(true);
    if (!data) return;
    setData({
      ...data,
      skills: [skill, ...data.skills],
      suggestions: fromTerm
        ? data.suggestions.filter((item) => item.term !== fromTerm)
        : data.suggestions.filter((item) => !skill.aliases.includes(item.term)),
    });
  }

  function handleUpdated(updated: SkillEntry) {
    setDirtyCatalog(true);
    if (!data) return;
    setData({
      ...data,
      skills: data.skills.map((item) => (item.id === updated.id ? updated : item)),
    });
  }

  function handleDeleted(id: number) {
    setDirtyCatalog(true);
    if (!data) return;
    setData({
      ...data,
      skills: data.skills.filter((item) => item.id !== id),
    });
  }

  function handleDismissed(term: string) {
    if (!data) return;
    setData({
      ...data,
      suggestions: data.suggestions.filter((item) => item.term !== term),
    });
  }

  function handleAiDiscovered(aiItems: SkillSuggestion[]) {
    if (!data) return;
    const aiTerms = new Set(aiItems.map((item) => item.term));
    const remaining = data.suggestions.filter((item) => !aiTerms.has(item.term));
    setData({
      ...data,
      suggestions: [...aiItems, ...remaining],
    });
  }

  return (
    <>
      <PageHeader
        eyebrow="Catálogo ATS"
        title={["Habilidades que", "evoluem com as vagas"]}
        description="A cada vaga adicionada, o sistema identifica termos fora do catálogo. Aprove para o ATS ficar cada vez mais preciso na sua área."
        actions={
          <Button
            variant={dirtyCatalog ? "primary" : "default"}
            icon={<IconRefresh />}
            busy={reanalyzing}
            onClick={handleReanalyzeAll}
          >
            {reanalyzing ? "Reanalisando" : "Reanalisar todas as vagas"}
          </Button>
        }
      />

      {dirtyCatalog && (
        <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border-[1.5px] border-primary/45 bg-primary/10 px-4 py-3 text-sm">
          <p>
            O catálogo foi atualizado. Clique em <strong className="font-semibold">Reanalisar todas as vagas</strong>{" "}
            para recalcular as notas salvas.
          </p>
          <Button variant="primary" icon={<IconRefresh />} busy={reanalyzing} onClick={handleReanalyzeAll}>
            Reanalisar agora
          </Button>
        </div>
      )}

      {loading && !data && <Loader label="Carregando catálogo" />}
      {error && <ErrorMessage message={error} onRetry={reload} />}

      {data && (
        <div className="space-y-8">
          <SkillSuggestionsCard
            suggestions={data.suggestions}
            categories={data.categories}
            onAdded={(skill, term) => handleCreated(skill, term)}
            onDismissed={handleDismissed}
            onAiDiscovered={handleAiDiscovered}
          />
          <AddSkillForm categories={data.categories} onCreated={(skill) => handleCreated(skill)} />
          <SkillList
            skills={data.skills}
            categories={data.categories}
            onUpdated={handleUpdated}
            onDeleted={handleDeleted}
          />
        </div>
      )}
    </>
  );
}
