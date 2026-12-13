# syntax=docker/dockerfile:1.7
# One image: the CLI, the read-only API and the web report.

FROM python:3.13-slim AS py
RUN pip install --no-cache-dir "uv>=0.11,<0.12"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev
ENV PATH="/opt/venv/bin:$PATH"

# Rebuild the demo runs from source, so the image never ships a stale report.
FROM py AS demo
COPY examples ./examples
COPY scripts ./scripts
RUN sh scripts/make-demo.sh /app/demo/agentcheck.db /app/demo/data

FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY web ./
COPY --from=demo /app/demo/data ./public/data
RUN npm run build

FROM python:3.13-slim
RUN useradd --create-home --uid 10001 agentcheck
WORKDIR /app
COPY --from=py /opt/venv /opt/venv
COPY --from=py /app/src ./src
COPY examples ./examples
COPY --from=demo /app/demo/agentcheck.db ./demo/agentcheck.db
COPY --from=web /web/dist ./web/dist
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    AGENTCHECK_DB=/app/demo/agentcheck.db \
    AGENTCHECK_WEB=/app/web/dist \
    PORT=7860
USER agentcheck
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health')"
CMD ["sh", "-c", "agentcheck serve --host 0.0.0.0 --port ${PORT}"]
