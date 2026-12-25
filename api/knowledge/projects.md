# Projects

## This portfolio chatbot: how it works
This site is an AI portfolio that answers questions about Coaw. The chat UI is Next.js and TypeScript, and the backend is Python with FastAPI. Each question is matched against Markdown notes with hybrid search, which combines BM25 keyword search with embeddings that find the same meaning in other words or languages, and the best sections go to a language model, which answers from them and cites them as numbered sources. An OpenAI model writes the answers. Three small models running on the mini PC were tested too, but the OpenAI model made fewer mistakes. Answers stream to the browser over Server-Sent Events. The site runs on k3s on a mini PC at home, where Ollama computes the embeddings. The code is at https://github.com/coawlin/ai-portfolio.

## This portfolio chatbot: what's next
The project is still in progress. The new version is in beta, and the next step is to move coawlin.dev to it.
