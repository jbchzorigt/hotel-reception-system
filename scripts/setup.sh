#!/usr/bin/env bash
set -euo pipefail

echo "==> Copying .env.example files (won't overwrite existing) ..."
[ -f .env ] || cp .env.example .env
[ -f apps/api/.env ] || cp apps/api/.env.example apps/api/.env
[ -f apps/web/.env ] || cp apps/web/.env.example apps/web/.env

echo "==> Starting infrastructure (postgres, redis) ..."
docker compose up -d db redis

echo "==> Done. Next: set up backend (apps/api) and frontend (apps/web)."
echo "    See README.md for run instructions."
