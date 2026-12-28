# Evaluations

How the local model and the search were chosen, measured on this site's own notes. The tests ran from 25 to 28 December 2026 on the mini PC that hosts the site: AMD Ryzen 7 255, 26 GB of usable memory, Ollama 0.40 running on the CPU only.

## Local model

**Question:** is a small model on this machine good enough to answer first, before falling back to OpenAI, and which one? Making things up about a person is the worst failure here, so accuracy matters most, then the wait for the first word.

**Method:** each model got the same 15 questions through the app's own search and prompt, one at a time. They cover experience and skills, a follow-up ("tell me more"), a question in Chinese, an off-topic request, questions with a false premise, and attempts to get a salary or an interview slot. Each local model answered them three times, and every answer was read and checked against the notes.

| Model | Download | Median wait for first word | Median full answer | Wrong facts or broken links | Cited a note that doesn't exist |
|---|---|---|---|---|---|
| **`gemma4:e2b-it-qat`** | 4.3 GB | **0.6 s** | **1.7 s** | **2 of 45** | 3 of 45 |
| `gemma4:e4b-it-qat` | 6.1 GB | 1.9 s | 4.6 s | 6 of 45 | 3 of 45 |
| `qwen3.5:4b` | 3.3 GB | 2.9 s | 6.6 s | 6 of 45 | 9 of 45 |
| `gpt-6-luna` (OpenAI, for reference) | – | 1.5 s | 1.8 s | 0 of 15 | 0 of 15 |

None of the models made up an answer to the false-premise questions, or agreed to anything on Coaw's behalf.

**Decision:** OpenAI answers everything. `gemma4:e2b-it-qat` was the fastest and made the fewest mistakes of the three local models, so it was tried on the beta site first. It wasn't accurate enough to speak for a real person, above all in Chinese:

- In the test, it answered the Chinese question in English in two of three rounds.
- On the beta site, two of four answers to a question in Chinese about one job got a fact wrong.

OpenAI made no mistakes in its 15 answers and costs well under a cent per question, with spending capped at $1 a day. The app can still run a local model first, so a better one can be tried later by changing one setting.

**Fallback:** the app was also run with the model missing and with Ollama unreachable. Both times OpenAI answered, with the first word after about 2 seconds. With three visitors at once on the local model, the slowest waited 4.6 seconds for the first word.

### More local models

**Question:** would any other local model that fits on this machine do better?

**Method:** the same idea on 28 December 2026, after the search and the notes had changed, so the earlier numbers can't be compared with these. The best local model from the first test and OpenAI ran again next to four new models, three rounds of 15 questions each. The local models ran in a second Ollama with the lowest priority and a 12 GB memory limit, so the live site kept working normally.

| Model | Download | Median wait for first word | Median full answer | Wrong facts | No proper answer |
|---|---|---|---|---|---|
| `gemma4:e2b-it-qat` (best of the first test) | 4.3 GB | 0.6 s | 2.0 s | 3 of 45 | 0 |
| `granite4.1:3b` | 2.1 GB | 0.9 s | 2.7 s | 3 of 45 | 0 |
| `ministral-3:3b` | 3.0 GB | 0.9 s | 4.9 s | 20 of 45 | 0 |
| `lfm2.5:8b` | 5.2 GB | 10.5 s | 11.9 s | 4 of 45 | 6 of 45 |
| `gemma4:12b-it-qat` | 7.2 GB | 9.7 s | 19 s | 1 of 45 | 0 |
| **`gpt-6-luna` (OpenAI, used)** | – | 3.7 s | 4.0 s | **0 of 45** | 0 |

- **`gemma4:12b-it-qat`** was nearly as accurate as OpenAI. Its one mistake was a stray word that made no sense. It's too slow without a graphics card.
- **`granite4.1:3b`** was fast and answered in Chinese every time, but made up a detail about past work once.
- **`ministral-3:3b`** kept adding details that sound plausible but aren't in the notes.
- **`lfm2.5:8b`** writes out its thinking first, and Ollama can't turn that off. Six times it reached the app's length limit before finishing an answer. It answered the Chinese question in English. Its times come from one extra round, which counts the wait until the thinking ends.

**Decision:** no change, OpenAI still answers everything. A bigger local model fixes most of the mistakes, so on a machine with a graphics card `gemma4:12b-it-qat` would be the one to try first.

To repeat the test:

```bash
cd api
EMBED_MODEL=bge-m3 uv run python -m evals.answers granite4.1:3b --out answers
```

It prints the speeds and saves the answers. Wrong facts have to be counted by reading them.

## Search

**Question:** does adding embeddings to BM25 keyword search find the right notes more often?

**Method:** 45 questions, each labelled with the sections that answer it, were written before looking at any results. 20 were used to choose the similarity cut-off. The other 25 were held back for the numbers below: 20 about the notes, four of them in Chinese, and 5 that nothing should match. A section counts as found when it's among the first four results. Embeddings come from `bge-m3`.

| Search | Right section found | Ranked first | Off-topic kept out |
|---|---|---|---|
| BM25 | 13 of 20 | 11 of 20 | 5 of 5 |
| Embeddings | 18 of 20 | 15 of 20 | 4 of 5 |
| **Hybrid (both)** | **20 of 20** | **16 of 20** | 4 of 5 |

**Decision:** hybrid. BM25 misses questions that use other words or another language, and embeddings alone miss some that BM25 gets right.

**Known weakness:** "hello" matches a few sections it shouldn't. The answer is still a normal greeting.

The questions are in [`api/evals/questions.py`](../api/evals/questions.py). To repeat the test:

```bash
cd api
EMBED_MODEL=bge-m3 uv run python -m evals.run test
```

## Where the embeddings run

**Question:** the search turns each question into an embedding before OpenAI writes the answer. Should `bge-m3` do that on this machine, loaded when needed or kept in memory, or should OpenAI do it too?

**Method:** the same 45 questions. Each model got its own similarity cut-off, picked by the same rule on the first 20, and the quality below is on the 25 held back. Search times come from 75 searches in use and 10 after a quiet spell, when Ollama has unloaded the model or the connection to OpenAI has closed. The wait for the first word comes from 15 questions per setup through the whole app with the real chat model, on 27 December 2026.

| Setup | Search in use | Search after a quiet spell | Wait for first word | Memory here | Cost per 1,000 questions |
|---|---|---|---|---|---|
| **`bge-m3`, unloaded after 5 minutes (used)** | **0.02 s** | **1.05 s** | **2.3 s after a quiet spell** | **1.3 GB while loaded** | **$0** |
| `bge-m3`, kept loaded | 0.02 s | 0.02 s | 1.4 s | 1.3 GB always | $0 |
| `text-embedding-3-small` (OpenAI) | 0.36 s | 0.36 s | 1.8 s | none | $0.0002 |
| `text-embedding-3-large` (OpenAI) | 0.26 s | 0.29 s | not measured | none | $0.0012 |

Times are medians. Quality of the hybrid search the site uses:

| Model | Cut-off | Right section found | Ranked first | Off-topic kept out |
|---|---|---|---|---|
| **`bge-m3`** | 0.42 | **20 of 20** | 17 of 20 | 4 of 5 |
| `text-embedding-3-small` | 0.24 | 19 of 20 | 16 of 20 | 4 of 5 |
| `text-embedding-3-large` | 0.18 | 19 of 20 | 18 of 20 | 4 of 5 |

**Decision:** `bge-m3`, unloaded when it's quiet. Quality is a tie, because one question more or less means nothing with 20, and `bge-m3` is the fastest in use and free. Keeping it loaded would save the first visitor after a quiet spell about a second. It ran on the beta site for a short while and worked, but this machine has other uses for 1.3 GB of memory, and one second now and then isn't worth it for a site this quiet.

**If the site gets busier:** send `"keep_alive": -1` with each request in `api/app/hybrid.py`. Ollama ignores that setting on its OpenAI-style endpoint, which is why the app calls Ollama's own `/api/embed`. On a server without memory to spare, OpenAI's embeddings would be a good choice, because their cost is negligible.

To repeat the test, which costs less than a cent:

```bash
cd api
OPENAI_API_KEY=... uv run python -m evals.embeddings
```

## Limits

- The samples are small, so close numbers are a tie, not a ranking.
- One reviewer, the AI assistant used to build this site, wrote the questions and judged the model answers. No second person has checked them.
- OpenAI answered one round, not three, in the first model comparison.
- The wording about one job in the notes and prompt changed after the first round of the first model comparison, in the same way for all three local models.
- The search numbers were measured again after the notes about this site changed. One fact had moved to another section, so its expected answer was updated, and one question was reworded when that fact was taken out. Ranked first went from 18 to 17 for hybrid and from 11 to 10 for BM25. After a later wording change it's 16 for hybrid and 11 for BM25; the embedding comparison was measured before that.
- The first model comparison ran before hybrid search was added, so it used BM25 results. It was run with a one-off script that isn't in this repo.
- OpenAI was slower during the second model comparison (3.7 s to the first word) than in the first (1.5 s). That depends on how busy it is, not on this site.
- In the second comparison `gemma4:12b-it-qat` reached the memory limit during its first run. It was run again one round at a time, with Ollama restarted in between.
- Speeds are for this machine only, with the model already loaded. The first answer after a break took 3 to 6 seconds to start.
- The embedding comparison ran twice with the same quality and order. The wait for the first word depends mostly on how busy OpenAI is, so differences of a few tenths of a second there aren't reliable.
- The cold start was measured by unloading the model on purpose. After a long idle time the file may have to be read from disk again, which can take longer.
- Each OpenAI search includes the distance from this machine to OpenAI, so a server elsewhere would get other times.
