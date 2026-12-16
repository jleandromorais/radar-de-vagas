<div align="center">

# ✈️ JobPilot

**Encontra vagas, mede quanto cada uma combina com o seu currículo e diz o que ajustar antes de enviar.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-4-06B6D4?logo=tailwindcss&logoColor=white)
![Testes](https://img.shields.io/badge/testes-90-success)

</div>

<!-- TODO: GIF de 15–20 s mostrando: buscar vagas → nota de compatibilidade → "o que editar" → registrar candidatura -->
<!-- <p align="center"><img src="docs/demo.gif" alt="Demonstração do JobPilot" width="800"></p> -->

---

## 🎯 O problema

Quem procura emprego manda dezenas de currículos por semana sem saber:

- **onde estão as vagas**, espalhadas em uma dúzia de sites diferentes;
- **qual versão do currículo** combina mais com cada vaga;
- **o que falta** para passar no filtro automático (ATS) da empresa;
- **para onde já mandou** e o que deu resultado.

O JobPilot junta tudo isso em um só lugar.

## 🔄 Como funciona

```mermaid
flowchart LR
    A[🔎 Buscar vagas<br/>em 10 portais] --> B[🧹 Triagem<br/>sem duplicatas]
    B --> C[📊 Nota ATS<br/>vaga × currículo]
    C --> D[✏️ O que editar<br/>+ revisão com IA]
    D --> E[📄 PDF adaptado<br/>para a vaga]
    E --> F[📬 Registrar<br/>candidatura]
    F --> G[📈 Painel de<br/>resultados]
```

## ✨ Funcionalidades

### 🔎 Busca em vários portais de uma vez
- **10 fontes:** LinkedIn, Gupy, Vagas.com, Catho, ProgramaThor, GitHub Vagas BR, Remotive, RemoteOK, Arbeitnow e We Work Remotely.
- **Filtros:** cargo, cidade, período (24h, 7 ou 30 dias) e modalidade (presencial, remoto ou os dois).
- **Filtro de nível:** descarta vagas pleno, sênior, lead e especialista quando você procura júnior.
- **Buscas salvas:** guarde suas pesquisas e rode todas com um clique.

### 🧹 Triagem que economiza tempo
- A mesma vaga publicada em portais diferentes aparece **uma vez só**.
- Vaga descartada **nunca mais volta**.
- Exclua palavras do título (`pleno, sr, senior, especialista…`).
- Selo **Nova** nas vagas que você ainda não viu, favoritos e ações rápidas em cada card.

### 📊 Compatibilidade explicável
- Nota de **0 a 100** para cada par vaga × currículo, com o currículo recomendado para enviar.
- Sugestões por seção (Resumo, Experiência, Habilidades…) com prioridade alta, média ou baixa.
- **Catálogo de habilidades** que cresce sozinho a partir das vagas analisadas.

### 🤖 IA como segunda opinião
- **Revisão com Gemini:** pontos fortes, lacunas e reescrita do resumo para a vaga.
- **PDF adaptado:** gera uma versão do currículo focada na vaga, sem inventar experiência.

### 📬 Controle de candidaturas
- Empresa, cargo, currículo usado, canal, data e status (enviado → entrevista → oferta…).
- **Painel** com envios por status, mês e canal, taxa de resposta e as habilidades que mais faltam.

## 🧮 Como a nota é calculada

O motor ATS ([`backend/app/domain/ats/analyzer.py`](backend/app/domain/ats/analyzer.py)) é **determinístico e explicável**. Cada componente vai de 0 a 1 e entra com um peso:

| Componente | Peso | Como mede |
|---|:---:|---|
| **Habilidades** | 40% | Habilidades pedidas na vaga encontradas no currículo, com sinônimos ("Power BI", "PowerBI", "power-bi") |
| **Palavras-chave** | 20% | Termos mais frequentes da vaga presentes no currículo, tolerando plural e variações (RapidFuzz) |
| **Similaridade** | 20% | Similaridade de cosseno entre vaga e currículo (scikit-learn) |
| **Seções** | 10% | Resumo, Experiência, Formação, Habilidades e Idiomas |
| **Formato** | 10% | Contato completo, tamanho adequado e resultados com números (%, R$, quantidades) |

Se a vaga não cita nenhuma habilidade conhecida, o peso de Habilidades passa para Palavras-chave. Anos de experiência pedidos viram alerta, não penalidade.

> **Por que não usar só um LLM?** Uma nota feita por regras é **reproduzível** (o mesmo currículo sempre recebe a mesma nota), **explicável** (mostra exatamente o que faltou) e **gratuita**. A IA entra como segunda opinião, não como juiz.

## 🏗️ Arquitetura

```mermaid
flowchart LR
    U[Usuário] --> F[Next.js + Tailwind]
    F -->|REST / JSON| R[FastAPI<br/>api/routes]
    R --> S[services<br/>regras de negócio]
    S --> D[domain<br/>motor ATS]
    S --> I[integrations<br/>portais · IA · PDF]
    S --> Q[repositories]
    Q --> DB[(SQLite)]
```

| Camada | Tecnologias |
|---|---|
| **Front-end** | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4 |
| **Back-end** | Python, FastAPI, SQLModel, SQLite |
| **Análise de texto** | scikit-learn, RapidFuzz |
| **Coleta de vagas** | requests, BeautifulSoup, APIs públicas, Playwright (LinkedIn logado) |
| **IA** | Google Gemini |
| **Documentos** | pypdf, python-docx, ReportLab |
| **Qualidade** | pytest (90 testes), ruff, ESLint |

### Decisões técnicas

- **Camadas separadas.** Rotas só recebem e respondem; regras ficam em `services/` e `domain/`; acesso externo fica em `integrations/`. Cada parte é testada sozinha.
- **Dependências injetáveis.** Portais de vagas e IA entram nas rotas via `Depends`, então os testes usam versões falsas e **nunca acessam a rede**.
- **Histórico preservado.** Apagar uma vaga ou um currículo não apaga as candidaturas ligadas a eles.
- **Respeito aos sites.** Poucas vagas por pedido, pausa entre pedidos e parada imediata ao receber HTTP 429.

## 🚀 Rodando localmente

**Requisitos:** Python 3.12+ e Node.js 20+.

**1. Back-end** — http://localhost:8000/docs

```bash
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt      # Linux/macOS: .venv/bin/pip
copy .env.example .env                              # Linux/macOS: cp
.venv\Scripts\uvicorn app.main:app --reload
```

**2. Front-end** — http://localhost:3000

```bash
cd frontend
npm install
npm run dev
```

**3. (Opcional) IA:** coloque sua chave do Gemini em `backend/.env`. Sem ela, todo o resto funciona normalmente.

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=sua-chave-aqui
```

### Testes e lint

```bash
cd backend  && .venv\Scripts\python -m pytest -q && .venv\Scripts\python -m ruff check app tests
cd frontend && npm run lint && npm run build
```

## 📁 Estrutura

```
backend/app/
├── api/routes/      rotas: resumes · jobs · searches · applications · dashboard · skills · linkedin
├── core/            configuração, banco e erros
├── domain/ats/      motor ATS e catálogo de habilidades
├── integrations/    portais de vagas, LinkedIn, IA (Gemini), leitura de PDF/DOCX e geração de PDF
├── models/          tabelas (SQLModel)
├── repositories/    consultas ao banco
├── schemas/         entrada e saída da API (Pydantic)
└── services/        regras de negócio: vagas, buscas, triagem, currículos, candidaturas, painel

frontend/
├── app/             Painel · Currículos · Vagas · Habilidades · Candidaturas
├── components/      peças reutilizáveis
└── lib/api.ts       único ponto de acesso à API
```

## ⚖️ Limitações e ética

- **O sistema não se candidata sozinho.** Ele encontra, analisa e organiza; quem envia é você.
- **LinkedIn:** a coleta automatizada vai contra os termos de uso e o site pode bloquear (HTTP 429). Por isso também dá para **colar a descrição** ou **importar pelo link** de qualquer site.
- **Sugestões honestas:** lacunas são apontadas como lacunas. Nada manda inventar experiência.
- **Dados pessoais:** tudo fica no SQLite local. O repositório não contém currículos reais nem chaves.

## 🗺️ Próximos passos

- [x] Revisão do currículo com IA
- [x] Exportar o currículo adaptado para a vaga
- [x] Busca em vários portais com buscas salvas
- [ ] Busca diária agendada com as vagas novas de maior compatibilidade
- [ ] Kanban de candidaturas
- [ ] Versão de demonstração online com dados de exemplo

---

<!-- TODO: nome, LinkedIn e GitHub do autor -->
