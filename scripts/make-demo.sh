#!/usr/bin/env sh
# Rebuild the demo report from source: four versions of the simulated invoice
# agent, each gated against the one before. Deterministic, no API key needed.
set -eu
DB="${1:-demo/agentcheck.db}"
OUT="${2:-web/public/data}"
rm -rf "$OUT"
agentcheck demo --db "$DB" --export "$OUT"
