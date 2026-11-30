# Automação Currículo

**Encontra vagas, mede a compatibilidade de cada uma com os seus currículos e diz o que editar antes de enviar.**
Um ATS (Applicant Tracking System) próprio, com controle de candidaturas e painel de resultados.

<!-- TODO: GIF de 15–20 s mostrando: colar vaga → ranking dos currículos → "o que editar" → registrar candidatura -->
<!-- ![Demonstração](docs/demo.gif) -->

---

## Por que existe

Quem procura emprego costuma ter várias versões do currículo e mandar dezenas por semana sem saber:

- qual versão combina mais com cada vaga;
- o que falta no currículo para passar no filtro automático (ATS) da empresa;
- para onde já mandou, com qual versão, e o que deu resultado.

Este projeto responde às três perguntas.

## O que faz

| | |
|---|---|
| **Currículos** | Guarda várias versões (PDF, DOCX ou texto) e extrai o texto de cada uma. |
| **Vagas** | Cole a descrição, importe pelo link do LinkedIn ou busque por cargo e cidade. |
| **Compatibilidade** | Nota de 0 a 100 para cada par vaga × currículo, com o currículo recomendado para enviar. |
| **O que editar** | Sugestões por seção (Resumo, Experiência, Habilidades…), com prioridade alta, média ou baixa. |
| **Candidaturas** | Empresa, cargo, currículo usado, canal, data e status (enviado → entrevista → oferta…). |
| **Painel** | Envios por status, mês, canal e versão do currículo; taxa de resposta; habilidades que mais faltam. |

## Como a nota é calculada

O motor ATS ([`backend/app/services/ats.py`](backend/app/services/ats.py)) é determinístico e explicável. Cada componente vai de 0 a 1 e entra com um peso:

| Componente | Peso | Como mede |
|---|---|---|
| Habilidades | 40% | Habilidades pedidas na vaga (dicionário com sinônimos: "Power BI", "PowerBI", "power-bi") encontradas no currículo |
| Palavras-chave | 20% | Termos mais frequentes da vaga (n-gramas, sem stopwords) presentes no currículo, com tolerância a plural e variações via RapidFuzz |
| Similaridade | 20% | TF-IDF + similaridade de cosseno (scikit-learn) entre vaga e currículo |
| Seções | 10% | Presença das seções que um ATS procura: Resumo, Experiência, Formação, Habilidades, Idiomas |
| Formato | 10% | Contato completo, tamanho adequado e resultados com números (%, R$, quantidades) |

Se a vaga não cita nenhuma habilidade do dicionário, o peso de Habilidades passa para Palavras-chave. Anos de experiência pedidos viram alerta, não penalidade.

> Por que não usar só um LLM? Uma nota feita por regras é **reproduzível** (o mesmo currículo sempre recebe a mesma nota), **explicável** (dá para mostrar exatamente o que faltou) e **gratuita**. A revisão com IA entra como segunda opinião, não como juiz.

## Arquitetura

```mermaid
flowchart LR
    U[Usuário] --> F[Next.js + Tailwind]
    F -->|REST / JSON| A[FastAPI]
    A --> P[Parser PDF/DOCX]
    A --> ATS[Motor ATS<br/>scikit-learn + RapidFuzz]
    A --> L[Leitor LinkedIn<br/>páginas públicas]
    A --> DB[(SQLite<br/>SQLModel)]
```

| Camada | Tecnologias |
|---|---|
| Front-end | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| Back-end | Python, FastAPI, SQLModel, SQLite |
| Análise de texto | scikit-learn (TF-IDF, CountVectorizer), RapidFuzz |
| Arquivos | pypdf, python-docx |
| Coleta de vagas | requests + BeautifulSoup |
| Qualidade | pytest, ruff, ESLint |

### Decisões técnicas

- **Serviços externos injetados por dependência.** O leitor do LinkedIn entra nas rotas via `Depends`, então os testes trocam por um falso e **nunca acessam a rede**.
- **Regra separada da rota.** O cálculo do ATS e do painel são funções puras em `services/`, testadas sem servidor; as rotas só orquestram.
- **Histórico preservado.** Apagar uma vaga ou um currículo não apaga as candidaturas ligadas a eles.
- **Respeito ao site de origem.** Poucas vagas por busca, pausa entre pedidos e parada imediata ao receber HTTP 429.

## Rodando localmente

Requisitos: Python 3.12+ e Node.js 20+.

```bash
# Back-end — http://localhost:8000/docs
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # Linux/macOS: .venv/bin/pip
.venv\Scripts\uvicorn app.main:app --reload

# Front-end — http://localhost:3000
cd frontend
npm install
npm run dev
```

Testes e lint:

```bash
cd backend && .venv\Scripts\python -m pytest -q && .venv\Scripts\python -m ruff check app tests
cd frontend && npm run lint && npm run build
```

## Estrutura

```
backend/
  app/
    routers/     resumes · jobs · applications · dashboard
    services/    ats · skills · parser · linkedin · matching · dashboard · queries
    models.py    tabelas e schemas (SQLModel)
  tests/         41 testes (ATS, API, LinkedIn com HTML de exemplo, painel)
frontend/
  app/           Painel · Currículos · Vagas · Análise da vaga · Candidaturas
  components/    peças reutilizáveis
  lib/api.ts     único ponto de acesso à API
```

## Limitações e ética

- **LinkedIn:** a busca usa as páginas públicas de vagas, sem login. Coleta automatizada vai contra os termos de uso do LinkedIn e o site pode bloquear (HTTP 429) ou mudar o HTML. Por isso existem **colar a descrição** e **importar pelo link**, que funcionam para qualquer site de vagas. O sistema **não se candidata sozinho**.
- **Sugestões honestas:** o ATS aponta lacunas como lacunas. Nenhuma sugestão manda inventar experiência.
- **Dados pessoais:** tudo fica no SQLite local. O repositório não contém currículos reais nem chaves.

## Próximos passos

- [ ] Revisão do currículo com IA (Claude API), com reescrita do resumo para a vaga
- [ ] Busca diária agendada com as vagas novas de maior compatibilidade
- [ ] Versão de demonstração online com dados de exemplo
- [ ] Exportar o currículo ajustado para a vaga

---

<!-- TODO: nome, LinkedIn e GitHub do autor -->
