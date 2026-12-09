"use client";

import { useState } from "react";
import { Button } from "@/components/Button";
import { IconSearch } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { deleteSavedSearch, errorMessage, type SavedSearch } from "@/lib/api";
import type { Resource } from "@/lib/useResource";

type SavedSearchesProps = {
  resource: Resource<SavedSearch[]>;
  busy: boolean;
  onRun: (search: SavedSearch) => void;
  onRunAll: () => void;
  onLoad: (search: SavedSearch) => void;
};

function lastRun(search: SavedSearch): string {
  if (!search.last_run_at) return "nunca rodou";
  return `rodou em ${new Date(search.last_run_at).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}`;
}

/** Buscas que se repetem: rodar uma, rodar todas, carregar no formulário ou apagar. */
export function SavedSearches({ resource, busy, onRun, onRunAll, onLoad }: SavedSearchesProps) {
  const { data: searches, reload } = resource;
  const [removing, setRemoving] = useState<number | null>(null);
  const toast = useToast();

  async function remove(search: SavedSearch) {
    setRemoving(search.id);
    try {
      await deleteSavedSearch(search.id);
      reload();
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setRemoving(null);
    }
  }

  if (!searches?.length) return null;

  return (
    <div className="space-y-3 rounded-lg border-[1.5px] border-primary/30 bg-primary/5 p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-medium">Minhas buscas</p>
          <p className="text-xs font-light text-medium">Rode todas de uma vez: só aparecem as vagas que você ainda não descartou.</p>
        </div>
        <Button variant="primary" icon={<IconSearch />} busy={busy} onClick={onRunAll}>
          {busy ? "Rodando" : `Rodar todas (${searches.length})`}
        </Button>
      </div>
      <ul className="flex flex-wrap gap-2">
        {searches.map((search) => (
          <li
            key={search.id}
            className="inline-flex items-center overflow-hidden rounded-full border-[1.5px] border-border bg-low-alpha text-xs"
          >
            <button
              type="button"
              disabled={busy}
              onClick={() => onLoad(search)}
              title={`Carregar no formulário · ${lastRun(search)}`}
              className="py-1.5 pl-3.5 pr-2 font-medium text-on-main transition-colors hover:text-primary disabled:opacity-40"
            >
              {search.name}
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => onRun(search)}
              aria-label={`Rodar a busca ${search.name}`}
              title="Rodar esta busca"
              className="border-l border-border px-2 py-1.5 text-primary transition-colors hover:bg-primary/15 disabled:opacity-40"
            >
              ▶
            </button>
            <button
              type="button"
              disabled={busy || removing === search.id}
              onClick={() => remove(search)}
              aria-label={`Apagar a busca ${search.name}`}
              title="Apagar esta busca"
              className="border-l border-border px-2 py-1.5 text-medium transition-colors hover:bg-score-low/15 hover:text-score-low disabled:opacity-40"
            >
              ×
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
