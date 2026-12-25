# Projects

## This portfolio chatbot: how it works
This site is an AI portfolio that answers questions about Coaw. The chat UI is Next.js and TypeScript, and the backend is Python with FastAPI. Each question is matched against Markdown notes with hybrid search, which combines BM25 keyword search with embeddings that find the same meaning in other words or languages, and the best sections go to an OpenAI model, which answers from them and cites them as numbered sources. Answers stream to the browser over Server-Sent Events. The code is at https://github.com/coawlin/ai-portfolio.

## This portfolio chatbot: what's next
The project is still in progress. The plan is to serve the public site from a mini PC running k3s, with a local model through Ollama answering first and the OpenAI model as fallback.
