"use client";

import { useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { ErrorMessage } from "@/components/Feedback";
import { Select } from "@/components/Field";
import { IconPlus, IconSparkle, IconX } from "@/components/icons";
import { useToast } from "@/components/Toast";
import {
  createSkill,
  discoverSkillsWithAi,
  dismissSkillTerm,
  errorMessage,
  type SkillEntry,
  type SkillSuggestion,
} from "@/lib/api";
import { plural } from "@/lib/format";

type SkillSuggestionsCardProps = {
  suggestions: SkillSuggestion[];
  categories: string[];
  onAdded: (skill: SkillEntry, term: string) => void;
  onDismissed: (term: string) => void;
  onAiDiscovered: (items: SkillSuggestion[]) => void;
};

export function SkillSuggestionsCard({
  suggestions,
  categories,
  onAdded,
  onDismissed,
  onAiDiscovered,
}: SkillSuggestionsCardProps) {
  const toast = useToast();
  const [discovering, setDiscovering] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [busyTerm, setBusyTerm] = useState<string | null>(null);
  const [chosenCategory, setChosenCategory] = useState<Record<string, string>>({});

  async function handleDiscoverAi() {
    setDiscovering(true);
    setAiError(null);
    try {
      const items = await discoverSkillsWithAi();
      onAiDiscovered(items);
      if (items.length === 0) {
        toast("success", "Nenhuma habilidade nova encontrada pelo Gemini nas vagas atuais.");
      } else {
        toast("success", `Gemini encontrou ${plural(items.length, "habilidade nova", "habilidades novas")}.`);
      }
    } catch (err) {
      setAiError(errorMessage(err));
    } finally {
      setDiscovering(false);
    }
  }

  async function handleApprove(item: SkillSuggestion) {
    setBusyTerm(item.term);
    try {
      const category = chosenCategory[item.term] ?? item.category;
      const created = await createSkill({
        name: item.suggested_name,
        category,
        aliases: item.aliases,
        source: item.source === "ai" ? "ai" : "discovered",
      });
      onAdded(created, item.term);
      toast("success", `"${created.name}" adicionada ao catálogo.`);
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setBusyTerm(null);
    }
  }

  async function handleDismiss(item: SkillSuggestion) {
    setBusyTerm(item.term);
    try {
      await dismissSkillTerm(item.term);
      onDismissed(item.term);
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setBusyTerm(null);
    }
  }

  return (
    <Card
      title="Descobertas das suas vagas"
      tone="glow"
      aside={
        <Button variant="primary" icon={<IconSparkle />} busy={discovering} onClick={handleDiscoverAi}>
          {discovering ? "Analisando vagas" : "Descobrir com Gemini"}
        </Button>
      }
    >
      <div className="space-y-4">
        <p className="text-sm font-light text-medium">
          Termos frequentes nas vagas salvas que ainda não estão no dicionário de habilidades. Aprove com 1 clique para
          melhorar o ATS ou ignore o que não for habilidade.
        </p>

        {aiError && <ErrorMessage message={aiError} onRetry={handleDiscoverAi} />}

        {suggestions.length === 0 ? (
          <p className="text-sm text-medium">
            Nenhuma sugestão pendente. Adicione novas vagas ou clique em{" "}
            <strong className="font-semibold text-on-main">Descobrir com Gemini</strong>.
          </p>
        ) : (
          <ul className="grid gap-3 md:grid-cols-2">
            {suggestions.map((item) => {
              const busy = busyTerm === item.term;
              const category = chosenCategory[item.term] ?? item.category;
              return (
                <li
                  key={`${item.source}-${item.term}`}
                  className="flex flex-col justify-between gap-3 rounded-xl border-[1.5px] border-border bg-low-alpha p-4"
                >
                  <div className="space-y-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="font-display text-xl uppercase leading-tight tracking-wide">
                        {item.suggested_name}
                      </p>
                      <div className="flex items-center gap-1.5">
                        {item.source === "ai" && <Chip tone="primary">Gemini</Chip>}
                        <Chip tone="neutral">{plural(item.jobs_count, "vaga", "vagas")}</Chip>
                      </div>
                    </div>
                    {item.aliases.length > 1 && (
                      <p className="text-xs text-medium">Sinônimos: {item.aliases.join(", ")}</p>
                    )}
                    {item.sample_jobs.length > 0 && (
                      <p className="line-clamp-1 text-xs font-light text-on-main/65" title={item.sample_jobs.join(" · ")}>
                        Ex.: {item.sample_jobs.join(" · ")}
                      </p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <Select
                      aria-label={`Categoria para ${item.suggested_name}`}
                      value={category}
                      disabled={busy}
                      onChange={(e) =>
                        setChosenCategory((prev) => ({ ...prev, [item.term]: e.target.value }))
                      }
                      className="h-9 flex-1 min-w-36 bg-main text-xs"
                    >
                      {categories.map((cat) => (
                        <option key={cat} value={cat}>
                          {cat}
                        </option>
                      ))}
                    </Select>
                    <Button
                      variant="primary"
                      icon={<IconPlus />}
                      busy={busy}
                      onClick={() => handleApprove(item)}
                    >
                      Adicionar
                    </Button>
                    <Button
                      icon={<IconX />}
                      disabled={busy}
                      onClick={() => handleDismiss(item)}
                      aria-label={`Ignorar ${item.suggested_name}`}
                      title="Ignorar sugestão"
                    >
                      Ignorar
                    </Button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </Card>
  );
}
