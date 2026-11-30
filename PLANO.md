co# Plano — Automação Currículo

Sistema que **procura vagas no LinkedIn**, mede a **compatibilidade** de cada vaga com os seus currículos (ATS próprio), diz **qual currículo enviar** e **o que editar**, faz uma **revisão crítica com IA** e **controla as candidaturas** que você já enviou.

---

## 1. Quem faz o quê

| Agente | Papel | Pasta |
|---|---|---|
| **seach** | Líder do back-end — Python + FastAPI, ATS, LinkedIn, IA, banco, testes | `backend/` |
| **leandro-front** | Front-end — Next.js (App Router) + TypeScript + Tailwind | `frontend/` |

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

---

## 7. Fases de entrega

1. ✅ **Back-end base** — banco, currículos (upload/parse), vagas manuais, ATS, testes. *(seach)* — concluída em 30/11/2026, 11 testes passando.
2. ✅ **LinkedIn** — busca e importação por URL. *(seach)* — concluída em 30/11/2026, 26 testes + lint (ruff) passando. Atenção: no teste real, o LinkedIn respondeu 429 (bloqueio por excesso de pedidos) a partir da rede usada.
3. ✅ **Candidaturas + dashboard** — rotas e números. *(seach)* — concluída em 30/11/2026, 41 testes + lint passando. Extra: o painel mostra as habilidades que mais faltam nos seus currículos considerando todas as vagas salvas.
4. ✅ **Front-end** — as 5 telas ligadas à API. *(leandro-front)* — concluída em 30/11/2026 (lint, tipos e build passando; testado com o back-end em banco temporário). Tailwind obrigatório; visual inspirado na página de referência "Aikah — About" (tema escuro, violeta `#9777ee`, azul-marinho `#0b1c2f`, Bebas Neue + Nunito) usando **só o estilo**, sem imagens/textos/fontes do site; animações pedidas pelo usuário (transição de página, números contando, entrada escalonada, anel de nota, microinterações, toasts), respeitando `prefers-reduced-motion`.
5. ⏸️ **Revisão com IA** — rota + botão na tela da vaga. *(seach + leandro-front)* — **pausada**: decidir entre Gemini e Claude API; implementar com provedor trocável (ver 2.4).
6. **Polimento** — ampliar dicionário de skills, ajustar pesos com vagas reais, README de uso.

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
