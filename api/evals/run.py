"""Compares BM25, embeddings and both together on the questions in questions.py. Needs Ollama with the embedding model.

    EMBED_MODEL=bge-m3 uv run python -m evals.run          # settings may be tuned on these
    EMBED_MODEL=bge-m3 uv run python -m evals.run test     # held back, for reporting only
"""
import asyncio
import sys

from app.hybrid import hybrid_search
from app.retrieval import Retriever, load_chunks
from evals.questions import TEST, TUNE


async def main(questions):
    bm25 = Retriever(load_chunks())
    hybrid = hybrid_search(bm25)
    if not await hybrid.ready():
        sys.exit("Embeddings aren't available: set EMBED_MODEL and check that Ollama is running.")

    async def keyword(q):
        return bm25.search(q)

    async def meaning(q):
        return (await hybrid.similar(q))[:4]

    print(f"{'':12}{'found':>8}{'ranked 1st':>12}{'off-topic kept out':>20}")
    for name, search in (("BM25", keyword), ("embeddings", meaning), ("hybrid", hybrid.search)):
        found = first = clean = 0
        misses = []
        for question, expected in questions:
            titles = [c.title for c in await search(question)]
            if expected:
                hit = bool(set(titles) & set(expected))
                found += hit
                first += bool(titles) and titles[0] in expected
                if not hit:
                    misses.append(question)
            elif titles:
                misses.append(question)
            else:
                clean += 1
        relevant = sum(bool(e) for _, e in questions)
        off_topic = len(questions) - relevant
        print(f"{name:12}{f'{found}/{relevant}':>8}{f'{first}/{relevant}':>12}{f'{clean}/{off_topic}':>20}")
        for question in misses:
            print(f"    wrong: {question}")


asyncio.run(main(TEST if sys.argv[1:] == ["test"] else TUNE))
