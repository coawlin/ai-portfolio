# Projects

## This portfolio chatbot: how it works
This site is an AI portfolio that answers questions about Coaw. The chat UI is Next.js and TypeScript, and the backend is Python with FastAPI. Each question is matched against Markdown notes with BM25 keyword search, and the best sections are returned as numbered sources. Answers stream to the browser over Server-Sent Events. The code is at https://github.com/coawlin/ai-portfolio.

## This portfolio chatbot: what's next
The project is still in progress. The plan is to self-host it on a mini PC running k3s, with a local model through Ollama, a cloud model as fallback, and embeddings added to the keyword search.
