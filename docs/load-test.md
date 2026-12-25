# Load test

**Question:** how many visitors can chat at once before the app itself slows them down?

**Answer:** about 100 who never pause, or 39 chats a second. Up to there, the app adds 0.2 seconds or less to nearly every answer. The first limit is the embedding model, which handles about 40 questions a second on this machine.

**The traffic was synthetic and the model was fake.** No real visitors took part and OpenAI was never called.

## Method

Measured on 25 December 2026 on the mini PC that hosts the site (AMD Ryzen 7 255, 26 GB of usable memory), against a temporary copy of the API with production's 512 MB memory limit. The search was real, including `bge-m3` in Ollama on the CPU. The fake model waited a random 1.1 to 2.6 seconds before its first word, the range seen in ten chats with the real one.

Each synthetic visitor sent a question, waited for the whole answer and asked the next one at once, for 15 seconds per row. "Added by the app" is the wait for the first word minus the fake model's own wait.

## Results

| Visitors at once | Chats per second | Added by the app, median | Added by the app, 95th percentile | Wait for first word, 95th percentile | API processor use (100% = one core) | Failed |
|---|---|---|---|---|---|---|
| 1 | 0.5 | 0.03 s | 0.10 s | 2.6 s | 2% | 0 of 8 |
| 10 | 4 | 0.03 s | 0.04 s | 2.6 s | 11% | 0 of 72 |
| 25 | 10 | 0.03 s | 0.05 s | 2.5 s | 22% | 0 of 176 |
| 50 | 20 | 0.03 s | 0.07 s | 2.6 s | 40% | 0 of 354 |
| **100** | **39** | **0.10 s** | **0.21 s** | **2.6 s** | **79%** | **0 of 688** |
| 125 | 42 | 0.43 s | 0.56 s | 3.0 s | 82% | 0 of 749 |
| 150 | 42 | 0.88 s | 1.12 s | 3.5 s | 87% | 0 of 760 |
| 200 | 42 | 2.05 s | 2.19 s | 4.6 s | 88% | 0 of 817 |
| 400 | 73 | 0.21 s | 5.26 s | 7.3 s | 93% | 0 of 1,299 |

- **From 100 to 200 visitors**, chats per second stop growing and the extra time is spent queueing for embeddings.
- **At 400**, some searches passed the app's 5-second limit, 99 of them in all. The app then answers from keyword search alone for 30 seconds at a time. That is faster, but [finds the right notes less often](evals.md#search), so the 73 isn't a better result.
- **The next limit is close behind:** the API runs in one process and was already using most of one core.
- **Memory** peaked at 115 MB of the 512 MB allowed.

The levels from 50 to 200 come from a second run. The first run also measured 50, 100 and 200, with nearly the same results.

## What this doesn't show

- **OpenAI under load.** Its speed, errors and rate limits weren't tested, and could well be reached first.
- **The spending cap.** It was raised for the test. The real one is $1 a day, or roughly 12,000 answers at $0.00008 each, which 39 chats a second would use up in about five minutes.
- **The network and the web page.** Requests went straight to the API, skipping Cloudflare, Traefik and the Next.js server.
- **Long use.** Each level lasted 15 seconds, so slow problems such as memory leaks wouldn't show.
- **Real conversations.** Every chat was a single question. A follow-up can need a second search.
- **The per-visitor rate limit.** Every question came from a new made-up address so that the limit wouldn't stop the test.

The test programs ran on the same machine and used up to 45% of one core, so they competed a little with the API. Real visitors also read before asking again: if each asked one question every 30 seconds, 39 a second would be about 1,200 people. That is arithmetic, not something this test measured.

## If it ever needs to handle more

Batch or cache the question embeddings first, since that's the first limit. After that, more API processes would help, but the rate limit and spending cap are counted inside one process and would have to move to a shared store such as Redis.

## Repeat it

It needs Docker, and Ollama with `bge-m3`. The live site shares Ollama, so its searches slow down during the test. `--watch` stops the test if the site or Ollama takes over 4 seconds twice in a row.

```bash
cd api
uv run python -m loadtest.run --watch https://beta.coawlin.dev
```
