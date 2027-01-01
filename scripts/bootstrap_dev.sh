#!/usr/bin/env bash
set -euo pipefail

python3 --version
node --version

if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

.venv/bin/python -m pip install --upgrade pip
.venv/bin/pip install -r backend/requirements.txt

if [ ! -f ".env" ]; then
  cp .env.example .env
fi

if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
  (cd frontend && npm ci)
fi

echo "Bootstrap complete. Start stack with: docker compose up --build"
