#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose --profile ai up -d --no-deps ollama
for i in {1..40}; do
  if docker compose --profile ai exec -T ollama ollama list >/dev/null 2>&1; then break; fi
  sleep 1
done
docker compose --profile ai exec -T ollama ollama pull qwen2.5:1.5b
docker compose --profile ai exec -T ollama ollama list

echo "Model ready. Select Local AI in the dashboard to test inference."
