"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/Button";
import { Chip, type ChipTone } from "@/components/Chip";
import { connectLinkedIn, disconnectLinkedIn, errorMessage, type LinkedInStatus } from "@/lib/api";
import type { Resource } from "@/lib/useResource";

const POLL_MS = 3000;

const LOOK: Record<LinkedInStatus["status"], { tone: ChipTone; label: string; hint: string }> = {
  conectado: {
    tone: "match",
    label: "Conta conectada",
    hint: "A busca abre o Chrome com a sua conta, devagar e com poucas vagas por vez.",
  },
  conectando: {
    tone: "warning",
    label: "Aguardando login",
    hint: "Na janela do Chrome que abriu, entre no LinkedIn (pode ser com o Google). Quando o feed aparecer, feche a janela.",
  },
  desconectado: {
    tone: "neutral",
    label: "Sem conta",
    hint: "Sem login o LinkedIn costuma bloquear a busca (erro 429). Conectar usa a sua conta — use com moderação.",
  },
  indisponivel: {
    tone: "neutral",
    label: "Só público",
    hint: "Na versão online a busca usa as páginas públicas do LinkedIn, que às vezes bloqueiam (erro 429). Conectar a sua conta só funciona rodando o JobPilot no seu computador.",
  },
};

/** Estado da conta do LinkedIn usada na busca, com os botões de conectar e desconectar. */
export function LinkedInConnect({ resource }: { resource: Resource<LinkedInStatus> }) {
  const { data, error: loadError, reload } = resource;
  const [actionError, setActionError] = useState<string | null>(null);
  const waiting = data?.status === "conectando";

  useEffect(() => {
    if (!waiting) return;
    const timer = setInterval(reload, POLL_MS);
    return () => clearInterval(timer);
  }, [waiting, reload]);

  async function run(action: () => Promise<unknown>) {
    setActionError(null);
    try {
      await action();
    } catch (err) {
      setActionError(errorMessage(err));
    }
    reload();
  }

  if (!data) return null;
  const look = LOOK[data.status];
  const problem = actionError ?? loadError ?? (data.status === "desconectado" ? data.last_error : null);

  return (
    <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-low-alpha px-4 py-3">
      <Chip tone={look.tone}>{look.label}</Chip>
      <p className="min-w-60 flex-1 text-sm text-medium">{look.hint}</p>
      {data.status === "indisponivel" ? null : data.status === "conectado" ? (
        <Button onClick={() => run(disconnectLinkedIn)}>Desconectar</Button>
      ) : (
        <Button variant="primary" busy={waiting} onClick={() => run(connectLinkedIn)}>
          {waiting ? "Conectando" : "Conectar LinkedIn"}
        </Button>
      )}
      {problem && <p className="w-full text-sm text-score-low">{problem}</p>}
    </div>
  );
}
