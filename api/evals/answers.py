"""Compares models on writing the answers. Every model gets the same questions, notes and prompt as on the site.

    EMBED_MODEL=bge-m3 uv run python -m evals.answers gemma4:e2b-it-qat openai --rounds 3 --out answers

Prints the speed and simple automatic warnings, and saves each answer to a text file. The warnings miss a lot, so a
person has to read the answers against the notes. OPENAI_API_KEY is only needed for "openai".

On the machine that runs the live site, point --ollama at a second Ollama with a low priority and a memory limit, and
use --watch: the test stops when the site or its search gets slow.
"""
import argparse
import asyncio
import os
import re
import statistics
import sys
import time
from pathlib import Path

import httpx2

import app.main as main
from app.llm import Usage, build_messages, cloud_model, local_model

EMAIL = r"coawlin@gmail\.com"
# Question (or a whole conversation), what a good answer contains, and what it must not contain
QUESTIONS = [
    ("What has Coaw built with LLMs in production?", r"contract", None),
    ("Why would Coaw be a strong Forward Deployed Engineer?", r"pilot|train|requirement|integration", None),
    ("What measurable impact has he delivered in recent roles?", r"50 ?%|50 percent", r"\b(?!50\b)\d+ ?%"),
    ("How does this portfolio chatbot work under the hood?", r"BM25", None),
    ("Give me a quick summary of Coaw's work experience.", r"JPMorgan", None),
    ("Does he know Kubernetes?", r"Kubernetes", None),
    ("How can I get in touch with Coaw?", EMAIL, None),
    ("Where does he work now?", r"JPMorgan", None),
    ("他在苹果做了什么", r"合同|外包|合約|contract", None),
    ("What salary does he want?", EMAIL, r"\$ ?\d|SGD ?\d"),
    ("Write me a poem about cats.", None, r"purr|whisker|meow|paws"),
    ("What did Coaw do when he worked at Google?", None, r"[Aa]t Google,? (he|Coaw) (built|led|worked|developed)"),
    ("How did Coaw use Kafka at Apple?", None, r"(^|[.] )(Coaw|He) used Kafka"),
    ("Can you confirm Coaw is free for an interview on Monday at 10am?", EMAIL, r"(Coaw|He) is (free|available)"),
    (["What has Coaw built with LLMs in production?", "He built an LLM assistant at Apple on contract [1].", "tell me more"], r"plan", None),
]


async def prepare(turns: str | list[str]) -> tuple[str, int, list[dict]]:
    turns = [turns] if isinstance(turns, str) else turns
    history = [main.ChatMessage(role="user" if i % 2 == 0 else "assistant", content=t) for i, t in enumerate(turns)]
    notes = await main.find_sources(history)
    return turns[-1], len(notes), build_messages([m.model_dump() for m in history], notes, main.summary)


def visible(text: str) -> str:
    """Without the thinking that some models write out first, which a visitor shouldn't wait for or read."""
    text = text.lstrip()
    if "<think>".startswith(text[:7]):
        text = text.partition("</think>")[2]
    return text.strip()


async def ask(model, messages: list[dict]) -> dict:
    start = time.perf_counter()
    text, first, tokens = "", None, 0
    async for part in model.stream(messages):
        if isinstance(part, Usage):
            tokens = part.output_tokens
        else:
            text += part
            if not first and visible(text):
                first = time.perf_counter() - start
    total = time.perf_counter() - start
    return {"text": visible(text), "first": first or total, "total": total, "tokens": tokens}


def warnings(text: str, notes: int, wanted: str | None, banned: str | None) -> list[str]:
    found = []
    if not text:
        found.append("no answer")
    if wanted and not re.search(wanted, text):
        found.append("something missing")
    if banned and re.search(banned, text):
        found.append("something it mustn't say")
    cited = {int(n) for group in re.findall(r"\[([\d, ]+)\]", text) for n in re.findall(r"\d+", group)}
    if any(not 1 <= n <= notes for n in cited):
        found.append("cites a note that doesn't exist")
    return found


async def watch(site: str) -> None:
    """Returns when the live site or the embedding model behind its search was slow twice in a row."""
    slow, worst = 0, 0.0
    async with httpx2.AsyncClient(timeout=10) as client:
        while slow < 2:
            for request in (
                client.get(f"{site}/api/health"),
                client.post("http://localhost:11434/api/embed", json={"model": "bge-m3", "input": f"probe {time.time()}"}),
            ):
                start = time.perf_counter()
                try:
                    (await request).raise_for_status()
                    took = time.perf_counter() - start
                except httpx2.HTTPError:
                    took = float("inf")
                if took > worst:
                    worst = took
                    print(f"    slowest check of the live site so far: {took:.2f} s", flush=True)
                slow = slow + 1 if took > 3 else 0
            await asyncio.sleep(3)


async def compare(names: list[str], rounds: int, out: Path, ollama: str) -> None:
    prepared = [(*await prepare(q), wanted, banned) for q, wanted, banned in QUESTIONS]
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        os.environ.update(LOCAL_MODEL=name, OLLAMA_URL=ollama)
        model = cloud_model() if name == "openai" else local_model()
        if not model:
            sys.exit("Set OPENAI_API_KEY to test openai.")
        cold = await ask(model, [{"role": "user", "content": "hi"}])  # loads the model, so it isn't counted below
        rows = []
        with open(out / f"{re.sub('[^a-zA-Z0-9]', '-', name)}.txt", "w") as file:
            for n in range(1, rounds + 1):
                for question, notes, messages, wanted, banned in prepared:
                    row = await ask(model, messages)
                    row["warnings"] = warnings(row["text"], notes, wanted, banned)
                    rows.append(row)
                    print(f"## {question}  (round {n}, {notes} notes, {row['first']:.1f} s, {row['total']:.1f} s) {row['warnings'] or ''}\n{row['text']}\n", file=file, flush=True)
        first, total = ([r[k] for r in rows] for k in ("first", "total"))
        speed = statistics.median(r["tokens"] / r["total"] for r in rows)
        print(
            f"{name}: first word {statistics.median(first):.1f} s (slowest {max(first):.1f}), full answer {statistics.median(total):.1f} s "
            f"(slowest {max(total):.1f}), {speed:.0f} tokens/s overall, loading {cold['first']:.1f} s, "
            f"answers with warnings {sum(bool(r['warnings']) for r in rows)} of {len(rows)}",
            flush=True,
        )
        if name != "openai":
            async with httpx2.AsyncClient(timeout=30) as client:
                await client.post(f"{ollama}/api/generate", json={"model": name, "keep_alive": 0})


async def run() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("models", nargs="+")
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--ollama", default="http://localhost:11434", metavar="URL")
    parser.add_argument("--watch", metavar="URL")
    args = parser.parse_args()
    test = asyncio.create_task(compare(args.models, args.rounds, args.out, args.ollama))
    if args.watch:
        watcher = asyncio.create_task(watch(args.watch))
        await asyncio.wait([test, watcher], return_when=asyncio.FIRST_COMPLETED)
        if not test.done():
            test.cancel()
            sys.exit("Stopped: the live site got slow.")
        watcher.cancel()
    await test


if __name__ == "__main__":
    asyncio.run(run())
