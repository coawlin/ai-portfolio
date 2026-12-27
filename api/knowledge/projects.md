# Projects

## This portfolio chatbot: how it works
This site is an AI portfolio that answers questions about Coaw. The chat UI is Next.js and TypeScript, and the backend is Python with FastAPI. Each question is matched against Markdown notes with hybrid search, which combines BM25 keyword search with embeddings that find the same meaning in other words or languages, and the best sections go to a language model, which answers from them and cites them as numbered sources. The answers come from an OpenAI model, which was the most accurate in a test against three small local models. Answers stream to the browser over Server-Sent Events. The site runs on k3s, and Ollama computes the embeddings. The code is at https://github.com/coawlin/ai-portfolio.

## This portfolio chatbot: launch
The chatbot went online at coawlin.dev in December 2026, replacing a macOS-themed site. Coaw is still improving it.
