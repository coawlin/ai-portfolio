# coawlin.dev: an AI portfolio you can talk to

A ChatGPT-style portfolio. Visitors ask questions and an LLM answers, grounded in my resume and project notes through RAG. It's self-hosted on a mini PC running k3s.

> 🚧 Work in progress. The frontend is being built first, and the AI backend follows.

## Repo layout
```
web/   Next.js 15 + TypeScript + Tailwind v4 chat UI
```

## Run the frontend
```bash
cd web
npm install
npm run dev        # http://localhost:3000
```

With no backend configured, `/api/chat` is served by a mock (`web/app/api/chat/route.ts`) that streams canned answers using the same SSE protocol as the real API. To use the real backend instead, set `API_URL=http://localhost:8000` before `npm run dev`.
