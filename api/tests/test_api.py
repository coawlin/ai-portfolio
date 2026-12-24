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


def test_chat_streams_protocol_in_order():
    r = client.post("/api/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    names = [e for e, _ in events(r.text)]
    assert names[:2] == ["sources", "meta"]
    assert names[-1] == "done"
    assert set(names[2:-1]) == {"token"}


def test_chat_rejects_bad_input():
    assert client.post("/api/chat", json={"messages": []}).status_code == 422
    assert client.post("/api/chat", json={"messages": [{"role": "system", "content": "x"}]}).status_code == 422
