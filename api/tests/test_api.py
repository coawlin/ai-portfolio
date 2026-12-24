import json

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def events(body: str) -> list[tuple[str, dict | list]]:
    out = []
    for block in body.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["ok"] is True
    assert r.json()["chunks"] > 0


def test_chat_streams_protocol_in_order():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    names = [e for e, _ in events(r.text)]
    assert names[:2] == ["sources", "meta"]
    assert names[-1] == "done"
    assert set(names[2:-1]) == {"token"}


def test_chat_cites_retrieved_sections():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "How can I contact Coaw?"}]})
    sent = events(r.text)
    assert sent[0][1][0] == {"n": 1, "title": "About Coaw Lin › Contact", "source": "about.md"}
    answer = "".join(data["t"] for name, data in sent if name == "token")
    assert "[1]" in answer and "coawlin@gmail.com" in answer


def test_chat_without_a_match_sends_no_sources():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "zebra quokka"}]})
    assert events(r.text)[0] == ("sources", [])


def test_chat_rejects_bad_input():
    assert client.post("/api/chat", json={"messages": []}).status_code == 422
    assert client.post("/api/chat", json={"messages": [{"role": "system", "content": "x"}]}).status_code == 422
    assert client.post("/api/chat", json={"messages": [{"role": "assistant", "content": "x"}]}).status_code == 422


def test_long_answers_are_accepted_as_history_but_long_questions_are_not():
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "x" * 5000}]
    assert client.post("/api/chat", json={"messages": [*history, {"role": "user", "content": "hi"}]}).status_code == 200
    assert client.post("/api/chat", json={"messages": [{"role": "user", "content": "x" * 5000}]}).status_code == 422
