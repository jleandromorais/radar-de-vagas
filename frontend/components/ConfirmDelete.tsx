"use client";

import { useState } from "react";
import { Button } from "@/components/Button";
import { IconTrash } from "@/components/icons";
import { useToast } from "@/components/Toast";
import { errorMessage } from "@/lib/api";

type ConfirmDeleteProps = {
  /** Pergunta mostrada antes de apagar, ex.: "Apagar este currículo?". */
  question: string;
  label?: string;
  onConfirm: () => Promise<void>;
};

/** Botão "Apagar" que pede confirmação na própria linha, sem janelas do navegador. */
export function ConfirmDelete({ question, label = "Apagar", onConfirm }: ConfirmDeleteProps) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function confirm() {
    setBusy(true);
    try {
      await onConfirm();
    } catch (error) {
      toast("error", errorMessage(error));
      setBusy(false);
      setAsking(false);
    }
  }

  if (!asking) {
    return (
      <Button variant="danger" icon={<IconTrash />} onClick={() => setAsking(true)}>
        {label}
      </Button>
    );
  }

  return (
    <div role="group" aria-label={question} className="flex animate-rise flex-wrap items-center gap-2">
      <span className="text-sm text-on-main/80">{question}</span>
      <Button variant="danger" icon={<IconTrash />} busy={busy} onClick={confirm}>
        Sim, apagar
      </Button>
      <Button onClick={() => setAsking(false)} disabled={busy}>
        Cancelar
      </Button>
    </div>
  );
}
