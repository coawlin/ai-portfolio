import pytest

from app.retrieval import Chunk, Retriever, load_chunks, tokenize

retriever = Retriever(load_chunks())


def test_every_section_has_a_title_and_text():
    for chunk in retriever.chunks:
        assert " › " in chunk.title
        assert chunk.text


def test_tokenize_drops_stopwords_and_plurals():
    assert tokenize("What are Coaw's LLMs on AWS?") == ["llm", "aws"]


def test_rare_terms_outrank_common_ones():
    r = Retriever([Chunk("a", "a.md", "python python"), Chunk("b", "b.md", "python kafka"), Chunk("c", "c.md", "python")])
    assert r.search("python kafka")[0].title == "b"


def test_no_match_returns_nothing():
    assert retriever.search("zebra quokka") == []


# The prompts the web app suggests (web/lib/profile.ts), plus a few a recruiter might type.
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("What has Coaw built with LLMs in production?", "Work Experience › Apple: LLM-powered AI agent"),
        ("Why would Coaw be a strong Forward Deployed Engineer?", "About Coaw Lin › Why hire him as a Forward Deployed Engineer"),
        ("What measurable impact has he delivered in recent roles?", "Work Experience › Keysight: cloud and platform engineering"),
        ("How does this portfolio chatbot work under the hood?", "Projects › This portfolio chatbot: how it works"),
        ("Give me a quick summary of Coaw's work experience.", "About Coaw Lin › Summary"),
        ("What projects has Coaw worked on?", "Projects › This portfolio chatbot: how it works"),
        ("What are Coaw's core technical skills?", "Skills › Core technical skills: languages and frameworks"),
        ("How did Coaw go from electrical engineering to AI?", "About Coaw Lin › Background: from electrical engineering to AI"),
        ("How can I get in touch with Coaw?", "About Coaw Lin › Contact"),
        ("Does he know Kubernetes?", "Skills › Cloud and infrastructure"),
        ("Where does he work now?", "Work Experience › JPMorgan Chase: Lead Software Engineer"),
    ],
)
def test_expected_section_is_retrieved(question, expected):
    assert expected in [c.title for c in retriever.search(question)]
