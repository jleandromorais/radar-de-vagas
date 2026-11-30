import { Card } from "@/components/Card";
import { Chip, type ChipTone } from "@/components/Chip";
import { Stagger } from "@/components/Reveal";
import type { Priority, Suggestion } from "@/lib/api";
import { plural, PRIORITY_ORDER } from "@/lib/format";

const PRIORITY_TONE: Record<Priority, ChipTone> = {
  alta: "missing",
  média: "warning",
  baixa: "neutral",
};

type SuggestionGroup = { section: string; items: Suggestion[] };

/** Agrupa por seção; dentro e entre grupos, o que é mais urgente vem primeiro. */
function groupBySection(suggestions: Suggestion[]): SuggestionGroup[] {
  const sorted = [...suggestions].sort((a, b) => PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority]);
  const groups = new Map<string, Suggestion[]>();
  for (const suggestion of sorted) {
    groups.set(suggestion.section, [...(groups.get(suggestion.section) ?? []), suggestion]);
  }
  return [...groups].map(([section, items]) => ({ section, items }));
}

export function EditSuggestions({ suggestions }: { suggestions: Suggestion[] }) {
  if (suggestions.length === 0) {
    return (
      <Card title="O que editar">
        <p className="text-sm text-medium">Nada urgente: este currículo já cobre bem a vaga.</p>
      </Card>
    );
  }
  return (
    <Card title="O que editar" aside={plural(suggestions.length, "sugestão", "sugestões")}>
      <Stagger className="space-y-6">
        {groupBySection(suggestions).map((group) => (
          <section key={group.section} className="space-y-3">
            <h3 className="font-display text-xl uppercase tracking-wide text-primary">{group.section}</h3>
            <ul className="space-y-2.5">
              {group.items.map((item) => (
                <li
                  key={item.message}
                  className="flex flex-col gap-2 rounded-lg border-[1.5px] border-border p-3 text-sm leading-relaxed sm:flex-row sm:items-start sm:gap-3"
                >
                  <Chip tone={PRIORITY_TONE[item.priority]}>{item.priority}</Chip>
                  <span className="text-on-main/85">{item.message}</span>
                </li>
              ))}
            </ul>
          </section>
        ))}
      </Stagger>
    </Card>
  );
}
