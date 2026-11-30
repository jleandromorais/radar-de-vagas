"use client";

import Link from "next/link";
import { useState } from "react";
import { Button } from "@/components/Button";
import { ConfirmDelete } from "@/components/ConfirmDelete";
import { CONTROL_CLASS, Textarea } from "@/components/Field";
import { IconCheck, IconExternal, IconPencil } from "@/components/icons";
import { staggerIndex } from "@/components/Reveal";
import { ScoreBadge } from "@/components/ScoreBadge";
import { useToast } from "@/components/Toast";
import {
  deleteApplication,
  errorMessage,
  updateApplication,
  type ApplicationRead,
  type ApplicationStatus,
  type ApplicationUpdate,
} from "@/lib/api";
import { formatDate, STATUS_OPTIONS } from "@/lib/format";

type ApplicationsTableProps = {
  rows: ApplicationRead[];
  onUpdated: (row: ApplicationRead) => void;
  onDeleted: (id: number) => void;
};

const HEADERS = ["Vaga", "Currículo", "Envio", "Nota", "Status", "Notas", ""];

export function ApplicationsTable({ rows, onUpdated, onDeleted }: ApplicationsTableProps) {
  return (
    <div className="overflow-x-auto rounded-xl border-[1.5px] border-border bg-low-alpha backdrop-blur-sm">
      <table className="w-full min-w-[60rem] text-left text-sm">
        <thead className="text-xs uppercase tracking-widest text-medium">
          <tr>
            {HEADERS.map((header, index) => (
              <th key={index} scope="col" className="px-4 py-3 font-semibold">
                {header || <span className="sr-only">Ações</span>}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <ApplicationRow key={row.id} row={row} index={index} onUpdated={onUpdated} onDeleted={onDeleted} />
          ))}
        </tbody>
      </table>
    </div>
  );
}

type ApplicationRowProps = {
  row: ApplicationRead;
  index: number;
  onUpdated: (row: ApplicationRead) => void;
  onDeleted: (id: number) => void;
};

function ApplicationRow({ row, index, onUpdated, onDeleted }: ApplicationRowProps) {
  const [saving, setSaving] = useState(false);
  const toast = useToast();

  async function save(changes: ApplicationUpdate, success: string): Promise<boolean> {
    setSaving(true);
    try {
      onUpdated(await updateApplication(row.id, changes));
      toast("success", success);
      return true;
    } catch (error) {
      toast("error", errorMessage(error));
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function remove() {
    await deleteApplication(row.id);
    toast("success", `Candidatura para ${row.company} apagada.`);
    onDeleted(row.id);
  }

  return (
    <tr
      style={staggerIndex(Math.min(index, 12))}
      className="animate-rise border-t border-border/70 align-top transition-colors hover:bg-low-alpha"
    >
      <td className="px-4 py-4">
        <p className="font-display text-lg uppercase leading-tight tracking-wide">{row.role}</p>
        <p className="text-on-main/70">{row.company}</p>
        <div className="mt-1 flex flex-wrap gap-3 text-xs">
          {row.job_id && (
            <Link href={`/vagas/${row.job_id}`} className="text-primary underline-offset-4 hover:underline">
              Ver análise
            </Link>
          )}
          {row.url && (
            <a href={row.url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-medium hover:text-on-main">
              Anúncio <IconExternal className="size-3" />
            </a>
          )}
        </div>
      </td>
      <td className="px-4 py-4 text-on-main/80">{row.resume_name ?? "—"}</td>
      <td className="whitespace-nowrap px-4 py-4">
        <p>{formatDate(row.applied_at)}</p>
        <p className="text-xs text-medium">{row.channel}</p>
      </td>
      <td className="px-4 py-4">
        <ScoreBadge score={row.score} />
      </td>
      <td className="whitespace-nowrap px-4 py-4">
        <select
          aria-label={`Status da candidatura para ${row.company}`}
          value={row.status}
          disabled={saving}
          onChange={(e) =>
            save({ status: e.target.value as ApplicationStatus }, `Status de ${row.company} atualizado.`)
          }
          className={`${CONTROL_CLASS} h-9 w-44 min-w-44 bg-main`}
        >
          {STATUS_OPTIONS.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </td>
      <td className="w-72 px-4 py-4">
        <NotesCell notes={row.notes} company={row.company} saving={saving} onSave={save} />
      </td>
      <td className="px-4 py-4">
        <ConfirmDelete question="Apagar?" onConfirm={remove} />
      </td>
    </tr>
  );
}

type NotesCellProps = {
  notes: string | null;
  company: string;
  saving: boolean;
  onSave: (changes: ApplicationUpdate, success: string) => Promise<boolean>;
};

function NotesCell({ notes, company, saving, onSave }: NotesCellProps) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(notes ?? "");

  async function handleSave() {
    if (await onSave({ notes: draft.trim() || null }, `Notas de ${company} salvas.`)) setEditing(false);
  }

  if (!editing) {
    return (
      <div className="space-y-2">
        <p className="line-clamp-3 whitespace-pre-line text-on-main/75">
          {notes || <span className="text-medium">Sem notas</span>}
        </p>
        <Button
          icon={<IconPencil />}
          onClick={() => {
            setDraft(notes ?? "");
            setEditing(true);
          }}
        >
          Editar
        </Button>
      </div>
    );
  }

  return (
    <div className="animate-rise space-y-2">
      <Textarea
        aria-label={`Notas da candidatura para ${company}`}
        rows={3}
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        className="min-h-20"
      />
      <div className="flex gap-2">
        <Button variant="primary" icon={<IconCheck />} busy={saving} onClick={handleSave}>
          Salvar
        </Button>
        <Button onClick={() => setEditing(false)} disabled={saving}>
          Cancelar
        </Button>
      </div>
    </div>
  );
}
