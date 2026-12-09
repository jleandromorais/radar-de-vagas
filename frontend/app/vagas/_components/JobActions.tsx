"use client";

import { useState } from "react";
import { Button, buttonClass } from "@/components/Button";
import { useToast } from "@/components/Toast";
import { createApplication, dismissJob, errorMessage, type JobListItem } from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";

type Action = "apply" | "dismiss";

/** Ações rápidas do card: abrir a vaga no portal, registrar a candidatura ou descartar. */
export function JobActions({ job, onChanged }: { job: JobListItem; onChanged: () => void }) {
  const [busy, setBusy] = useState<Action | null>(null);
  const toast = useToast();

  async function act(action: Action) {
    setBusy(action);
    try {
      if (action === "apply") {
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
