"use client";

import { useState } from "react";
import { Button } from "@/components/Button";
import { ConfirmDelete } from "@/components/ConfirmDelete";
import { ErrorMessage } from "@/components/Feedback";
import { IconEye, IconX } from "@/components/icons";
import { Spinner } from "@/components/Loader";
import { useToast } from "@/components/Toast";
import { deleteResume, errorMessage, getResume, type ResumeRead } from "@/lib/api";
import { formatDate, plural } from "@/lib/format";

type ResumeItemProps = {
  resume: ResumeRead;
  onDeleted: () => void;
};

export function ResumeItem({ resume, onDeleted }: ResumeItemProps) {
  const [expanded, setExpanded] = useState(false);
  const toast = useToast();

  async function handleDelete() {
    await deleteResume(resume.id);
    toast("success", `Currículo "${resume.name}" apagado.`);
    onDeleted();
  }

  return (
    <article className="space-y-4 rounded-xl border-[1.5px] border-border bg-low-alpha p-5 backdrop-blur-sm transition-colors hover:border-on-main/25">
      <header className="space-y-1">
        <h3 className="font-display text-2xl uppercase leading-tight tracking-wide">{resume.name}</h3>
        <p className="text-xs text-medium">
          {[resume.filename, plural(resume.word_count, "palavra", "palavras"), `enviado em ${formatDate(resume.created_at)}`]
            .filter(Boolean)
            .join(" · ")}
        </p>
      </header>
      {!expanded && (
        <p className="line-clamp-3 text-sm font-light leading-relaxed text-on-main/70">{resume.preview}</p>
      )}
      <FullText resumeId={resume.id} open={expanded} onToggle={() => setExpanded((v) => !v)} />
      <ConfirmDelete question="Apagar este currículo e suas análises?" onConfirm={handleDelete} />
    </article>
  );
}

/** Botão que busca e mostra o texto completo só quando pedido. */
function FullText({
  resumeId,
  open,
  onToggle,
}: {
  resumeId: number;
  open: boolean;
  onToggle: () => void;
}) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function toggle() {
    const opening = !open;
    onToggle();
    if (!opening || text !== null) return;
    setError(null);
    try {
      setText((await getResume(resumeId)).text);
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <div className="space-y-3">
      <Button icon={open ? <IconX /> : <IconEye />} onClick={toggle} aria-expanded={open}>
        {open ? "Esconder texto" : "Ver texto completo"}
      </Button>
      {open && (
        <div className="animate-rise">
          {error && <ErrorMessage message={error} />}
          {!error && text === null && (
            <p role="status" className="flex items-center gap-2 text-sm text-medium">
              <Spinner /> Buscando o texto…
            </p>
          )}
          {text !== null && (
            <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-lg border-[1.5px] border-border bg-main/60 p-4 font-sans text-sm font-light leading-relaxed text-on-main/85">
              {text}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
