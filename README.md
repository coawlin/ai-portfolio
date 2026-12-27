# coawlin.dev: an AI portfolio you can talk to

A ChatGPT-style portfolio. Visitors ask questions and an LLM answers, grounded in my resume and project notes through RAG. It's self-hosted on a mini PC running k3s.

**Try the beta:** https://beta.coawlin.dev

> 🚧 Work in progress. The beta runs on my mini PC; coawlin.dev still shows my old site.

## Repo layout
```
web/                Next.js 15 + TypeScript + Tailwind v4 chat UI
api/                Python FastAPI backend (runs on the mini PC)
docs/               Evaluation results for the search and the local models
deploy/k8s/         Kubernetes manifests for k3s
deploy/phoenix/     Phoenix, which stores and shows the traces
.github/workflows/  CI: test, build, and publish both images to GHCR
```

## Frontend features
- Streaming answers over server-sent events, with a Stop button that keeps partial output
- Markdown rendering with `[n]` citation chips and a list of retrieved sources
- Model picker: Auto (local first, cloud fallback), Local, Cloud. It only shows when more than one model is set up
- Live health panel that polls `/api/health`
- Mobile menu
- `/resume`: a static page built from the same notes the chatbot answers from, for people and tools that won't chat

## Search quality
Hybrid search combines BM25 keyword search with `bge-m3` embeddings from Ollama, so it also finds sections that say the same thing in other words or in Chinese. Ollama unloads the model after 5 quiet minutes to free about 1.3 GB, so the next question then takes about a second longer. If Ollama can't be reached, the search carries on with BM25 alone.

Results on 25 questions that weren't used for tuning (20 about the notes, 5 off-topic):

| | Right section found | Ranked first | Off-topic kept out |
|---|---|---|---|
| BM25 | 13/20 | 10/20 | 5/5 |
| Embeddings | 18/20 | 15/20 | 4/5 |
| Hybrid | 20/20 | 17/20 | 4/5 |

[docs/evals.md](docs/evals.md) explains how this was measured, and how the local models compared.

## Run the frontend
```bash
cd web
npm install
npm run dev        # http://localhost:3000
```

With no backend configured, `/api/chat` and `/api/health` are served by mocks in `web/app/api/` that speak the same protocol as the real API. To use the real backend instead, set `API_URL=http://localhost:8000` before `npm run dev`.

## Run the backend
Dependencies are managed with [uv](https://docs.astral.sh/uv/getting-started/installation/).
```bash
cd api
uv sync                                 # creates .venv from uv.lock
uv run uvicorn app.main:app --reload    # http://localhost:8000/api/health
uv run pytest
```
Without an API key, answers just quote the best matching note. For real answers, copy `api/.env.example` to `api/.env`, set `OPENAI_API_KEY` (and `LOCAL_MODEL` to try an Ollama model first), and add `--env-file .env` after `uv run`.

Then run the frontend against it with `API_URL=http://localhost:8000 npm run dev` in `web/`.

## Docker
```bash
docker build --build-context knowledge=api/knowledge -t portfolio-web web
docker run -p 3000:3000 portfolio-web
```
The image uses Next.js standalone output and runs as a non-root user. In k3s the ingress routes `/api` straight to the backend, so the image needs no `API_URL`. To proxy through Next instead, pass `--build-arg API_URL=http://api:8000`.

The API has its own image:
```bash
docker build -t portfolio-api api
docker run -p 8000:8000 -e OPENAI_API_KEY portfolio-api
```

## Protection against abuse
- Each visitor can send 10 messages a minute and 100 a day.
- Cloud answers stop for the day once `DAILY_CLOUD_BUDGET_USD` is spent (default $1). Set a budget on the OpenAI project too, as a second safeguard.
- Both are counted in the API process, so it runs as a single worker and a single replica.

## Tracing
Every chat is traced from search to model to answer: how long each step took, the wait for the first word, tokens, cost, and why a model failed. Traces go out over OpenTelemetry when `OTEL_EXPORTER_OTLP_ENDPOINT` is set, for example to a local [Phoenix](https://github.com/Arize-ai/phoenix):
```bash
docker run --rm -p 127.0.0.1:6006:6006 -e PHOENIX_ENABLE_AUTH=false arizephoenix/phoenix:version-23.3.0
```
Then start the backend with `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:6006` and open http://localhost:6006.

Visitors may type personal details, so traces never contain questions, answers or IP addresses. Answers don't wait for tracing, and keep working when the trace server is down.

In k3s, Phoenix is set up separately from the app:
```bash
sudo kubectl apply -k deploy/phoenix
sudo kubectl -n tracing port-forward svc/phoenix 6006:6006   # then open http://localhost:6006 on the node
```
It has no login, so nothing else can reach it: there's no ingress, and a network policy only lets the chat API in. Traces are deleted once they're 30 days old, by a cleanup that runs every Sunday.

## Load test
With a fake model in place of OpenAI, the API handles about 100 synthetic visitors chatting nonstop before it slows them down. [docs/load-test.md](docs/load-test.md) explains the results and what they don't show.

## Deploy to k3s
The manifests expect both images on GHCR. Create the API key secret once (it's never stored in this repo), then apply:
```bash
sudo kubectl create namespace portfolio
read -rs OPENAI_API_KEY   # paste the key, then press Enter
sudo kubectl -n portfolio create secret generic portfolio-api --from-literal=OPENAI_API_KEY="$OPENAI_API_KEY"
sudo kubectl apply -k deploy/k8s
```
Check it before any DNS change: `curl -H 'Host: coawlin.dev' http://localhost/api/health`.

Search by meaning needs `ollama pull bge-m3` on the node. OpenAI writes all the answers, because the local models I tested [made more mistakes](docs/evals.md#local-model). To answer with a local model first anyway, pull it and set `LOCAL_MODEL` in `deploy/k8s/api.yaml`. Ollama runs on the node and by default listens only on `127.0.0.1`, which pods can't reach, so `OLLAMA_HOST` has to be changed to an address they can.

## How it's hosted
The site runs on k3s on a mini PC at home. Visitors reach it through a Cloudflare Tunnel, which connects out from the cluster, so no router ports are open. The tunnel has its own repo, [portfolio-tunnel](https://github.com/coawlin/portfolio-tunnel), and this one works without it.

## CI
Every push and pull request that touches `web/` runs a type check and a production build, and one that touches `api/` runs the tests. Pushes to `main` also publish `ghcr.io/coawlin/portfolio-web` and `ghcr.io/coawlin/portfolio-api`, tagged `:latest` and `:<sha>`.
