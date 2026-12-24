"""Keyword retrieval (BM25) over the Markdown files in api/knowledge.

Each `##` section is one chunk, so a citation points at a whole titled section, e.g. "Skills › Cloud and infrastructure".
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"

# Standard BM25 constants: K1 limits how much repeating a word helps, B how much long sections are penalised.
K1 = 1.5
B = 0.75

# Common words, plus the ones that appear in nearly every question here ("Coaw", "he") and so say nothing about topic.
STOPWORDS = frozenset(
    "a about an and any are as at be been between but by can could did do does for from get give go had has have he her "
    "him his how i if in into is it its me my of on or our she so some tell that the their them there these they this "
    "to us was we were what when where which who why will with would you your coaw lin".split()
)


@dataclass(frozen=True)
class Chunk:
    title: str
    source: str
    text: str


def tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", re.sub(r"['’]s\b", "", text.lower()))
    # Dropping a plural "s" lets "LLMs" match "LLM"; "ss" and short words like "aws" are left alone.
    return [
        w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
        for w in words
        if w not in STOPWORDS
    ]


def load_chunks(directory: Path = KNOWLEDGE_DIR) -> list[Chunk]:
    chunks = []
    for path in sorted(directory.glob("*.md")):
        intro, *sections = re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.MULTILINE)
        page = intro.strip().removeprefix("# ")
        for section in sections:
            heading, _, body = section.partition("\n")
            chunks.append(Chunk(title=f"{page} › {heading.strip()}", source=path.name, text=body.strip()))
    if not chunks:
        raise RuntimeError(f"No knowledge sections found in {directory}")
    return chunks


class Retriever:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        # The title is counted twice, because a match there says more about a section than one in its text.
        self._counts = [Counter(tokenize(f"{c.title} {c.title} {c.text}")) for c in chunks]
        self._lengths = [sum(counts.values()) for counts in self._counts]
        self._avg_length = sum(self._lengths) / len(chunks)
        doc_freq = Counter(term for counts in self._counts for term in counts)
        # Rare terms weigh more than terms found in many sections.
        self._idf = {t: math.log(1 + (len(chunks) - df + 0.5) / (df + 0.5)) for t, df in doc_freq.items()}

    def search(self, query: str, k: int = 4) -> list[Chunk]:
        """Return up to k sections that share a term with the query, best first."""
        terms = set(tokenize(query))
        scored = [(self._score(terms, i), chunk) for i, chunk in enumerate(self.chunks)]
        hits = sorted((s for s in scored if s[0] > 0), key=lambda s: s[0], reverse=True)
        return [chunk for _, chunk in hits[:k]]

    def _score(self, terms: set[str], i: int) -> float:
        counts = self._counts[i]
        length_norm = K1 * (1 - B + B * self._lengths[i] / self._avg_length)
        return sum(self._idf[t] * counts[t] * (K1 + 1) / (counts[t] + length_norm) for t in terms if t in counts)
