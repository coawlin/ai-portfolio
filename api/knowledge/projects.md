# Projects

## This portfolio chatbot: how it works
This site is an AI portfolio that answers questions about Coaw. The chat UI is Next.js and TypeScript, and the backend is Python with FastAPI. Each question is matched against Markdown notes with hybrid search, which combines BM25 keyword search with embeddings that find the same meaning in other words or languages, and the best sections go to a language model, which answers from them and cites them as numbered sources. A small Gemma model on the mini PC answers first through Ollama, with an OpenAI model as fallback. Answers stream to the browser over Server-Sent Events. It runs on k3s on the same mini PC at home. The code is at https://github.com/coawlin/ai-portfolio.

## This portfolio chatbot: what's next
The project is still in progress. The new version is in beta, and the next step is to move coawlin.dev to it.
