"""Stands in for OpenAI and for the trace server during a load test, so it costs nothing and stores nothing.

An answer waits a random 1.1 to 2.6 seconds before its first word, the range the real model showed on the beta site.
The first word is that wait in seconds, so the load test can tell the model's time from the app's.
"""
import asyncio
import json
import random

WORDS = 40


async def app(scope, receive, send):
    if scope["type"] != "http":
        return
    while (await receive()).get("more_body"):
        pass
    if not scope["path"].endswith("/chat/completions"):  # traces
        await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"application/x-protobuf")]})
        await send({"type": "http.response.body", "body": b""})
        return

    async def event(data: dict, choices: list):
        chunk = {"id": "fake", "object": "chat.completion.chunk", "created": 0, "model": "fake", "choices": choices, **data}
        await send({"type": "http.response.body", "body": f"data: {json.dumps(chunk)}\n\n".encode(), "more_body": True})

    wait = random.uniform(1.1, 2.6)
    await asyncio.sleep(wait)
    await send({"type": "http.response.start", "status": 200, "headers": [(b"content-type", b"text/event-stream")]})
    for i in range(WORDS):
        await event({}, [{"index": 0, "delta": {"content": f"{wait:.4f} " if i == 0 else "word "}, "finish_reason": None}])
        await asyncio.sleep(0.005)
    await event({"usage": {"prompt_tokens": 500, "completion_tokens": WORDS, "total_tokens": 500 + WORDS}}, [])
    await send({"type": "http.response.body", "body": b"data: [DONE]\n\n"})
