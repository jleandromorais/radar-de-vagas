"use client";

import { useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Field, Input, Textarea } from "@/components/Field";
import { IconPlus } from "@/components/icons";
import { Tabs } from "@/components/Tabs";
import { useToast } from "@/components/Toast";
import { createResumeFromText, errorMessage, uploadResume } from "@/lib/api";

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const MIN_TEXT_LENGTH = 50;

type Mode = "arquivo" | "texto";

export function AddResume({ onCreated }: { onCreated: () => void }) {
  const [mode, setMode] = useState<Mode>("arquivo");
  return (
    <Tabs<Mode>
      label="Como adicionar o currículo"
      active={mode}
      onChange={setMode}
      items={[
        { key: "arquivo", label: "Enviar arquivo", content: <FileForm onCreated={onCreated} /> },
        { key: "texto", label: "Colar texto", content: <TextForm onCreated={onCreated} /> },
      ]}
    />
  );
}

/** Estado comum aos dois formulários: envio em andamento + aviso de sucesso/erro. */
function useSubmit(onCreated: () => void) {
  const [busy, setBusy] = useState(false);
  const toast = useToast();

  async function submit(save: () => Promise<{ name: string }>): Promise<boolean> {
    setBusy(true);
    try {
      const resume = await save();
      toast("success", `Currículo "${resume.name}" salvo e comparado com as vagas.`);
      onCreated();
      return true;
    } catch (error) {
      toast("error", errorMessage(error));
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { busy, submit };
}

function FileForm({ onCreated }: { onCreated: () => void }) {
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [inputKey, setInputKey] = useState(0);
  const { busy, submit } = useSubmit(onCreated);
  const tooBig = file !== null && file.size > MAX_FILE_BYTES;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file || tooBig) return;
    if (await submit(() => uploadResume(file, name.trim()))) {
      setName("");
      setFile(null);
      setInputKey((key) => key + 1);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <Field label="Nome da versão" hint="Ex.: Dados — foco em BI. Se ficar vazio, usamos o nome do arquivo.">
        <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Currículo de dados" />
      </Field>
      <Field label="Arquivo" required hint="PDF, DOCX ou TXT, até 5 MB.">
        <input
          key={inputKey}
          type="file"
          required
          accept=".pdf,.docx,.txt"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          className="w-full text-sm text-medium file:mr-3 file:h-8 file:cursor-pointer file:rounded-md file:border-[1.5px] file:border-border file:bg-low-alpha file:px-3 file:font-display file:text-base file:uppercase file:tracking-wider file:text-on-main hover:file:border-on-main focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-on-main"
        />
      </Field>
      {tooBig && <p role="alert" className="text-sm text-score-low">O arquivo passa de 5 MB.</p>}
      <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy} disabled={!file || tooBig}>
        {busy ? "Lendo arquivo" : "Enviar currículo"}
      </Button>
    </form>
  );
}

function TextForm({ onCreated }: { onCreated: () => void }) {
  const [name, setName] = useState("");
  const [text, setText] = useState("");
  const { busy, submit } = useSubmit(onCreated);
  const tooShort = text.trim().length < MIN_TEXT_LENGTH;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (tooShort) return;
    if (await submit(() => createResumeFromText(name.trim(), text))) {
      setName("");
      setText("");
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <Field label="Nome da versão" required>
        <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Currículo geral" />
      </Field>
      <Field label="Texto do currículo" required hint={`Pelo menos ${MIN_TEXT_LENGTH} caracteres.`}>
        <Textarea
          required
          rows={10}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Cole aqui o conteúdo completo do currículo…"
        />
      </Field>
      <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy} disabled={tooShort}>
        Salvar currículo
      </Button>
    </form>
  );
}
