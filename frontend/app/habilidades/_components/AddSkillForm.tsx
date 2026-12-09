"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { Field, Input, Select } from "@/components/Field";
import { IconPlus } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { createSkill, errorMessage, type SkillEntry } from "@/lib/api";

type AddSkillFormProps = {
  categories: string[];
  onCreated: (skill: SkillEntry) => void;
};

export function AddSkillForm({ categories, onCreated }: AddSkillFormProps) {
  const toast = useToast();
  const [name, setName] = useState("");
  const [category, setCategory] = useState(categories[0] ?? "Dados e BI");
  const [aliasesText, setAliasesText] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return;
    setSaving(true);
    try {
      const aliases = aliasesText
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean);
      const created = await createSkill({
        name: trimmed,
        category,
        aliases,
        source: "manual",
      });
      onCreated(created);
      setName("");
      setAliasesText("");
      toast("success", `"${created.name}" adicionada ao catálogo.`);
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Adicionar habilidade manualmente">
      <form onSubmit={handleSubmit} className="grid gap-4 md:grid-cols-[minmax(0,1fr)_minmax(0,14rem)_minmax(0,1.4fr)_auto] md:items-end">
        <Field label="Nome">
          <Input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Ex.: Power Apps, n8n, Prisma"
          />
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
        <Field label="Sinônimos (separados por vírgula)">
          <Input
            value={aliasesText}
            onChange={(e) => setAliasesText(e.target.value)}
            placeholder="Ex.: power apps, powerapps"
          />
        </Field>
        <Button type="submit" variant="primary" icon={<IconPlus />} busy={saving}>
          Adicionar
        </Button>
      </form>
    </Card>
  );
}
