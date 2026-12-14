import type { ApplicationStatus, ComponentKey, JobSource, Priority } from "@/lib/api";

export const STATUS_LABELS: Record<ApplicationStatus, string> = {
  enviado: "Enviado",
  em_analise: "Em análise",
  entrevista: "Entrevista",
  oferta: "Oferta",
  recusado: "Recusado",
  sem_resposta: "Sem resposta",
};

export const STATUS_OPTIONS = Object.entries(STATUS_LABELS) as [ApplicationStatus, string][];

export const CHANNELS = [
  "LinkedIn",
  "Vagas.com",
  "Catho",
  "ProgramaThor",
  "Gupy",
  "Indeed",
  "Glassdoor",
  "Site da empresa",
  "E-mail",
  "Indicação",
  "Outro",
] as const;

export const SOURCE_LABELS: Record<JobSource, string> = {
  manual: "Colada",
  url: "Link",
  linkedin: "LinkedIn",
  gupy: "Gupy",
  vagas: "Vagas.com",
  catho: "Catho",
  programathor: "ProgramaThor",
  github: "GitHub Vagas BR",
  remotive: "Remotive",
  remoteok: "RemoteOK",
  arbeitnow: "Arbeitnow",
  wwr: "We Work Remotely",
};

export const COMPONENT_LABELS: Record<ComponentKey, string> = {
  skills: "Habilidades",
  keywords: "Palavras-chave",
  similarity: "Semelhança do texto",
  sections: "Seções do currículo",
  format: "Formato e contato",
};

export const PRIORITY_ORDER: Record<Priority, number> = { alta: 0, média: 1, baixa: 2 };

const dateFormatter = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short" });
const monthFormatter = new Intl.DateTimeFormat("pt-BR", { month: "short", year: "2-digit" });

/** Aceita "AAAA-MM-DD" ou data-hora ISO e devolve "dd/mm/aaaa". */
export function formatDate(value: string): string {
  const [year, month, day] = value.slice(0, 10).split("-").map(Number);
  return dateFormatter.format(new Date(year, month - 1, day));
}

/** "2026-05" -> "mai. de 26" */
export function formatMonth(value: string): string {
  const [year, month] = value.split("-").map(Number);
  return monthFormatter.format(new Date(year, month - 1, 1));
}

export function formatPercent(value: number): string {
  return `${Number.isInteger(value) ? value : value.toFixed(1).replace(".", ",")}%`;
}

export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

export function plural(count: number, singular: string, pluralForm: string): string {
  return `${count.toLocaleString("pt-BR")} ${count === 1 ? singular : pluralForm}`;
}
