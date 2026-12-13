#!/usr/bin/env sh
# Static build for Vercel (or any static host): run the demo suite, export the
# report data, build the web app into web/dist. No API key, no server.
set -eu
if ! command -v uv >/dev/null 2>&1; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
  PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi
uv sync --frozen --no-dev --python 3.13
PATH="$PWD/.venv/bin:$PATH" sh scripts/make-demo.sh demo/agentcheck.db web/public/data
cd web && npm ci --no-audit --no-fund && npm run build
