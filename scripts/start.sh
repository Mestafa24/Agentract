#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker info >/dev/null || { echo 'Start Docker Desktop and check WSL integration.'; exit 1; }
docker compose version
docker compose config -q
docker compose build anvil
docker compose up -d --wait --wait-timeout 180
echo 'Open http://localhost:8080 and select a scenario.'
