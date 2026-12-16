"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Card } from "@/components/Card";
import { ErrorMessage } from "@/components/Feedback";
import { Field, Input } from "@/components/Field";
import { IconCheck } from "@/components/icons";
import { PageHeader } from "@/components/PageHeader";
import { saveAccessKey } from "@/lib/access";
import { checkAccessKey, errorMessage } from "@/lib/api";

/** Só aceita voltar para uma página deste site (evita redirecionar para fora). */
function nextPath(): string {
  const next = new URLSearchParams(window.location.search).get("next") ?? "/";
  return next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

export default function LoginPage() {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (await checkAccessKey(password)) {
        saveAccessKey(password);
        window.location.assign(nextPath());
        return;
      }
      setError("Senha incorreta.");
    } catch (err) {
      setError(errorMessage(err));
    }
    setBusy(false);
  }

  return (
    <>
      <PageHeader eyebrow="Acesso" title={["Entrar no", "JobPilot"]} />
      <Card className="max-w-md">
        <form onSubmit={submit} className="flex flex-col gap-4">
          <Field label="Senha de acesso" hint="Fica salva só neste navegador.">
            <Input
              type="password"
              autoComplete="current-password"
              autoFocus
              required
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </Field>
          {error && <ErrorMessage message={error} />}
          <Button type="submit" variant="primary" icon={<IconCheck />} busy={busy}>
            Entrar
          </Button>
        </form>
      </Card>
    </>
  );
}
