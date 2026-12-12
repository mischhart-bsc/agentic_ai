#!/usr/bin/env bash
# Step 3: live probe, then T3, T5 and T4 one after the other, then the analysis. Run from the project folder with the
# venv active, Docker Desktop and Ollama running:
#
#     bash tools/run_step3_t3_t5.sh
#
# 1. tools/probe_step3.py: ONE seed with the full tool set in a temporary folder (2-6 min). If the mechanics fail
#    (tools called from inside the script, invented numbers, no native tool calls) the script stops HERE, before
#    an hour of runs.
# 2. T3 (submit), T5 (submit + check, builds on T3), T4 (submit + 8 useless tools, robustness test).
# 3. analyze.py
# Stops at the first error (set -e). Started again it resumes: finished seeds are skipped; a condition whose run is
# complete stops with "is complete" -> remove that line, or use --repeat for a further run.
# On a Mac, caffeinate keeps the machine awake.
set -euo pipefail
cd "$(dirname "$0")/.."

KEEP_AWAKE=""
command -v caffeinate >/dev/null && KEEP_AWAKE="caffeinate -i"

$KEEP_AWAKE python tools/probe_step3.py

$KEEP_AWAKE python step3_tools.py --exp T3_submit --level 3b --tools run_python,submit_results \
    --change "T2 + submit_results as the last tool call (script part unchanged; T2: json_strict 0/5)"

$KEEP_AWAKE python step3_tools.py --exp T5_check --level 3b --tools run_python,submit_results,check_results \
    --max-checks 1 --change "T3 + 2c fact check as tool check_results (max 1 call), compare with R3"

$KEEP_AWAKE python step3_tools.py --exp T4_d8 --level 3b --tools run_python,submit_results --distractors 8 \
    --change "T3 + 8 tools the task does not need (search_web, send_email, ...)"

python analyze.py
echo "Done: T3_submit, T5_check, T4_d8 + analysis (PERFORMANCE_LOG.md section 1c)"
