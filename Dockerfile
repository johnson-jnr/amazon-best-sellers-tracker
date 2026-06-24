FROM python:3.12-slim

WORKDIR /app

RUN pip install uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

RUN uv run crawl4ai-setup

COPY . .

CMD ["sh", "-c", "uv run aerich upgrade && uv run uvicorn main:app --host 0.0.0.0 --port $PORT"]
