# Plano — Automação Currículo

Sistema que **procura vagas no LinkedIn**, mede a **compatibilidade** de cada vaga com os seus currículos (ATS próprio), diz **qual currículo enviar** e **o que editar**, faz uma **revisão crítica com IA** e **controla as candidaturas** que você já enviou.

---

## 1. Quem faz o quê

| Agente | Papel | Pasta |
|---|---|---|
| **seach** | Líder do back-end — Python + FastAPI, ATS, LinkedIn, IA, banco, testes | `backend/` |
| **leandro-front** | Front-end — Next.js (App Router) + TypeScript + Tailwind | `frontend/` |
| **leandr0-acrh** | Arquitetura — reorganização em Clean Code sem mudar o comportamento (ver seção 10) | `backend/` → depois `frontend/` |

Regra de convivência: o **seach** define o contrato da API (rotas e campos). O **leandro-front** só consome a API por `frontend/lib/api.ts`. Mudou um campo no back → o seach avisa o que mudar no front.

---

## 2. Funcionalidades

### 2.1 Currículos
- Enviar várias versões do currículo (PDF, DOCX ou texto colado), cada uma com um nome (ex.: "Dev Python", "Analista BI").
- O sistema extrai o texto e guarda no banco.
- Listar, ver o texto extraído e apagar versões.

### 2.2 Vagas
- **Buscar no LinkedIn** por cargo + cidade + período (24h, 7 dias, 30 dias) + remoto.
- **Importar por URL** de uma vaga do LinkedIn.
- **Colar a descrição** manualmente (para vagas de qualquer site: Gupy, Indeed, site da empresa...).
- Cada vaga nova é analisada automaticamente contra **todos** os currículos.

### 2.3 Análise de compatibilidade (ATS próprio)
Para cada par vaga × currículo:
- **% de compatibilidade** (0–100) e um veredito:
  - ≥ 80 → Excelente, pode enviar
  - 65–79 → Bom, faça pequenos ajustes
  - 50–64 → Médio, adapte antes de enviar
  - < 50 → Baixo, vaga pouco aderente
- **Qual currículo enviar**: o de maior nota para a vaga.
- **Habilidades encontradas** e **habilidades que faltam**.
- **Palavras-chave da vaga** presentes e ausentes.
- **O que editar, por seção** (Resumo, Experiência, Habilidades, Formação, Contato, Idiomas), com prioridade alta / média / baixa.

### 2.4 Revisão com IA (julgamento do currículo) — ⏸️ PAUSADA
> **Status (30/11/2026):** pausada a pedido do usuário. Ele está avaliando usar o **Gemini (Google)** em vez da Claude API. Nada de IA deve ser implementado até essa decisão.
> **Requisito para quando voltar:** o provedor de IA deve ser **trocável** — um "motor" atrás de uma interface única (ex.: `services/ai_review.py` com `GeminiReviewer` / `ClaudeReviewer`), escolhido por variável de ambiente. A rota, o formato da resposta e a tela não mudam ao trocar de provedor. Sem chave configurada, o resto do sistema funciona normalmente.

Botão "Julgar meu currículo para esta vaga" (opcional, precisa de chave do provedor escolhido):
- Nota geral e veredito com justificativa.
- Pontos fortes e pontos fracos frente à vaga.
- Seções para editar com **exemplo reescrito**.
- Resumo profissional reescrito para a vaga.
- Regra fixa: a IA **não inventa experiência** — só reorganiza e destaca o que já está no currículo e aponta lacunas como lacunas.

### 2.5 Controle de candidaturas
Registrar cada envio com:
- Empresa, cargo, link da vaga, **qual currículo foi usado**, data do envio, canal (LinkedIn, Gupy, e-mail, indicação...), % de compatibilidade no momento, notas.
- **Status**: enviado → em análise → entrevista → oferta / recusado / sem resposta.
- Criar a partir da tela da vaga (já preenchido) ou manualmente.
- Editar status e notas na tabela.

### 2.6 Dashboard
- Total de currículos enviados.
- Envios por status, por currículo usado, por mês e por canal.
- Taxa de resposta (entrevista + oferta + recusado ÷ total) e taxa de entrevista.
- Nota média de compatibilidade das candidaturas.
- Melhores vagas ainda **não** candidatadas (maior %).

---

## 3. Motor ATS — como a nota é calculada

Bibliotecas: **scikit-learn** (TF-IDF + similaridade de cosseno — a mesma técnica de projetos open-source como o Resume-Matcher) e **RapidFuzz** (casamento aproximado de termos, ex.: "Node.js" × "nodejs", "Power BI" × "PowerBI").

| Componente | Peso | O que mede |
|---|---|---|
| Habilidades | 40% | % das habilidades pedidas na vaga (dicionário de skills com sinônimos) que aparecem no currículo |
| Palavras-chave | 20% | % dos termos mais repetidos da vaga presentes no currículo |
| Similaridade de texto | 20% | TF-IDF + cosseno entre vaga e currículo |
| Seções | 10% | Currículo tem Resumo, Experiência, Formação, Habilidades, Idiomas |
| Formato | 10% | E-mail, telefone, LinkedIn, tamanho (250–1000 palavras), resultados com números (%, R$, x) |

- Se a vaga não citar nenhuma habilidade do dicionário, o peso de Habilidades vai para Palavras-chave.
- Anos de experiência pedidos ("3+ anos") viram um alerta, não entram na nota.
- O texto é normalizado (minúsculas, sem acento) antes de comparar.
- O dicionário de habilidades (`backend/app/services/skills.py`) cobre dados/BI, back-end, front-end, nuvem, ferramentas, metodologias, idiomas e soft skills — e pode ser ampliado.

---

## 4. Back-end (seach)

### 4.1 Stack
FastAPI · Uvicorn · SQLModel + SQLite (`backend/data/app.db`) · pypdf · python-docx · scikit-learn · RapidFuzz · requests + BeautifulSoup · anthropic (Claude API) · pytest.

### 4.2 Estrutura
```
backend/
  app/
    main.py            # FastAPI, CORS, routers
    database.py        # engine SQLite, get_session
    models.py          # tabelas e schemas
    routers/
      resumes.py
      jobs.py
      applications.py
      dashboard.py
    services/
      parser.py        # PDF/DOCX -> texto
      skills.py        # dicionário de skills + stopwords pt/en
      ats.py           # motor de pontuação e sugestões
      linkedin.py      # busca e leitura de vagas
      ai_review.py     # revisão com Claude
  tests/
    test_ats.py
    test_api.py
  requirements.txt
  .env.example
```

### 4.3 Tabelas
- **Resume**: id, nome, arquivo, texto, criado_em
- **Job**: id, título, empresa, local, url, descrição, origem (linkedin/url/manual), data de publicação, melhor_currículo, melhor_nota, criado_em
- **Analysis**: id, vaga, currículo, nota, detalhes (JSON), revisão IA (JSON), criado_em
- **Application**: id, empresa, cargo, url, vaga, currículo, data de envio, status, canal, nota, notas, atualizado_em

### 4.4 Rotas
| Método | Rota | Faz |
|---|---|---|
| POST | `/resumes` | Envia arquivo de currículo |
| POST | `/resumes/text` | Cria currículo a partir de texto colado |
| GET | `/resumes` · `/resumes/{id}` | Lista / detalha |
| DELETE | `/resumes/{id}` | Apaga |
| POST | `/jobs/search` | Busca no LinkedIn, salva e analisa |
| POST | `/jobs/import-url` | Importa vaga por URL do LinkedIn |
| POST | `/jobs/manual` | Cria vaga com descrição colada |
| GET | `/jobs` · `/jobs/{id}` | Lista (com melhor %) / detalha com as análises |
| POST | `/jobs/{id}/analyze` | Recalcula contra todos os currículos |
| POST | `/jobs/{id}/ai-review?resume_id=` | Revisão com IA |
| DELETE | `/jobs/{id}` | Apaga |
| GET/POST | `/applications` | Lista / registra candidatura |
| PATCH/DELETE | `/applications/{id}` | Atualiza status/notas / apaga |
| GET | `/dashboard` | Números do painel |

Documentação automática em `http://localhost:8000/docs`.

---

## 5. Front-end (leandro-front)

Next.js (App Router) + TypeScript + Tailwind v4, sem biblioteca de componentes pesada.

| Tela | Rota | Conteúdo |
|---|---|---|
| Dashboard | `/` | Cartões de números + barras por status, currículo, mês e canal + melhores vagas não candidatadas |
| Currículos | `/curriculos` | Upload / colar texto, lista de versões, ver texto |
| Vagas | `/vagas` | Busca LinkedIn, importar URL, colar descrição; lista com % e currículo recomendado |
| Análise da vaga | `/vagas/[id]` | % por currículo, qual enviar, habilidades faltando, o que editar por seção, revisão com IA, "Registrar candidatura" |
| Candidaturas | `/candidaturas` | Tabela filtrável, troca de status, formulário de novo envio |

Cores da nota: verde ≥ 75 · amarelo ≥ 55 · vermelho abaixo.

### Andamento da fase 4 (atualizado em 30/11/2026)

**Situação:** ✅ concluída. Lint, checagem de tipos e build passando; as 5 telas testadas com o back-end num banco temporário. Os ajustes feitos pelo Antigravity (11 arquivos) foram mantidos sem alteração.

**Pendências que sobraram:**
- [ ] Ver no navegador: visual, animações, celular e modo de movimento reduzido (nenhum teste visual real foi feito ainda)
- [ ] *(seach)* Incluir `applied`/`application_id` no `GET /jobs/{id}` para a tela da vaga já mostrar "Candidatura registrada" (hoje só descobre pelo erro 409)
- [ ] Gravar o GIF de demonstração para o README
- Obs.: o build baixa as fontes do Google Fonts, então precisa de internet.

<details><summary>Histórico da fase 4</summary>

O leandro-front parou no meio por limite de uso e foi retomado depois que o Antigravity ajustou o front.

**Já escrito** (arquivos existem; falta verificar se funcionam):
- [x] Telas: Painel (`app/page.tsx`), Currículos, Vagas, Análise da vaga (`vagas/[id]`), Candidaturas
- [x] `lib/api.ts` com os tipos da API + utilitários (`format`, `score`)
- [x] Componentes: Nav, Button, Card, Chip, Tabs, Field, Toast, Loader, ConfirmDelete, JobCard, Stat, PageHeader, ícones
- [x] Animações: transição de página (`app/template.tsx`), números contando (`useCountUp`), entrada ao aparecer na tela (`useInView` + `Reveal`), anel de nota (`ScoreRing`), barras (`ScoreBar`, `Meter`), radar na busca do LinkedIn (`RadarLoader`), cabeçalho que muda ao rolar (`useScrolled`), toasts
- [x] Tema no `globals.css` (cores e animações em Tailwind)

**Falta:**
- [ ] `npm run lint` e `npm run build` passando
- [ ] Teste com o back-end ligado (banco temporário): todas as telas abrindo e chamando a API
- [ ] Revisar o código gerado (o agente parou antes da revisão final)
- [ ] Limpar sobras do modelo do Next (SVGs em `public/`, README padrão) e criar `.env.local.example`
- [ ] Ver no navegador: visual, animações e celular
- [ ] Botão "Julgar com IA" fica desativado ("em breve") até a fase 5

</details>

---

## 6. LinkedIn — como e com que cuidado

- Usa as páginas públicas "jobs-guest" do LinkedIn (as mesmas que aparecem sem login), com `requests` + `BeautifulSoup`. **Não pede login, senha nem cookie.**
- Pausa de 1–2 s entre requisições, limite de ~25 vagas por busca, tratamento do erro 429 (muitas requisições).
- **Risco:** raspagem automática vai contra os termos de uso do LinkedIn e o HTML pode mudar sem aviso. Por isso existem também "importar por URL" e "colar descrição", que sempre funcionam.
- O sistema **não envia candidaturas sozinho** — ele recomenda; o envio é seu, e você registra no controle.

### 6.1 Busca com a conta logada (07/12/2026)
Como a rede do usuário recebe 429 sem login, foi criada a opção **"Conectar LinkedIn"** na aba de busca. O usuário **aceitou o risco** de o LinkedIn restringir a conta, por ser automação.
- Usa o **Chrome instalado** via Playwright (`backend/app/services/linkedin_browser.py`), com perfil próprio em `backend/data/linkedin_profile/` (fora do git).
- O **login é feito num Chrome comum** (sem automação), porque o Google bloqueia "Continuar com o Google" em navegador controlado. O usuário entra (com Google ou e-mail) e **fecha a janela**; o sistema confere o cookie `li_at` no perfil salvo. O sistema nunca vê nem guarda a senha. Só as buscas usam o Chrome controlado pelo Playwright.
- Proteções: no máximo **15 vagas por busca**, pausa aleatória de 2,5–5 s entre vagas, uma busca por vez, janela visível (`LINKEDIN_HEADLESS=true` esconde).
- Sem conta conectada, tudo funciona como antes (páginas públicas). Sessão expirada → erro 401 pedindo para conectar de novo.
- Rotas: `GET /linkedin/status`, `POST /linkedin/connect`, `DELETE /linkedin/session`.
- Os seletores do HTML logado podem mudar sem aviso; se a busca começar a vir vazia, ajustar `parse_job_ids` / `parse_logged_posting`.

---

## 7. Fases de entrega

1. ✅ **Back-end base** — banco, currículos (upload/parse), vagas manuais, ATS, testes. *(seach)* — concluída em 30/11/2026, 11 testes passando.
2. ✅ **LinkedIn** — busca e importação por URL. *(seach)* — concluída em 30/11/2026, 26 testes + lint (ruff) passando. Atenção: no teste real, o LinkedIn respondeu 429 (bloqueio por excesso de pedidos) a partir da rede usada.
3. ✅ **Candidaturas + dashboard** — rotas e números. *(seach)* — concluída em 30/11/2026, 41 testes + lint passando. Extra: o painel mostra as habilidades que mais faltam nos seus currículos considerando todas as vagas salvas.
4. ✅ **Front-end** — as 5 telas ligadas à API. *(leandro-front)* — concluída em 30/11/2026 (lint, tipos e build passando; testado com o back-end em banco temporário). Tailwind obrigatório; visual inspirado na página de referência "Aikah — About" (tema escuro, violeta `#9777ee`, azul-marinho `#0b1c2f`, Bebas Neue + Nunito) usando **só o estilo**, sem imagens/textos/fontes do site; animações pedidas pelo usuário (transição de página, números contando, entrada escalonada, anel de nota, microinterações, toasts), respeitando `prefers-reduced-motion`.
5. ⏸️ **Revisão com IA** — rota + botão na tela da vaga. *(seach + leandro-front)* — **pausada**: decidir entre Gemini e Claude API; implementar com provedor trocável (ver 2.4).
6. **Polimento** — ampliar dicionário de skills, ajustar pesos com vagas reais, README de uso.
7. 📝 **Arquitetura Clean Code** — reorganizar o back-end em camadas sem quebrar nada; depois o front. *(leandr0-acrh)* — plano escrito em 01/12/2026 (seção 10), aguardando aprovação.

---

## 8. Como vai rodar

```bash
# back-end
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
copy .env.example .env        # opcional: colocar ANTHROPIC_API_KEY
.venv\Scripts\uvicorn app.main:app --reload     # http://localhost:8000/docs

# front-end
cd frontend
npm install
npm run dev                   # http://localhost:3000
```

---

## 9. Decisões

### Tomadas
- **Código limpo** é requisito: funções pequenas, sem código morto, `ruff` (back) e ESLint (front) passando.
- **Git:** o próprio usuário cria o repositório remoto e faz os commits. A pasta da referência "Aikah — About" está no `.gitignore` (conteúdo de terceiros).
- **LinkedIn:** no teste real a rede do usuário recebeu HTTP 429; colar descrição e importar link são o caminho principal.
- **README de portfólio** criado na raiz (falta GIF de demonstração e dados do autor).

### Em aberto
- **Revisão com IA:** Gemini ou Claude API? (fase 5 pausada até decidir)
- **Área de atuação:** o dicionário de skills deve priorizar qual área (Dados/BI, Dev Python, Front-end...)? Hoje cobre todas igualmente.
- **Busca automática agendada:** rodar a busca sozinho todo dia de manhã e mostrar as vagas novas com maior %? (fase extra)
- **Demo online** para o portfólio (front na Vercel, back no Render/Railway, com dados de exemplo e busca no LinkedIn desligada).

---

## 10. Refatoração Clean Code — back-end (leandr0-acrh)

> **Status (01/12/2026):** 📝 plano escrito, nada alterado no código ainda. Começa pelo back-end; o front-end ganha um plano próprio depois que o back terminar.

### 10.1 Objetivo
Deixar o back-end organizado em **camadas com responsabilidade única**, fácil de ler, testar e crescer (ex.: plugar a revisão com IA da fase 5), **sem mudar nada que o front-end ou o banco enxergam**.

### 10.2 O que está bagunçado hoje (diagnóstico)
| # | Problema | Onde |
|---|---|---|
| 1 | **Regra de negócio dentro das rotas**: bloqueio de candidatura duplicada (409), "soltar" candidaturas ao apagar vaga/currículo, laço de busca do LinkedIn, validação de tamanho mínimo | `routers/jobs.py`, `routers/resumes.py`, `routers/applications.py` |
| 2 | **Lógica do "melhor currículo" repetida 3 vezes** (com pequenas diferenças) | `services/matching.py` (`analyze_job`, `analyze_resume_against_all_jobs`, `recompute_best`) |
| 3 | **`models.py` mistura tudo**: tabelas do banco, entradas/saídas da API e números do painel (211 linhas) | `models.py` |
| 4 | **`ats.py` faz cinco coisas** (texto, extração, nota, experiência, sugestões) em 390 linhas; a mesma regex aparece em `contains_term` e `_count_term`; `rank_resumes` só é usado em teste | `services/ats.py` |
| 5 | **"Não encontrado → 404" escrito à mão** várias vezes, e serviços/auxiliares levantam `HTTPException` (o serviço fica preso ao FastAPI) | rotas |
| 6 | **Configuração espalhada**: `os.getenv` em `main.py` e `database.py`; `load_dotenv()` antes dos imports (precisa de `# noqa: E402`); `database.py` cria pasta ao ser importado | `main.py`, `database.py` |
| 7 | **Números mágicos e estilo misturado**: `50` caracteres em três lugares; códigos HTTP ora `422`, ora `status.HTTP_422_...` | rotas, `parser.py` |
| 8 | **Status da candidatura como texto solto** (`"enviado"`, `"entrevista"`) espalhado entre modelo e painel | `models.py`, `services/dashboard.py` |
| 9 | Seção 4.2 deste plano está desatualizada (cita `ai_review.py`, que não existe, e não cita `matching.py`, `queries.py`, `dashboard.py`) | `PLANO.md` |

### 10.3 Arquitetura alvo
Regra de dependência — **as setas só apontam para dentro**:

```
api (rotas FastAPI)  →  services (casos de uso)  →  repositories (banco)  /  domain (regras puras)  /  integrations (LinkedIn, arquivos)
```
- `domain` não importa FastAPI, SQLModel nem `requests` — só Python + scikit-learn/RapidFuzz. É a parte mais fácil de testar.
- `services` não conhecem HTTP: levantam **erros de domínio** (`NotFound`, `Conflict`, `InvalidInput`, `ExternalServiceError`, `RateLimited`), e a camada `api` traduz para o mesmo código HTTP e a mesma mensagem de hoje.
- `api` só faz: receber → chamar o serviço → devolver o schema.

```
backend/app/
  main.py                    # create_app(): CORS, routers, tratadores de erro, lifespan
  core/
    config.py                # Settings únicas (DATABASE_URL, FRONTEND_ORIGIN, limites) lidas do .env
    database.py              # engine, init_db (cria a pasta data/ aqui), get_session
    errors.py                # NotFound, Conflict, InvalidInput, ExternalServiceError, RateLimited
  domain/
    application_status.py    # status da candidatura + grupos (respondeu, entrevistou)
    ats/
      catalog.py             # dicionário de skills + stopwords (hoje services/skills.py)
      text.py                # normalize, squash, contains/count term (uma regex só)
      extraction.py          # find_skills, extract_keywords, keyword_in_resume, similaridade
      experience.py          # anos pedidos x anos no currículo
      formatting.py          # contato, tamanho, resultados com números
      scoring.py             # pesos, nota final, veredito
      suggestions.py         # o que editar por seção
      analyzer.py            # analyze() — orquestra as peças; mesma saída de hoje
  models/                    # SÓ tabelas (Resume, Job, Analysis, Application) — mesmos nomes de tabela
  schemas/                   # SÓ entrada/saída da API: resume.py, job.py, application.py, dashboard.py
  repositories/              # consultas ao banco: resume_repo, job_repo, analysis_repo, application_repo
  services/                  # casos de uso
    matching_service.py      # analisar vaga x currículos + recalcular "melhor currículo" (1 função só)
    resume_service.py        # criar por arquivo/texto, apagar (mantendo histórico de candidaturas)
    job_service.py           # manual, importar URL, buscar LinkedIn, reanalisar, apagar
    application_service.py   # criar (da vaga ou manual), listar com filtros, atualizar, apagar
    dashboard_service.py     # números do painel
  integrations/
    linkedin/                # urls.py, parsing.py (HTML), client.py (rede), schemas.py (LinkedInJob)
    documents.py             # PDF/DOCX/TXT → texto (hoje services/parser.py)
  api/
    deps.py                  # get_session, get_linkedin_client, construção dos serviços
    error_handlers.py        # erro de domínio → HTTP (mesmo status, mesmo {"detail": "..."})
    routes/                  # resumes.py, jobs.py, applications.py, dashboard.py, health.py
```
> Sem exagero: nada de interfaces abstratas para tudo. Interface (`Protocol`) só onde há troca real — o cliente do LinkedIn (já trocado nos testes) e, na fase 5, o revisor de IA (Gemini/Claude).

### 10.4 Regras para não quebrar nada
1. **Contrato da API congelado**: mesmas rotas, mesmos campos, mesmos códigos HTTP e mesmas mensagens de erro. O front não muda uma linha.
2. **Banco congelado**: mesmas tabelas e colunas (os nomes das classes `Resume`, `Job`, `Analysis`, `Application` ficam iguais). Nenhuma migração; o `app.db` atual continua funcionando.
3. **Nota do ATS idêntica**: o mesmo par vaga × currículo tem que dar exatamente a mesma saída antes e depois.
4. **Uma etapa por vez**, e cada etapa termina com: `pytest` verde + `ruff` limpo + testes de contrato verdes. Só então a próxima.
5. **Testes não mudam o que verificam** — só os `import` mudam quando um arquivo muda de lugar.
6. **Sem dependência nova** no `requirements.txt`.
7. **Commits são do usuário** — ao fim de cada etapa eu aviso o que mudou e sugiro a mensagem de commit.

### 10.5 Etapas
| Etapa | O que faz | Risco | Pronto quando |
|---|---|---|---|
| **0. Rede de segurança** | Rodar e anotar a linha de base (41 testes + ruff). Criar **testes de contrato**: (a) foto do `openapi.json` comparada a cada execução; (b) foto da saída completa de `analyze()` para 3 pares vaga × currículo; (c) testes que faltam: apagar currículo recalcula o melhor da vaga, apagar vaga mantém candidaturas, candidatura duplicada → 409, upload de arquivo grande → 413 | nenhum | testes novos verdes com o código **atual** |
| **1. Configuração** | `core/config.py` com todas as variáveis e limites (`MIN_TEXT_LENGTH = 50`, `MAX_FILE_BYTES`…); `database.py` vai para `core/` e cria a pasta só no `init_db`; some o `# noqa: E402` | baixo | etapa 0 verde |
| **2. Modelos × schemas** | Quebrar `models.py` em `models/` (tabelas) e `schemas/` (API). Status da candidatura vai para `domain/application_status.py` | baixo | foto do OpenAPI idêntica |
| **3. Erros de domínio** | `core/errors.py` + `api/error_handlers.py`. Trocar os `HTTPException` espalhados e os "get or 404" repetidos | médio | mesmos status e mensagens nos testes |
| **4. Repositórios** | `queries.py` e os `select(...)` das rotas viram repositórios por tabela | baixo | testes verdes |
| **5. Serviços** | Tirar a regra de negócio das rotas para `services/*_service.py`. Unificar a lógica do "melhor currículo" numa função só | **médio-alto** | testes da etapa 0 (c) verdes |
| **6. Rotas finas** | `api/routes/*`, `api/deps.py` (inclui `get_linkedin_client`), `main.py` com `create_app()` | baixo | rotas com 3–8 linhas cada |
| **7. Motor ATS em pacote** | Dividir `ats.py` + `skills.py` em `domain/ats/*`; uma regex só para termos | médio | foto de `analyze()` idêntica |
| **8. Integrações** | LinkedIn em `integrations/linkedin/` (urls, parsing, client) e leitor de arquivos em `integrations/documents.py` | baixo | testes do LinkedIn verdes |
| **9. Faxina final** | Apagar arquivos antigos e reexportações temporárias; padronizar `status.HTTP_*`; atualizar a seção 4.2 deste plano e o README | baixo | `ruff` limpo, nenhum arquivo morto |

### 10.6 Decisões que preciso de você
- [ ] **`rank_resumes`** (em `ats.py`) só é usado num teste. Remover e reescrever o teste com `analyze()`, ou manter como função pública do motor? *Sugestão: remover.*
- [ ] **Teste de foto do OpenAPI**: ok guardar `backend/tests/snapshots/openapi.json` no repositório? *Sugestão: sim — é o que garante que o front não quebra.*
- [ ] Aprovar o plano para começar pela **etapa 0**.

### 10.7 Fora do escopo (fica para depois da refatoração)
- Revisão com IA (fase 5, ainda pausada) — mas a nova estrutura já deixa o lugar pronto (`services/` + `integrations/ai/` com provedor trocável).
- Incluir `applied`/`application_id` no `GET /jobs/{id}` (pendência da fase 4): muda o contrato, então entra **depois**, já no `job_service`.
- Plano de Clean Code do **front-end** — escrito quando o back terminar.
