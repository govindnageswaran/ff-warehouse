#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# Cron runs with a minimal environment and does not read ~/.zshrc,
# so uv and npm must be put on PATH explicitly or the job fails silently.
export PATH="$HOME/.local/bin:$PATH"
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"

[ -f .env ] && source .env

echo "[$(date)] ingest"
uv run python ingest/sleeper.py
uv run python ingest/nflverse.py

echo "[$(date)] snapshot (must run before build)"
cd ff_warehouse
uv run dbt snapshot

echo "[$(date)] build + test"
uv run dbt build

echo "[$(date)] refresh evidence sources"
cd ../reports
npm run sources

echo "[$(date)] done"