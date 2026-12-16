# Publicando o JobPilot (grátis)

| Parte | Onde | Por quê |
|---|---|---|
| Banco | **Neon** (Postgres) | Os dados ficam salvos para sempre. O disco do Render grátis é apagado a cada deploy. |
| API (FastAPI) | **Render** | Roda Python de graça. Dorme após 15 min sem uso, por isso o cron abaixo. |
| Site (Next.js) | **Vercel** | Grátis, não dorme e não gasta as horas do Render. |
| Manter acordado | **cron-job.org** | Chama a API a cada 10 min. |

No computador nada muda: sem `DATABASE_URL` o back-end continua usando o SQLite em `backend/data/app.db`, e sem `APP_PASSWORD` não pede senha.

---

## 1. Banco no Neon

1. Crie uma conta em https://neon.tech e um projeto (região **São Paulo** ou **US East**).
2. Em **Connection string**, copie a URL. Ela começa com `postgresql://` e termina com `?sslmode=require`.

### Levar os dados que você já tem no computador

Na pasta `backend`, com a URL do Neon entre aspas:

```powershell
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python scripts\copy_to_postgres.py "postgresql://...?sslmode=require"
```

O script copia vagas, currículos, candidaturas, buscas salvas e habilidades. Ele **zera o banco do Neon antes**, então rode só na primeira vez. O `app.db` do computador não é alterado.

## 2. API no Render

1. Em https://render.com, clique em **New → Blueprint** e escolha o repositório `radar-de-vagas`. O Render lê o `render.yaml` da raiz.
2. Ele pede as variáveis secretas:

   | Variável | Valor |
   |---|---|
   | `DATABASE_URL` | a URL do Neon |
   | `APP_PASSWORD` | uma senha forte, que você vai digitar para entrar no site |
   | `GEMINI_API_KEY` | sua chave do Gemini (de preferência uma **nova**, já que a antiga apareceu em conversa) |
   | `FRONTEND_ORIGIN` | por enquanto `http://localhost:3000`; troca no passo 3 |

3. Espere o deploy terminar e abra `https://SEU-SERVICO.onrender.com/health`. Deve aparecer `{"status":"ok"}`.

## 3. Site na Vercel

1. Em https://vercel.com, clique em **Add New → Project** e importe o mesmo repositório.
2. Em **Root Directory**, escolha `frontend`.
3. Em **Environment Variables**, adicione `NEXT_PUBLIC_API_URL` = `https://SEU-SERVICO.onrender.com` (sem barra no final).
4. Clique em **Deploy** e copie o endereço do site (ex.: `https://jobpilot-xyz.vercel.app`).
5. Volte ao Render → **Environment** e troque `FRONTEND_ORIGIN` para esse endereço. Se quiser usar o site local também: `https://jobpilot-xyz.vercel.app,http://localhost:3000`.

## 4. Cron para não dormir

1. Crie uma conta em https://cron-job.org.
2. **Create cronjob** com a URL `https://SEU-SERVICO.onrender.com/health`, a cada **10 minutos**.

O `/health` é a única rota que não pede senha e não mostra nenhum dado.

## 5. Testar

Abra o site da Vercel. Ele vai pedir a senha (`APP_PASSWORD`). Depois disso, a senha fica salva naquele navegador.

---

## Bom saber

- **Busca logada no LinkedIn não funciona na nuvem**: ela usa o Chrome do seu computador. Os outros 9 portais funcionam.
- **750 horas grátis por mês** no Render: dá para **um** serviço acordado o mês todo (~744 h). Não crie um segundo serviço com cron.
- **Neon grátis**: 0,5 GB, muito mais do que o JobPilot usa.
- **Cada push na `main`** publica de novo no Render e na Vercel sozinho. Os dados ficam, porque estão no Neon.
- **Trocar a senha**: mude `APP_PASSWORD` no Render. Quem tinha a antiga cai na tela de senha.
