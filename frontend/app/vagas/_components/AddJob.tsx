"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/Button";
import { Field, Input, Select, Textarea } from "@/components/Field";
import { ErrorMessage } from "@/components/Feedback";
import { IconPlus, IconSearch } from "@/components/icons";
import { RadarLoader } from "@/components/RadarLoader";
import { Tabs } from "@/components/Tabs";
import { useToast } from "@/components/Toast";
import {
  ApiError,
  createManualJob,
  createSavedSearch,
  errorMessage,
  importJobFromUrl,
  listSavedSearches,
  runAllSavedSearches,
  runSavedSearch,
  searchJobs,
  getLinkedInStatus,
  type JobDetail,
  type JobSearchInput,
  type JobSearchPeriod,
  type JobSearchResult,
  type SavedSearch,
  type SearchSource,
  type WorkMode,
} from "@/lib/api";
import { SOURCE_LABELS } from "@/lib/format";
import { useResource } from "@/lib/useResource";
import { LinkedInConnect } from "./LinkedInConnect";
import { SavedSearches } from "./SavedSearches";

type Mode = "search" | "link" | "colar";

const MAX_MULTI_SITE = 100;
const MAX_LINKEDIN_LOGGED = 30; // limite por busca quando só o LinkedIn logado está selecionado

const SOURCE_OPTIONS: { id: SearchSource; label: string; tag: string }[] = [
  { id: "gupy", label: "Gupy", tag: "BR · mais vagas" },
  { id: "vagas", label: "Vagas.com", tag: "BR" },
  { id: "catho", label: "Catho", tag: "BR" },
  { id: "programathor", label: "ProgramaThor", tag: "Tech BR" },
  { id: "github", label: "GitHub Vagas BR", tag: "Tech BR" },
  { id: "remotive", label: "Remotive", tag: "Remoto" },
  { id: "remoteok", label: "RemoteOK", tag: "Remoto" },
  { id: "arbeitnow", label: "Arbeitnow", tag: "Remoto" },
  { id: "wwr", label: "We Work Remotely", tag: "Remoto" },
  { id: "linkedin", label: "LinkedIn", tag: "Conta / Público" },
];

const DEFAULT_SOURCES: SearchSource[] = [
  "gupy",
  "vagas",
  "catho",
  "programathor",
  "github",
  "remotive",
  "remoteok",
  "arbeitnow",
  "wwr",
];

const WORK_MODES: { id: WorkMode; label: string }[] = [
  { id: "todos", label: "Remoto + presencial" },
  { id: "presencial", label: "Só presencial" },
  { id: "remoto", label: "Só remoto" },
];

const PASTE_TIP = "Dica: abra a vaga no navegador, copie a descrição e use a aba “Colar descrição”.";

type ManualPrefill = { title?: string; url?: string; description?: string };

function readBookmarkletPrefill(): ManualPrefill | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  if (params.get("tab") !== "colar") return null;
  const title = params.get("title") ?? "";
  const url = params.get("url") ?? "";
  const description = params.get("desc") ?? "";
  return { title, url, description };
}

export function AddJob({ onAdded }: { onAdded: (result: JobSearchResult) => void }) {
  const [prefill] = useState<ManualPrefill | null>(() => readBookmarkletPrefill());
  const [mode, setMode] = useState<Mode>(() => (prefill ? "colar" : "search"));

  useEffect(() => {
    if (prefill) {
      window.history.replaceState({}, "", "/vagas");
    }
  }, [prefill]);

  return (
    <Tabs<Mode>
      label="Como adicionar vagas"
      active={mode}
      onChange={setMode}
      items={[
        { key: "search", label: "Buscar em portais", content: <SearchForm onAdded={onAdded} /> },
        { key: "link", label: "Importar link", content: <ImportForm /> },
        { key: "colar", label: "Colar descrição", content: <ManualForm prefill={prefill} /> },
      ]}
    />
  );
}

/** Mensagem de erro; quando o LinkedIn bloqueia ou falha, sugere colar a descrição. */
function JobError({ error }: { error: unknown }) {
  const blocked = error instanceof ApiError && (error.status === 429 || error.status === 502);
  return <ErrorMessage message={errorMessage(error)}>{blocked && PASTE_TIP}</ErrorMessage>;
}

function SearchForm({ onAdded }: { onAdded: (result: JobSearchResult) => void }) {
  const [term, setTerm] = useState("");
  const [location, setLocation] = useState("Brasil");
  const [period, setPeriod] = useState<JobSearchPeriod>("30d");
  const [workMode, setWorkMode] = useState<WorkMode>("todos");
  const [limit, setLimit] = useState(30);
  const [sources, setSources] = useState<SearchSource[]>(DEFAULT_SOURCES);
  const [exclude, setExclude] = useState("");
  const [lastResult, setLastResult] = useState<JobSearchResult | null>(null);
  const linkedin = useResource(getLinkedInStatus);
  const saved = useResource(listSavedSearches);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const toast = useToast();
  const usesLinkedIn = sources.includes("linkedin");
  const onlyLinkedIn = sources.length === 1 && usesLinkedIn;
  const connected = linkedin.data?.status === "conectado";
  const maxLimit = onlyLinkedIn && connected ? MAX_LINKEDIN_LOGGED : MAX_MULTI_SITE;

  function toggleSource(id: SearchSource) {
    setSources((current) => {
      if (current.includes(id)) {
        return current.length > 1 ? current.filter((item) => item !== id) : current;
      }
      return [...current, id];
    });
  }

  function selectAllSources() {
    setSources(SOURCE_OPTIONS.map((option) => option.id));
  }

  function currentInput(): JobSearchInput {
    return {
      term: term.trim(),
      location: location.trim(),
      period,
      work_mode: workMode,
      limit: Math.min(limit, maxLimit),
      sources,
      exclude: exclude.trim() ? [exclude] : [],
    };
  }

  function loadSearch(search: SavedSearch) {
    setTerm(search.term);
    setLocation(search.location);
    setPeriod(search.period);
    setWorkMode(search.work_mode);
    setLimit(search.limit);
    setSources(search.sources);
    setExclude(search.exclude.join(", "));
  }

  /** Roda uma busca (formulário, busca salva ou todas) e mostra o resultado. */
  async function run(search: () => Promise<JobSearchResult>) {
    setBusy(true);
    setError(null);
    setLastResult(null);
    try {
      const result = await search();
      setLastResult(result);
      if (result.found > 0) {
        toast("success", `${result.created} vagas novas · ${result.already_saved} já vistas.`);
      }
      onAdded(result);
      saved.reload();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    run(() => searchJobs(currentInput()));
  }

  async function saveSearch() {
    if (term.trim().length < 2) {
      toast("error", "Preencha o cargo ou termo antes de salvar a busca.");
      return;
    }
    setSaving(true);
    try {
      const created = await createSavedSearch(currentInput());
      toast("success", `Busca “${created.name}” salva.`);
      saved.reload();
    } catch (err) {
      toast("error", errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <SavedSearches
        resource={saved}
        busy={busy}
        onLoad={loadSearch}
        onRun={(search) => run(() => runSavedSearch(search.id))}
        onRunAll={() => run(async () => (await runAllSavedSearches()).result)}
      />
      <div className="space-y-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold uppercase tracking-widest text-medium">Portais de busca</span>
          <button
            type="button"
            disabled={busy}
            onClick={selectAllSources}
            className="text-xs font-medium text-primary transition-opacity hover:opacity-80 disabled:opacity-40"
          >
            Selecionar todos
          </button>
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Portais de busca">
          {SOURCE_OPTIONS.map((option) => {
            const active = sources.includes(option.id);
            return (
              <button
                key={option.id}
                type="button"
                disabled={busy}
                aria-pressed={active}
                onClick={() => toggleSource(option.id)}
                className={`inline-flex items-center gap-2 rounded-full border-[1.5px] px-3.5 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-primary bg-primary/15 text-on-main"
                    : "border-border bg-low-alpha text-medium hover:border-primary/50 hover:text-on-main"
                }`}
              >
                <span>{option.label}</span>
                <span className="text-[10px] uppercase tracking-wider opacity-70">{option.tag}</span>
              </button>
            );
          })}
        </div>
        <p className="text-xs font-light text-medium">
          Indeed e Glassdoor exigem verificação humana (Cloudflare); para vagas de lá, use a aba “Colar descrição”.
        </p>
      </div>
      {usesLinkedIn && <LinkedInConnect resource={linkedin} />}
      <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
        <Field label="Cargo ou termo" required className="sm:col-span-2 lg:col-span-2">
          <Input required minLength={2} value={term} onChange={(e) => setTerm(e.target.value)} placeholder="Analista de dados" />
        </Field>
        <Field label="Local" className="lg:col-span-2">
          <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="São Paulo" />
        </Field>
        <Field label="Publicadas em">
          <Select value={period} onChange={(e) => setPeriod(e.target.value as JobSearchPeriod)}>
            <option value="24h">Últimas 24 horas</option>
            <option value="7d">Últimos 7 dias</option>
            <option value="30d">Últimos 30 dias</option>
          </Select>
        </Field>
        <Field label="Quantidade">
          <Input
            type="number"
            min={1}
            max={maxLimit}
            value={limit}
            onChange={(e) => setLimit(Math.min(maxLimit, Math.max(1, Number(e.target.value) || 1)))}
          />
        </Field>
        <Field
          label="Excluir do título"
          hint="Separe por vírgula. A vaga com qualquer uma dessas palavras no título é ignorada."
          className="sm:col-span-2 lg:col-span-6"
        >
          <Input value={exclude} onChange={(e) => setExclude(e.target.value)} placeholder="sênior, pleno, java, php" />
        </Field>
      </fieldset>
      <div className="flex flex-wrap items-center gap-4">
        <div className="flex flex-wrap items-center gap-2" role="radiogroup" aria-label="Modalidade">
          <span className="mr-1 text-xs font-semibold uppercase tracking-widest text-medium">Modalidade</span>
          {WORK_MODES.map((option) => {
            const active = workMode === option.id;
            return (
              <button
                key={option.id}
                type="button"
                role="radio"
                aria-checked={active}
                disabled={busy}
                onClick={() => setWorkMode(option.id)}
                className={`rounded-full border-[1.5px] px-3.5 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-primary bg-primary/15 text-on-main"
                    : "border-border bg-low-alpha text-medium hover:border-primary/50 hover:text-on-main"
                }`}
              >
                {option.label}
              </button>
            );
          })}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="submit" variant="primary" icon={<IconSearch />} busy={busy}>
            {busy ? "Buscando" : "Buscar vagas"}
          </Button>
          <Button icon={<IconPlus />} busy={saving} disabled={busy} onClick={saveSearch}>
            Salvar busca
          </Button>
        </div>
      </div>
      {busy && (
        <RadarLoader
          label="Buscando nos portais selecionados"
          hint={
            usesLinkedIn && connected
              ? "Consultando os portais e o Chrome logado no LinkedIn. Pode levar até 1–2 minutos — não feche a janela."
              : "Lendo as vagas nos portais selecionados e comparando com seus currículos…"
          }
        />
      )}
      {lastResult && (
        <div
          role="status"
          className={`space-y-2 rounded-lg border-[1.5px] p-3.5 text-xs ${
            lastResult.found > 0
              ? "border-primary/40 bg-primary/5 text-on-main/90"
              : "border-score-mid/40 bg-score-mid/5 text-on-main/85"
          }`}
        >
          <p className="font-semibold">
            {lastResult.found > 0
              ? `Última busca: ${lastResult.found} encontradas (${lastResult.created} novas, ${lastResult.already_saved} já vistas).`
              : "Nenhuma vaga encontrada com esses filtros."}
          </p>
          {lastResult.skipped > 0 && (
            <p className="text-medium">
              {lastResult.skipped} ignoradas: já descartadas por você, repetidas entre portais ou com palavra excluída.
            </p>
          )}
          {lastResult.by_source && Object.keys(lastResult.by_source).length > 0 && (
            <p className="text-medium">
              Por portal:{" "}
              {Object.entries(lastResult.by_source)
                .map(([key, count]) => `${SOURCE_LABELS[key as SearchSource] ?? key}: ${count}`)
                .join(" · ")}
            </p>
          )}
          {lastResult.found === 0 && (
            <p className="text-medium">
              Dica: em cidades específicas o volume dos últimos 7 dias nos portais abertos pode ser baixo — tente mudar
              “Publicadas em” para <strong>Últimos 30 dias</strong>, ativar o portal <strong>LinkedIn</strong> ou
              escolher a modalidade <strong>Remoto + presencial</strong>.
            </p>
          )}
          {lastResult.warnings && lastResult.warnings.length > 0 && (
            <ul className="list-disc space-y-0.5 pl-4 text-score-mid">
              {lastResult.warnings.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ul>
          )}
        </div>
      )}
      {error !== null && <JobError error={error} />}
    </form>
  );
}

/** Envio que cria uma vaga e abre a análise dela. */
function useCreateJob() {
  const router = useRouter();
  const toast = useToast();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function create(save: () => Promise<JobDetail>) {
    setBusy(true);
    setError(null);
    try {
      const detail = await save();
      toast("success", `Vaga "${detail.job.title}" salva e analisada.`);
      router.push(`/vagas/${detail.job.id}`);
    } catch (err) {
      setError(err);
      setBusy(false);
    }
  }

  return { busy, error, create };
}

function ImportForm() {
  const [url, setUrl] = useState("");
  const { busy, error, create } = useCreateJob();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create(() => importJobFromUrl(url.trim()));
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <Field label="Link da vaga (LinkedIn, Vagas.com, Catho, ProgramaThor, Gupy…)" required>
        <Input
          type="url"
          required
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://www.vagas.com.br/vagas/... ou https://www.linkedin.com/jobs/view/..."
        />
      </Field>
      <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy}>
        {busy ? "Importando" : "Importar vaga"}
      </Button>
      {error !== null && <JobError error={error} />}
    </form>
  );
}

function buildBookmarklet(origin: string): string {
  const script =
    `(()=>{const r=document.querySelector('main,article,[role="main"]')||document.body;` +
    `const t=(document.querySelector('h1')?.innerText||document.title||'').trim().slice(0,140);` +
    `const d=(r?.innerText||'').replace(/\\s+\\n/g,'\\n').trim().slice(0,3500);` +
    `const q=new URLSearchParams({tab:'colar',title:t,url:location.href,desc:d});` +
    `window.open('${origin}/vagas?'+q.toString(),'_blank');})();`;
  return `javascript:${encodeURIComponent(script)}`;
}

function ChromeBookmarklet() {
  const toast = useToast();
  const linkRef = useRef<HTMLAnchorElement>(null);

  useEffect(() => {
    if (linkRef.current) {
      linkRef.current.setAttribute("href", buildBookmarklet(window.location.origin));
    }
  }, []);

  async function copyCode() {
    try {
      await navigator.clipboard.writeText(buildBookmarklet(window.location.origin));
      toast("success", "Código do bookmarklet copiado! Crie um favorito no Chrome e cole no campo URL.");
    } catch {
      toast("error", "Não foi possível copiar automaticamente.");
    }
  }

  return (
    <div className="space-y-2.5 rounded-xl border-[1.5px] border-border bg-low-alpha p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-0.5">
          <p className="text-xs font-semibold uppercase tracking-widest text-primary">
            Atalho 1 clique para Chrome (Indeed, Glassdoor, Workday…)
          </p>
          <p className="text-xs font-light text-medium">
            Arraste o botão ao lado para a barra de favoritos. Ao clicar nele em qualquer site de vaga, ele já abre esta
            aba preenchida.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            ref={linkRef}
            href="#bookmarklet"
            onClick={(e) => {
              e.preventDefault();
              toast("success", "Arraste este botão para a barra de favoritos do Chrome.");
            }}
            className="inline-flex h-9 cursor-grab items-center gap-1.5 rounded-lg border-[1.5px] border-primary/60 bg-primary/15 px-3 text-xs font-semibold text-on-main transition hover:bg-primary/25"
          >
            + Enviar para JobPilot
          </a>
          <Button type="button" onClick={copyCode}>
            Copiar código
          </Button>
        </div>
      </div>
    </div>
  );
}

function ManualForm({ prefill }: { prefill: ManualPrefill | null }) {
  const [title, setTitle] = useState(prefill?.title ?? "");
  const [company, setCompany] = useState("");
  const [location, setLocation] = useState("");
  const [url, setUrl] = useState(prefill?.url ?? "");
  const [description, setDescription] = useState(prefill?.description ?? "");
  const { busy, error, create } = useCreateJob();

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    create(() =>
      createManualJob({
        title: title.trim(),
        description,
        company: company.trim() || undefined,
        location: location.trim() || undefined,
        url: url.trim() || undefined,
      }),
    );
  }

  return (
    <div className="space-y-5">
      <ChromeBookmarklet />
      <form onSubmit={handleSubmit} className="space-y-5">
        <fieldset disabled={busy} className="grid gap-4 sm:grid-cols-2">
          <Field label="Cargo" required>
            <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Analista de BI" />
          </Field>
          <Field label="Empresa">
            <Input value={company} onChange={(e) => setCompany(e.target.value)} />
          </Field>
          <Field label="Local">
            <Input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Remoto" />
          </Field>
          <Field label="Link (opcional)">
            <Input type="url" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://..." />
          </Field>
          <Field label="Descrição da vaga" required className="sm:col-span-2">
            <Textarea
              required
              rows={10}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Cole aqui a descrição completa: responsabilidades, requisitos, diferenciais…"
            />
          </Field>
        </fieldset>
        <Button type="submit" variant="primary" icon={<IconPlus />} busy={busy}>
          {busy ? "Analisando" : "Salvar e analisar"}
        </Button>
        {error !== null && <JobError error={error} />}
      </form>
    </div>
  );
}
