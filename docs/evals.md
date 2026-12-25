# Evaluations

How the local model and the search were chosen, measured on this site's own notes. Both tests ran on 25 December 2026 on the mini PC that hosts the site: AMD Ryzen 7 255, 26 GB of usable memory, Ollama 0.40 running on the CPU only.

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

## Search

**Question:** does adding embeddings to BM25 keyword search find the right notes more often?

**Method:** 45 questions, each labelled with the sections that answer it, were written before looking at any results. 20 were used to choose the similarity cut-off. The other 25 were held back for the numbers below: 20 about the notes, four of them in Chinese, and 5 that nothing should match. A section counts as found when it's among the first four results. Embeddings come from `bge-m3`.

| Search | Right section found | Ranked first | Off-topic kept out |
|---|---|---|---|
| BM25 | 13 of 20 | 10 of 20 | 5 of 5 |
| Embeddings | 18 of 20 | 15 of 20 | 4 of 5 |
| **Hybrid (both)** | **20 of 20** | **17 of 20** | 4 of 5 |

**Decision:** hybrid. BM25 misses questions that use other words or another language, and embeddings alone miss some that BM25 gets right.

**Known weakness:** "hello" matches a few sections it shouldn't. The answer is still a normal greeting.

The questions are in [`api/evals/questions.py`](../api/evals/questions.py). To repeat the test:

```bash
cd api
EMBED_MODEL=bge-m3 uv run python -m evals.run test
```

## Limits

- The samples are small, so close numbers are a tie, not a ranking.
- One reviewer, the AI assistant used to build this site, wrote the questions and judged the model answers. No second person has checked them.
- OpenAI answered one round, not three.
- The wording about one job in the notes and prompt changed after the first round, in the same way for all three local models.
- The search numbers were measured again after the notes about this site changed. One fact had moved to another section, so its expected answer was updated, and one question was reworded when that fact was taken out. Ranked first went from 18 to 17 for hybrid and from 11 to 10 for BM25.
- The model comparison ran before hybrid search was added, so it used BM25 results.
- The model comparison was run with a one-off script that isn't in this repo.
- Speeds are for this machine only, with the model already loaded. The first answer after a break took 3 to 6 seconds to start.
