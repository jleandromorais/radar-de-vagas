"use client";

import { useMemo, useState } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Chip } from "@/components/Chip";
import { ConfirmDelete } from "@/components/ConfirmDelete";
import { EmptyState } from "@/components/Feedback";
import { Field, Input, Select } from "@/components/Field";
import { IconCheck, IconPencil, IconX } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { deleteSkill, errorMessage, updateSkill, type SkillEntry } from "@/lib/api";
import { plural } from "@/lib/format";

type SkillListProps = {
  skills: SkillEntry[];
  categories: string[];
  onUpdated: (skill: SkillEntry) => void;
  onDeleted: (id: number) => void;
};

export function SkillList({ skills, categories, onUpdated, onDeleted }: SkillListProps) {
  const [query, setQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return skills.filter((skill) => {
      if (categoryFilter !== "all" && skill.category !== categoryFilter) return false;
      if (!q) return true;
      return (
        skill.name.toLowerCase().includes(q) ||
        skill.category.toLowerCase().includes(q) ||
        skill.aliases.some((alias) => alias.toLowerCase().includes(q))
      );
    });
  }, [skills, query, categoryFilter]);

  return (
    <section aria-labelledby="catalogo-habilidades" className="space-y-5">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <h2 id="catalogo-habilidades" className="font-display text-3xl uppercase tracking-wide">
          Catálogo ativo
          <span className="ml-3 font-sans text-sm normal-case tracking-normal text-medium">
            {plural(filtered.length, "habilidade", "habilidades")}
          </span>
        </h2>
        <div className="grid gap-3 sm:grid-cols-[minmax(0,15rem)_minmax(0,13rem)]">
          <Field label="Buscar">
            <Input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Nome ou sinônimo"
            />
          </Field>
          <Field label="Categoria">
            <Select value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
              <option value="all">Todas as categorias</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </Select>
          </Field>
        </div>
      </div>

      {filtered.length === 0 ? (
        <EmptyState title="Nenhuma habilidade encontrada" description="Tente outro termo ou limpe o filtro de categoria." />
      ) : (
        <Card>
          <ul className="divide-y divide-border/70">
            {filtered.map((skill) => (
              <SkillRow
                key={skill.id}
                skill={skill}
                categories={categories}
                onUpdated={onUpdated}
                onDeleted={onDeleted}
              />
            ))}
          </ul>
        </Card>
      )}
    </section>
  );
}

type SkillRowProps = {
  skill: SkillEntry;
  categories: string[];
  onUpdated: (skill: SkillEntry) => void;
  onDeleted: (id: number) => void;
};

function SkillRow({ skill, categories, onUpdated, onDeleted }: SkillRowProps) {
  const toast = useToast();
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [name, setName] = useState(skill.name);
  const [category, setCategory] = useState(skill.category);
  const [aliasesText, setAliasesText] = useState(skill.aliases.join(", "));

  async function handleSave() {
    setSaving(true);
    try {
      const updated = await updateSkill(skill.id, {
        name: name.trim(),
        category,
        aliases: aliasesText
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
      });
      onUpdated(updated);
      setEditing(false);
      toast("success", `"${updated.name}" atualizada.`);
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    await deleteSkill(skill.id);
    onDeleted(skill.id);
    toast("success", `"${skill.name}" removida do catálogo.`);
  }

  if (editing) {
    return (
      <li className="py-4 first:pt-0 last:pb-0">
        <div className="grid gap-3 md:grid-cols-[minmax(0,1fr)_minmax(0,12rem)_minmax(0,1.5fr)_auto] md:items-end">
          <Field label="Nome">
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </Field>
          <Field label="Categoria">
            <Select value={category} onChange={(e) => setCategory(e.target.value)}>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Sinônimos">
            <Input value={aliasesText} onChange={(e) => setAliasesText(e.target.value)} />
          </Field>
          <div className="flex gap-2">
            <Button variant="primary" icon={<IconCheck />} busy={saving} onClick={handleSave}>
              Salvar
            </Button>
            <Button icon={<IconX />} disabled={saving} onClick={() => setEditing(false)}>
              Cancelar
            </Button>
          </div>
        </div>
      </li>
    );
  }

  return (
    <li className="flex flex-col gap-3 py-4 first:pt-0 last:pb-0 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0 space-y-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <p className="font-display text-xl uppercase leading-tight tracking-wide">{skill.name}</p>
          <Chip tone="neutral">{skill.category}</Chip>
          {skill.source !== "seed" && (
            <Chip tone="primary">{skill.source === "ai" ? "Gemini" : "Adicionada"}</Chip>
          )}
        </div>
        <p className="text-xs font-light text-medium">
          Sinônimos: <span className="text-on-main/75">{skill.aliases.join(", ")}</span>
        </p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <Button
          icon={<IconPencil />}
          onClick={() => {
            setName(skill.name);
            setCategory(skill.category);
            setAliasesText(skill.aliases.join(", "));
            setEditing(true);
          }}
        >
          Editar
        </Button>
        <ConfirmDelete question="Remover?" onConfirm={handleDelete} />
      </div>
    </li>
  );
}
