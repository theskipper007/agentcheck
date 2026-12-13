#!/usr/bin/env sh
# Rebuild the demo report from source: four versions of the simulated invoice
# agent, each gated against the one before. Deterministic, no API key needed.
set -eu
DB="${1:-demo/agentcheck.db}"
OUT="${2:-web/public/data}"
rm -f "$DB"
mkdir -p "$(dirname "$DB")"
for v in v1.0 v1.1 v2.0 v2.1; do
  # v1.1 and v2.0 fail the gate on purpose; the demo shows what that looks like.
  agentcheck run examples/invoice/suite.yaml --agent-version "$v" --runs 5 --db "$DB" > /dev/null || true
done
rm -rf "$OUT"
agentcheck export "$OUT" --db "$DB"
