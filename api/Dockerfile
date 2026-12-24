# Production image for the chat API.
#   docker build -t portfolio-api api
#   docker run -p 8000:8000 -e OPENAI_API_KEY portfolio-api

FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
# Dependencies first, so changing the code doesn't reinstall them
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev

FROM python:3.12-slim
WORKDIR /app
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 10001 --no-create-home api
COPY --from=build /app/.venv ./.venv
COPY app ./app
COPY knowledge ./knowledge
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request as r; r.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"
# One worker on purpose: the rate limit and spending cap are counted in this process.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
