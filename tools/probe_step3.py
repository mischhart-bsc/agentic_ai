"""Live check before a long Step-3 run: ONE seed with the full T5 tool set (run_python, submit_results, check_results)
against the real Ollama and Docker, in a temporary folder (nothing is kept, no condition is created).

It checks the mechanics that failed on 2026-12-02, not the quality of the analysis:
    1. the model calls the tools natively (tool_calls field), at least one valid run_python call
    2. no executed script calls submit_results(...) or check_results(...) as a Python function   (failure 2)
    3. a script printed a RESULTS_JSON line, i.e. the model could see its values                  (failure 1)
    4. if the model submitted: at least 80 % of the submitted values appeared in the printed output (no invented numbers)
A seed may still fail at the analysis itself (a pandas error the loop does not fix): that is the model, not the code,
and does not fail the probe. Exit code 0 = start the real runs; 1 = stop and look at the output.

Run:  python tools/probe_step3.py              (about 2-6 minutes)
      python tools/probe_step3.py --seed 102
"""
import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project folder: config.py, src/

import config  # noqa: E402
import step3_tools as s3  # noqa: E402
from src.experiment import Experiment  # noqa: E402
from src.schema import data_schema  # noqa: E402
from src.tools import schemas  # noqa: E402
from src.trace import Case  # noqa: E402

TOOLS = ["run_python", "submit_results", "check_results"]
IN_CODE = re.compile(r"\b(submit_results|check_results)\s*\(")

ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=101)
args = ap.parse_args()

tools = schemas(TOOLS)
prompt = s3.build_prompt("3b", TOOLS, 6, 1).replace("{SCHEMA}", data_schema())
with tempfile.TemporaryDirectory() as tmp:
    exp = Experiment("P_probe", "3b", {"generate": prompt}, [args.seed], data_context="schema", runner_shims=True,
                     person="probe", root=tmp, tool_setup={"tools": TOOLS}, compare_with="B4_strong")
    print(f"model {config.MODEL}, digest {exp.manifest['model_digest'] or 'NOT FOUND (is Ollama running?)'}; "
          f"seed {args.seed}, tools {', '.join(TOOLS)}")
    r = s3.run_tools(Case(exp, args.seed), prompt, "3b", tools, shims=True, max_iter=6, max_checks=1)
    t = r["tool_use"]
    entries = [json.loads(l) for l in (exp.dir / f"s{args.seed}" / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    runs = [e for e in entries if e["kind"] == "tool" and e["name"] == "run_python" and e["status"] == "ok"]
    codes = [json.loads(e["arguments"])["code"] for e in runs]
    finished = [e.get("stdout") or "" for e in entries if e["kind"] == "exec" and e.get("exit_code") == 0]

    print("\nWhat happened, turn by turn:")
    for e in entries:
        if e["kind"] == "tool":
            print(f"  {e['stage']}: {e['name']} -> {e['status']}" + (f", exit {e['exit_code']}" if e["name"] == "run_python"
                                                                       and e["status"] == "ok" else ""))
        elif e["kind"] == "llm" and not e.get("tool_calls"):
            print(f"  {e['stage']}: text answer: {(e.get('response') or '').strip()[:120]!r}")
    print(f"  ended by: {t['ended_by']}; facts {r['fact_score']:.0%}, funnel depth {r['funnel_depth']}/8")

    checks = [
        ("native tool calls, a valid run_python call", bool(runs)),
        ("no script calls submit_results/check_results as a function", not any(IN_CODE.search(c) for c in codes)),
        # only judged if a script finished at all; a seed that never gets a script to run is a model failure
        ("a finished script printed RESULTS_JSON (the model could see its values)",
         not finished or any("RESULTS_JSON" in s for s in finished)),
        ("submitted values come from the printed output (>= 80 %)",
         t["grounded"] is None or t["grounded"] >= 0.8),
    ]
    print("\nChecks:")
    for name, ok in checks:
        print(f"  [{'ok' if ok else 'FAIL'}] {name}")
    if not t["submitted"]:
        print("  (note: the model did not call submit_results in this seed - allowed, but watch it in the runs)")
    failed = [n for n, ok in checks if not ok]
    if not runs:
        print("\nPROBLEM: no valid run_python call - the remaining checks say nothing. See the turns above.")
    elif not finished:
        print("\nNote: no script finished in this seed (analysis errors) - try another seed: --seed 102")
    print("\nOK - mechanics work, start the runs" if not failed else f"\nSTOP - {len(failed)} check(s) failed, see above")
    sys.exit(0 if not failed else 1)
