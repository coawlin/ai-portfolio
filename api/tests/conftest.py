"""Tests never call a real model, even when the shell has a real API key."""
import os

for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "OPENAI_REASONING_EFFORT"):
    os.environ.pop(name, None)
