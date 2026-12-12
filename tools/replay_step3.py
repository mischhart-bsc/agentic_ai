"""Check the Step-3 code against REAL runs: replay a finished run through the current code, without Ollama and Docker.

For every seed the recorded model answers (text + tool calls, or the error Ollama raised) are played back as the model,
and the recorded sandbox results (exit code, stdout, stderr, plots) as Docker. The current code rebuilds the dialogue,
executes the tool calls, computes the tool metrics and evaluates the version. Then it is compared with the recording:

    dialogue   every message the model received in turn n must be exactly what was sent in the original run
    result     exit code, error category, facts, funnel depth, plots, report quality, tool metrics must be equal

So a change in the code that alters the loop, the history, the tool checks or the scoring shows up here on real data.
Runs made with an older prompt still replay: the recorded first message is used as the prompt.
Tool-metric keys that the recording does not have yet (added later, e.g. "grounded") are reported, not compared.

Run:  python tools/replay_step3.py T2_3b/jan_1              one run
      python tools/replay_step3.py                          every Step-3 run
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import config  # noqa: E402
import step3_tools as s3  # noqa: E402
from src import runner  # noqa: E402
from src.experiment import Experiment, load, unit_dir  # noqa: E402
from src.trace import Case  # noqa: E402

REAL_RUN = subprocess.run
COMPARE = ("exit_code", "error_category", "fact_score", "fact_score_partial", "funnel_depth", "n_plots",
           "results_json_found", "results_json_strict", "code_found")


def _last_attempt(entries, level):
    mine = [e for e in entries if e.get("version") == level]
    starts = [i for i, e in enumerate(mine) if e["kind"] == "version_start"]
    return mine[starts[-1]:] if starts else mine


def _turns(mine):
    """Per LLM call: (llm entry, what happened right after it: 'error' entry, rejected-call entry or None)."""
    out = []
    for i, e in enumerate(mine):
        if e["kind"] != "llm":
            continue
        nxt = next((x for x in mine[i + 1:] if x["kind"] in ("llm", "error", "tool", "tool_loop_end")), None)
        raised = None
        if nxt and nxt["kind"] == "error":
            raised = nxt
        elif nxt and nxt["kind"] == "tool" and nxt.get("arguments") is None and not e.get("tool_calls"):
            raised = nxt                                   # Ollama rejected the call (HTTP 500)
        out.append((e, raised))
    return out


def replay_seed(case_dir, cond, setup, tools, shims, tmp):
    level = cond["level"]
    entries = [json.loads(l) for l in (case_dir / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    mine = _last_attempt(entries, level)
    turns = _turns(mine)
    execs = [e for e in mine if e["kind"] == "exec"]
    old = json.loads((case_dir / level / "result.json").read_text(encoding="utf-8"))
    problems, seen = [], []

    def fake_chat(run, messages, tools_sent, label="llm_call", **kw):
        n = len(seen)
        seen.append(messages)
        if n >= len(turns):
            problems.append(f"turn {n + 1}: the current code asks the model once more than the original run")
            raise RuntimeError("replay: no recorded answer")
        rec, raised = turns[n]
        if rec["messages"] != messages:
            problems.append(f"turn {n + 1}: the messages sent differ from the original run")
        run.log("llm", **{k: rec.get(k) for k in ("label", "model", "seed", "seconds", "finish_reason", "prompt_tokens",
                                                   "completion_tokens", "response", "tools", "tool_calls")},
                messages=messages)
        if raised is not None:
            if raised["kind"] == "error":
                raise {"TimeoutError": TimeoutError}.get(raised.get("error_type"), RuntimeError)(raised.get("error"))
            # the original error text, rebuilt from the logged detail ("rejected by Ollama: <text after 'Error code: '>")
            raise RuntimeError("Error code: " + (raised.get("detail") or "").split("rejected by Ollama: ", 1)[-1])
        return rec.get("response") or "", [dict(c) for c in rec.get("tool_calls") or []]

    calls = {"n": 0}

    def fake_docker(cmd, **kw):
        if cmd[0] != "docker":
            return REAL_RUN(cmd, **kw)
        i = calls["n"]
        calls["n"] += 1
        if i >= len(execs):
            problems.append(f"run_python call {i + 1}: not in the original run")
            return subprocess.CompletedProcess(cmd, 1, "", "replay: no recorded execution")
        rec = execs[i]
        src = case_dir / level / "calls" / f"{i + 1:02d}_run_python" / "outputs"
        dst = Path(next(a for a in cmd if a.endswith(":/outputs")).rsplit(":/outputs", 1)[0])
        if src.is_dir():
            for f in src.iterdir():
                shutil.copy2(f, dst / f.name)
        return subprocess.CompletedProcess(cmd, rec["exit_code"], rec.get("stdout") or "", rec.get("stderr") or "")

    exp = Experiment(cond["id"], level, {"generate": "replay"}, [old["seed"]], data_context=cond.get("data_context"),
                     runner_shims=shims, person="replay", root=tmp, tool_setup=setup,
                     compare_with=cond.get("compare_with"))
    prompt = turns[0][0]["messages"][0]["content"] if turns else ""
    with mock.patch.object(s3, "chat_tools", side_effect=fake_chat), \
            mock.patch.object(runner.subprocess, "run", side_effect=fake_docker):
        new = s3.run_tools(Case(exp, old["seed"]), prompt, level, tools, shims=shims,
                           max_iter=setup["max_iter"], max_checks=setup["max_checks"] or 1,
                           repeat_hint=bool(setup.get("repeat_hint")))
    if len(seen) != len(turns):
        problems.append(f"{len(seen)} model turns, original {len(turns)}")
    if calls["n"] != len(execs):
        problems.append(f"{calls['n']} executions, original {len(execs)}")
    for k in COMPARE:
        if old.get(k) != new.get(k):
            problems.append(f"{k}: original {old.get(k)!r}, now {new.get(k)!r}")
    ro, rn = (old.get("report") or {}).get("overall"), (new.get("report") or {}).get("overall")
    if ro != rn:
        problems.append(f"report quality: original {ro}, now {rn}")
    to, tn = old.get("tool_use") or {}, new.get("tool_use") or {}
    for k in sorted(set(to) | set(tn)):
        if k in to and to[k] != tn.get(k):
            problems.append(f"tool_use.{k}: original {to[k]!r}, now {tn.get(k)!r}")
    added = {k: tn[k] for k in tn if k not in to}
    return problems, added, new


def replay_run(unit_id):
    m = load(unit_id)
    cond = json.loads((config.EXPERIMENTS_DIR / m["condition"] / "condition.json").read_text(encoding="utf-8"))
    setup = cond["tool_setup"]
    tools = json.loads((config.EXPERIMENTS_DIR / m["condition"] / "prompts" / "tools.txt").read_text(encoding="utf-8"))
    ok = True
    with tempfile.TemporaryDirectory() as tmp:
        for case_dir in sorted(unit_dir(unit_id).glob("s*")):
            if not (case_dir / cond["level"] / "result.json").exists():
                continue
            problems, added, new = replay_seed(case_dir, cond, setup, tools, bool(cond.get("runner_shims")), tmp)
            ok &= not problems
            extra = f"   (new: {', '.join(f'{k}={v}' for k, v in added.items())})" if added else ""
            print(f"  {case_dir.name}: " + ("identical" if not problems else "DIFFERENT") + extra)
            for p in problems:
                print(f"      - {p}")
    return ok


if __name__ == "__main__":
    ids = sys.argv[1:] or sorted(f"{d.parent.name}/{d.name}" for d in config.EXPERIMENTS_DIR.glob("*/*")
                                 if (d / "run.json").exists() and json.loads(
                                     (d.parent / "condition.json").read_text(encoding="utf-8")).get("tool_setup"))
    results = {}
    for uid in ids:
        print(uid)
        results[uid] = replay_run(uid)
    print("\nOK - every replayed run gives the same dialogue and result" if all(results.values())
          else "PROBLEM - see DIFFERENT above")
    sys.exit(0 if all(results.values()) else 1)
