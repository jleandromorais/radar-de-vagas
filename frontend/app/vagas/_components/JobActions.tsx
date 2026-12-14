"use client";

import { useState } from "react";
import { Button, buttonClass } from "@/components/Button";
import { IconStar } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { createApplication, dismissJob, errorMessage, toggleFavoriteJob, type JobListItem } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";

type Action = "apply" | "dismiss" | "favorite";

/** Ações rápidas do card: favoritar, abrir a vaga no portal, registrar a candidatura ou descartar. */
export function JobActions({ job, onChanged }: { job: JobListItem; onChanged: () => void }) {
  const [busy, setBusy] = useState<Action | null>(null);
  const toast = useToast();

  async function act(action: Action) {
    setBusy(action);
    try {
      if (action === "favorite") {
        const updated = await toggleFavoriteJob(job.id);
        toast("success", updated.favorite ? `“${job.title}” salva nos favoritos.` : `“${job.title}” removida dos favoritos.`);
      } else if (action === "apply") {
        await createApplication({ job_id: job.id, channel: SOURCE_LABELS[job.source] ?? "Outro" });
        toast("success", `Candidatura em “${job.title}” registrada.`);
      } else {
        await dismissJob(job.id);
        toast("success", `“${job.title}” descartada: não volta nas próximas buscas.`);
      }
      onChanged();
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setBusy(null);
    }
  }

  return (
    <>
      <Button
        icon={<IconStar filled={job.favorite} className={job.favorite ? "size-4 text-primary" : "size-4"} />}
        busy={busy === "favorite"}
        disabled={busy !== null}
        onClick={() => act("favorite")}
        aria-pressed={job.favorite}
      >
        {job.favorite ? "Favorita" : "Favoritar"}
      </Button>
      {job.url && (
        <a href={job.url} target="_blank" rel="noopener noreferrer" className={buttonClass("default", "pt-0.5")}>
          Abrir vaga ↗
        </a>
      )}
      {!job.applied && (
        <Button variant="primary" busy={busy === "apply"} disabled={busy !== null} onClick={() => act("apply")}>
          Candidatei
        </Button>
      )}
      <Button variant="danger" busy={busy === "dismiss"} disabled={busy !== null} onClick={() => act("dismiss")}>
        Descartar
      </Button>
    </>
  );
}
