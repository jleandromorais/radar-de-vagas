# Plano de Evolução — JobPilot (Hoje e Amanhã)

Plano prático dividido em **2 dias** para:
1. **Hoje:** puxar muito mais vagas, acelerar a busca e limpar ruído na triagem.
2. **Amanhã:** elevar a experiência do produto com Antes × Depois no currículo IA, assistente de candidatura, Kanban e radar automático.

> **Base atual (09/12/2026):** multi-portais (Gupy, Vagas.com, Catho, ProgramaThor, Remotive, RemoteOK, LinkedIn), buscas salvas, motor ATS com catálogo dinâmico em `/habilidades`, revisão e PDF adaptado com Gemini, painel e controle de candidaturas.

---

## Hoje (09/12) — Mais vagas, busca rápida e triagem limpa

Foco em **volume e velocidade**: deixar o radar trazendo muito mais vagas reais sem duplicatas e sem travar a tela.

### 1. Busca em paralelo + mais páginas por portal *(~45 min)*
- **Onde mexer:** `backend/app/routers/jobs.py` e `backend/app/services/job_sources.py`
- **O que fazer:**
  - Trocar o loop sequencial dos portais em `POST /jobs/search` por execução paralela com `ThreadPoolExecutor` (mantendo o LinkedIn isolado quando logado no Playwright).
  - Aumentar a paginação nos portais abertos (Gupy, Vagas.com, Catho, ProgramaThor) para trazer mais resultados dentro do mesmo tempo de resposta.
- **Resultado esperado:** busca **4× a 5× mais rápida** e muito mais vagas por pesquisa.

### 2. Novas fontes abertas sem bloqueio Cloudflare *(~1h30)*
- **Onde mexer:** `backend/app/services/job_sources.py`, `backend/app/models.py`, `frontend/lib/api.ts`, `frontend/app/vagas/_components/AddJob.tsx`
- **O que fazer:**
  - **GitHub Vagas BR** (API pública oficial do GitHub): buscar issues abertas em repositórios como `backend-br/vagas`, `frontendbr/vagas`, `datascience-br/vagas`, `react-brasil/vagas` (excelente qualidade, zero bloqueio, muitas com salário).
  - **Himalayas / Arbeitnow / We Work Remotely (RSS/JSON públicos):** reforçar o volume de vagas remotas.
- **Resultado esperado:** mais 2–3 fontes estáveis integradas aos mesmos filtros e buscas salvas.

### 3. Deduplicação inteligente (além da URL) *(~30 min)*
- **Onde mexer:** `backend/app/routers/jobs.py` e `backend/app/services/job_sources.py`
- **O que fazer:**
  - Além de checar `Job.url`, normalizar `(empresa + título)` para detectar a mesma vaga publicada ao mesmo tempo na Gupy, LinkedIn e Vagas.com.
  - Quando encontrar duplicata, manter a versão com descrição mais completa em vez de criar dois cards iguais.
- **Resultado esperado:** lista de vagas mais limpa e menos trabalho repetido.

### 4. Triagem rápida na tela `/vagas` *(~45 min)*
- **Onde mexer:** `backend/app/models.py`, `backend/app/routers/jobs.py`, `frontend/app/vagas/page.tsx`, `frontend/components/JobCard.tsx`
- **O que fazer:**
  - Adicionar flags simples na vaga (`favorite: bool`, `dismissed: bool`) com rota `PATCH /jobs/{id}`.
  - Filtros rápidos na tela `/vagas`: **"Só não candidatadas"**, **"Favoritas"** e opção de **Ocultar** vagas irrelevantes (sem apagar do banco, para não voltarem na próxima busca).
- **Resultado esperado:** você bate o olho só no que realmente importa.

### 5. Bookmarklet de 1 clique no Chrome *(~30 min)*
- **Onde mexer:** `frontend/app/vagas/_components/AddJob.tsx` (bloco "Atalho para Chrome")
- **O que fazer:**
  - Gerar um botão arrastável para a barra de favoritos do Chrome que lê título + descrição da aba aberta (Indeed, Glassdoor, Workday ou qualquer site com Cloudflare) e envia direto para o JobPilot.
- **Resultado esperado:** importar vagas de qualquer site bloqueado em 1 clique, sem copiar e colar.

---

## Amanhã (10/12) — Produto nível "top" (IA, conversão e automação)

Foco em **aumentar sua taxa de entrevista** e deixar o app com cara de produto pronto para portfólio.

### 1. Antes × Depois no currículo adaptado + exportação `.docx` *(~2h)*
- **Onde mexer:** `backend/app/services/resume_tailor.py`, `backend/app/services/resume_docx.py` *(novo)*, `backend/app/routers/jobs.py`, `frontend/app/vagas/[id]/_components/AiReviewSection.tsx`
- **O que fazer:**
  - Nova rota `POST /jobs/{id}/tailor-preview`: gera o JSON adaptado pelo Gemini e **recalcula a nota ATS** em cima do texto adaptado, devolvendo **Nota Antes × Nota Depois** (ex.: `64% → 86%`) e as seções editáveis.
  - Permitir editar resumo/bullets na tela antes de baixar.
  - Adicionar botão **"Baixar em DOCX"** (usando `python-docx`, que já está no `requirements.txt`) além do PDF, e opção **"Salvar como nova versão de currículo"**.
- **Resultado esperado:** prova numérica de que o currículo melhorou + arquivo editável pronto para enviar.

### 2. Assistente de candidatura na tela da vaga *(~1h)*
- **Onde mexer:** `backend/app/services/ai_review.py` (ou `application_assistant.py`), `backend/app/routers/jobs.py`, `frontend/app/vagas/[id]/_components/AiReviewSection.tsx`
- **O que fazer:**
  - Botão **"Gerar mensagem para recrutador"** (texto curto e natural para enviar no LinkedIn/e-mail com 1 clique para copiar).
  - Campo opcional para colar perguntas da Gupy/formulário e gerar rascunho de resposta baseado apenas no seu currículo real.
- **Resultado esperado:** economiza 10–15 minutos em cada candidatura importante.

### 3. Kanban + alertas de follow-up em `/candidaturas` *(~1h30)*
- **Onde mexer:** `frontend/app/candidaturas/page.tsx`, `frontend/app/candidaturas/_components/ApplicationsKanban.tsx` *(novo)*
- **O que fazer:**
  - Alternador **Tabela | Kanban** agrupando por status (*Enviado → Em análise → Entrevista → Oferta*).
  - Badge visual **"Follow-up sugerido"** em candidaturas que estão em `enviado` ou `em_analise` há mais de 7 dias sem atualização.
- **Resultado esperado:** visão clara do funil e menos candidaturas esquecidas.

### 4. Radar diário automático das buscas salvas *(~1h)*
- **Onde mexer:** `backend/app/services/saved_searches.py` (ou scheduler em `main.py` via lifespan), `frontend/app/page.tsx`
- **O que fazer:**
  - Rodar automaticamente as buscas salvas uma vez por dia (ou na primeira abertura do dia) em background.
  - Exibir no Painel um destaque **"Novas vagas de hoje com alta compatibilidade (≥ 75%)"**.
- **Resultado esperado:** você abre o JobPilot e as melhores vagas do dia já estão ranqueadas esperando.

---

## Critério de pronto (ao final de cada bloco)

```bash
# Back-end
cd backend && .venv\Scripts\python -m pytest -q && .venv\Scripts\python -m ruff check app tests

# Front-end
cd frontend && npm run lint && npm run build
```

## Resumo rápido da prioridade

| Dia | Entregas principais | Ganho |
|---|---|---|
| **Hoje (09/12)** | Busca paralela + GitHub Vagas BR + deduplicação + favoritar/ocultar + bookmarklet | Muito mais vagas, mais rápido e sem repetição |
| **Amanhã (10/12)** | Antes × Depois com nova nota ATS + DOCX + mensagem recrutador + Kanban + radar diário | Mais entrevistas e produto nível portfólio |
