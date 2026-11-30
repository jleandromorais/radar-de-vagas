# Automação Currículo — front-end

Interface em Next.js (App Router) + Tailwind CSS para comparar currículos com vagas,
saber qual versão enviar e acompanhar as candidaturas.

## Como rodar

1. Suba o back-end (pasta `../backend`) na porta 8000.
2. Copie `.env.local.example` para `.env.local` (só é preciso mudar se a API estiver em outro endereço).
3. Instale e rode:

```bash
npm install
npm run dev
```

Abra http://localhost:3000.

## Scripts

- `npm run dev` — servidor de desenvolvimento
- `npm run build` — build de produção
- `npm run lint` — verificação de código

## Onde fica cada coisa

- `lib/api.ts` — todas as chamadas à API e os tipos das respostas
- `components/` — peças reutilizáveis (botões, cartões, notas, abas, avisos)
- `app/` — páginas: painel (`/`), `/curriculos`, `/vagas`, `/vagas/[id]`, `/candidaturas`
- `app/globals.css` — cores, fontes e animações (tokens do Tailwind em `@theme`)
