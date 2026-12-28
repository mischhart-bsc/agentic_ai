#!/usr/bin/env bash
# Sets up everything for a local run (macOS / Linux) and checks it. Can be run again at any time.
#   bash tools/setup_local.sh            the team model (qwen3 4b)
#   bash tools/setup_local.sh qwen35     also the newer qwen3.5 4b (3.3 GB more)
# The Python environment is created outside the project (default ~/.venvs/agentic_ai), so iCloud does not sync it.
set -euo pipefail
cd "$(dirname "$0")/.."
VENV="${AGAI_VENV:-$HOME/.venvs/agentic_ai}"
step() { printf '\n== %s\n' "$1"; }
stop() { printf '\nSTOP: %s\n' "$1" >&2; exit 1; }

step "Docker"
command -v docker >/dev/null || stop "Docker is missing: install Docker Desktop (https://www.docker.com/products/docker-desktop/)"
docker info >/dev/null 2>&1 || stop "Docker Desktop is not running: start it and run this script again"
docker build -q -t agai-sandbox sandbox/
docker build -q -t agai-sandbox:py312 -f sandbox/Dockerfile.py312 sandbox/

step "Ollama"
command -v ollama >/dev/null || stop "Ollama is missing: install it (https://ollama.com/download)"
ollama list >/dev/null 2>&1 || stop "Ollama is not running: start the app and run this script again"
have() { ollama show "$1" >/dev/null 2>&1; }
have qwen3-4b-instruct-16k || { ollama pull qwen3:4b-instruct-2507-q4_K_M; ollama create qwen3-4b-instruct-16k -f Modelfile; }
if [ "${1:-}" = "qwen35" ]; then
  have qwen3.5-4b-16k || { ollama pull qwen3.5:4b-q4_K_M; ollama create qwen3.5-4b-16k -f Modelfile.qwen35; }
fi
ollama list

step "Python ($VENV)"
[ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q -r requirements.txt

step "Data"
[ -s data/stix_flarelist.csv ] || "$VENV/bin/python" tools/get_data.py
echo "$(($(wc -l < data/stix_flarelist.csv) - 1)) flares (expected 33076)"

step "Offline tests"
"$VENV/bin/python" tests/test_step5.py >/dev/null
"$VENV/bin/python" tests/test_step5_robust.py >/dev/null
"$VENV/bin/python" tests/test_step5_team.py >/dev/null
echo ok

step "Smoke test: model -> sandbox -> data"
"$VENV/bin/python" tools/smoke_test.py

printf '\nReady. Next:\n  source "%s/bin/activate"\n  python step5_team.py --exp M4_team --change "strategist with column meanings and follow-ups, critic after every analysis"\n' "$VENV"
