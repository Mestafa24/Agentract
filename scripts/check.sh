#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

docker compose exec -T -e CHAIN_TESTS=1 console python -m pytest -q