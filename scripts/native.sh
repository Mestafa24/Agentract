#!/usr/bin/env bash
# Alternative for Linux x86-64 / WSL 2 if Docker Desktop is unavailable.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
[[ "$(uname -m)" == x86_64 ]] || { echo 'Requires Linux x86-64'; exit 1; }
for cmd in python3.12 node npm; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd. See docs/WSL.md"; exit 1; }
done
node -e 'let [v,n]=process.versions.node.split(".").map(Number);if(v<22 || (v===22&&n<12))throw Error("Use Node 22.12+ or 24")'
mkdir -p .native
python_bin="$(command -v python3.12)"
export FOUNDRY_SOLC="$PWD/.native/solc"
export PATH="$PWD/.native/venv/bin:$PWD/contracts/node_modules/.bin:$PATH"
if [[ "${1:-}" != "--cached" ]]; then
  "$python_bin" -m venv .native/venv
  python -m pip install -q -r requirements.txt
  python -m pip check
  python scripts/solc.py "$FOUNDRY_SOLC"
  (cd contracts && npm ci --ignore-scripts --no-audit --no-fund && forge test --offline)
  (cd frontend && npm ci --no-audit --no-fund && npm run build)
fi
export NO_PROXY=127.0.0.1,localhost
export RPC=http://127.0.0.1:8545 OLLAMA_URL=http://127.0.0.1:11434
unset NODE_A NODE_B NODE_C RELAY AGENT
python - <<'PY'
import socket
for port in [8545,8101,8102,8103,8110,8120,8080]:
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        try:s.bind(('127.0.0.1',port))
        except OSError as e:raise SystemExit(f"Local port {port} unavailable: {e}")
PY
LAB_ROOT="$(mktemp -d "$PWD/.native/lab.XXXXXX")"
export LAB_ROOT
pids=()
cleanup() {
  for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
  wait || true
  for role in a b c relayer direct owner; do rm -f "$LAB_ROOT/$role/key"; done
}
trap cleanup EXIT
trap 'exit 130' INT TERM
anvil --host 127.0.0.1 --chain-id 31337 --silent >"$LAB_ROOT/anvil.log" 2>&1 &
pids+=("$!")
python -m backend.deploy
service() {
  NODE="$1" python -m uvicorn "backend.$2:app" --host 127.0.0.1 --port "$3" >"$LAB_ROOT/$1.log" 2>&1 &
  pids+=("$!")
}
service a validator 8101
service b validator 8102
service c validator 8103
service relay relayer 8110
service inference agent 8120
service ui api 8080
echo "Logs: $LAB_ROOT"
python - <<'PY'
import urllib.request as url,time
for port in [8101,8102,8103,8110,8120,8080]:
    path="api/health" if port==8080 else "health"
    for _ in range(60):
        try:
            with url.urlopen(f"http://127.0.0.1:{port}/{path}",timeout=2) as r:
                if r.status==200:break
        except OSError:pass
        time.sleep(.5)
    else: raise SystemExit(f"Service on {port} failed. Check its log.")
PY
if [[ "${1:-}" == "--check" || "${2:-}" == "--check" ]]; then
  CHAIN_TESTS=1 python -m pytest -q
  exit
fi
echo 'Open http://localhost:8080 • Ctrl+C stops this temporary chain.'
wait -n
