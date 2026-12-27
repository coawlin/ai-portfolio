"""How many visitors can chat at once before the app itself slows them down?

    uv run python -m loadtest.run [--visitors 1 10 50] [--seconds 15] [--watch https://beta.coawlin.dev]

Builds the API image and runs a temporary copy with production's memory limit, a fake model (fake_openai.py) and the
real embedding model in Ollama. Synthetic visitors each send a question, wait for the whole answer and ask the next one
at once. Needs Docker and Ollama with bge-m3. With --watch it stops early when that site or Ollama gets too slow.
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx2

from evals.questions import TEST, TUNE

API_DIR = Path(__file__).parent.parent
NAME = "portfolio-loadtest"
API, FAKE, OLLAMA = "http://127.0.0.1:8120", "http://127.0.0.1:8121", "http://127.0.0.1:11434"
EMBED_MODEL = "bge-m3"
TOO_SLOW_SECONDS = 4  # the app gives up on embeddings after 5
numbers = itertools.count(1)


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True).stdout


def start_copy() -> None:
    docker("build", "-q", "-t", NAME, str(API_DIR))
    env = {
        "OPENAI_API_KEY": "fake", "OPENAI_BASE_URL": f"{FAKE}/v1", "OTEL_EXPORTER_OTLP_ENDPOINT": FAKE,
        "DAILY_CLOUD_BUDGET_USD": "1000", "SPEND_FILE": "/data/spend.json", "CLIENT_IP_HEADER": "CF-Connecting-IP",
        "EMBED_MODEL": EMBED_MODEL, "OLLAMA_URL": OLLAMA,
    }
    docker(
        "run", "-d", "--name", NAME, "--network", "host", "--memory", "512m", "--memory-swap", "512m", "--read-only",
        "--tmpfs", "/data:uid=10001", "--cap-drop", "ALL", *(x for k, v in env.items() for x in ("-e", f"{k}={v}")), NAME,
        "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", API.rsplit(":", 1)[1], "--no-access-log",
    )


def copy_usage() -> tuple[float, int]:
    """CPU seconds used so far, and the highest memory use in MiB."""
    cpu, peak = docker("exec", NAME, "sh", "-c", "head -1 /sys/fs/cgroup/cpu.stat; cat /sys/fs/cgroup/memory.peak").splitlines()
    return int(cpu.split()[1]) / 1e6, int(peak) // 2**20


def process_cpu(pid: int) -> float:
    fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


async def chat(client: httpx2.AsyncClient, question: str) -> dict:
    n = next(numbers)
    result = {"error": "no done event"}
    start = time.perf_counter()
    body = {"messages": [{"role": "user", "content": f"{question} ({n})"}]}  # the number keeps Ollama from reusing work
    ip = f"10.{n >> 16 & 255}.{n >> 8 & 255}.{n & 255}"  # a new visitor every time, or the rate limit would stop the test
    try:
        async with client.stream("POST", f"{API}/api/chat", json=body, headers={"CF-Connecting-IP": ip}) as response:
            if response.status_code != 200:
                return {"error": f"HTTP {response.status_code}"}
            event = ""
            async for line in response.aiter_lines():
                if line.startswith("event: "):
                    event = line[7:]
                    if event == "sources":
                        result["search"] = time.perf_counter() - start
                    elif event == "done":
                        result["total"] = time.perf_counter() - start
                        del result["error"]
                elif event == "token" and "first_word" not in result:
                    result["first_word"] = time.perf_counter() - start
                    result["added"] = result["first_word"] - float(json.loads(line[6:])["t"])
                elif event == "error" and line:
                    result["error"] = line
    except httpx2.HTTPError as e:
        result["error"] = type(e).__name__
    return result


async def watch(client: httpx2.AsyncClient, site: str, stop: asyncio.Event, seen: dict) -> None:
    """Every second: is the public site up, how long would its search wait for Ollama, does the copy use embeddings?"""
    async def timed(request) -> float:
        start = time.perf_counter()
        try:
            (await request).raise_for_status()
        except httpx2.HTTPError:
            return float("inf")
        return time.perf_counter() - start

    slow = 0
    while True:
        jobs = [timed(client.post(f"{OLLAMA}/api/embed", json={"model": EMBED_MODEL, "input": f"probe {time.time()}", "keep_alive": -1}, timeout=10))]
        if site:
            jobs.append(timed(client.get(f"{site}/api/health", timeout=10)))
        times = await asyncio.gather(*jobs)
        seen["ollama"].append(times[0])
        seen["site"].extend(times[1:])
        slow = slow + 1 if max(times) > TOO_SLOW_SECONDS else 0
        if slow == 2:
            stop.set()
        await asyncio.sleep(1)


def percentile(values: list[float], p: float) -> float:
    return sorted(values)[min(len(values) - 1, int(len(values) * p))] if values else float("nan")


async def level(client, visitors: int, seconds: float, stop: asyncio.Event, seen: dict, fake_pid: int) -> dict:
    questions = itertools.cycle([question for question, _ in TUNE + TEST])
    results: list[dict] = []
    for values in seen.values():
        values.clear()
    begin = time.perf_counter()
    cpu, own, fake = copy_usage()[0], time.process_time(), process_cpu(fake_pid)

    async def visitor(i: int) -> None:
        await asyncio.sleep(2 * i / visitors)  # people don't all arrive in the same instant
        while time.perf_counter() - begin < seconds and not stop.is_set():
            results.append(await chat(client, next(questions)))

    await asyncio.gather(*(visitor(i) for i in range(visitors)))
    took = time.perf_counter() - begin
    after, peak = await asyncio.to_thread(copy_usage)
    good = [r for r in results if "error" not in r]
    get = lambda key, p: round(percentile([r[key] for r in good], p), 2)  # noqa: E731
    return {
        "visitors": visitors, "chats": len(results), "errors": len(results) - len(good),
        "error_kinds": sorted({r["error"] for r in results if "error" in r}), "chats_per_s": round(len(good) / took, 1),
        "search_p50": get("search", 0.5), "search_p95": get("search", 0.95),
        "added_p50": get("added", 0.5), "added_p95": get("added", 0.95),
        "first_word_p50": get("first_word", 0.5), "first_word_p95": get("first_word", 0.95), "total_p95": get("total", 0.95),
        "api_cpu_pct": round(100 * (after - cpu) / took), "api_peak_mib": peak,
        "tester_cpu_pct": round(100 * (time.process_time() - own) / took), "fake_cpu_pct": round(100 * (process_cpu(fake_pid) - fake) / took),
        "ollama_probe_max": round(max(seen["ollama"], default=0), 2), "site_max": round(max(seen["site"], default=0), 2),
    }


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--visitors", type=int, nargs="+", default=[1, 10, 25, 50, 100, 200, 400])
    parser.add_argument("--seconds", type=float, default=15)
    parser.add_argument("--watch", default="", metavar="URL")
    args = parser.parse_args()

    fake = subprocess.Popen([sys.executable, "-m", "uvicorn", "loadtest.fake_openai:app", "--port", FAKE.rsplit(":", 1)[1], "--log-level", "warning"], cwd=API_DIR)
    try:
        start_copy()
        limits = httpx2.Limits(max_connections=None, max_keepalive_connections=None)
        async with httpx2.AsyncClient(limits=limits, timeout=60) as client:
            for _ in range(60):
                try:
                    if (await client.get(f"{API}/api/health")).json()["embeddings"]:
                        break
                except httpx2.HTTPError:
                    pass
                await asyncio.sleep(1)
            else:
                sys.exit("The copy didn't start with embeddings. Is Ollama running with bge-m3?")
            stop, seen = asyncio.Event(), {"ollama": [], "site": []}
            watcher = asyncio.create_task(watch(client, args.watch.rstrip("/"), stop, seen))
            for visitors in args.visitors:
                print(json.dumps(await level(client, visitors, args.seconds, stop, seen, fake.pid)), flush=True)
                if stop.is_set():
                    print("Stopped early: the watched site or Ollama took too long twice in a row.")
                    break
                await asyncio.sleep(3)
            watcher.cancel()
            lost = subprocess.run(["docker", "logs", NAME], capture_output=True, text=True)
            print("times the copy fell back to keyword search:", (lost.stdout + lost.stderr).count("Embeddings unavailable"))
    finally:
        subprocess.run(["docker", "rm", "-f", NAME], capture_output=True)
        subprocess.run(["docker", "rmi", NAME], capture_output=True)
        fake.terminate()


if __name__ == "__main__":
    asyncio.run(main())
