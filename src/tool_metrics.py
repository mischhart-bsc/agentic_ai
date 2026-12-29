"""Tool-use metrics of one Step-3 version, read from its trace (so analyze.py can recompute them for every run).

Per seed:
    turns              LLM calls of the loop
    calls / valid      tool calls in total / calls that passed the check (src/tools.py: parse_call)
    by_tool            {tool: {"calls", "valid"}}       -> reliability per tool
    status             {status: n}                      -> how calls fail (unknown_tool, bad_json, missing_arg, ...)
    runs / runs_failed run_python executions / of them with exit code != 0
    recovered          True: a run failed and a LATER run finished (exit 0); False: failed and never finished;
                       None: no run failed (nothing to recover from)
    turn_first_success turn of the first run with exit 0 (None if none)
    multi_call_turns   turns in which the model made 2+ tool calls
    distractor_calls   calls of tools the task does not need
    checks_used        check_results calls that were executed
    same_error_repeats failed run_python calls that ended with the same error as the run_python call right before
                       (src/tools.py: error_signature); counted for every run, with or without the T6 hint
    longest_error_streak  most run_python calls in a row that failed with the same error (0 if none failed)
    hints              T6: how often the same-error note was added to a tool answer
    submitted          the model called submit_results
    grounded           share of the submitted values (every number / text leaf of `results`) that appeared in the
                       printed output of a run_python call BEFORE the submit; None without a submit. Low = the model
                       submitted numbers it never saw (invented). Says nothing about whether the values are right.
    ended_by           submit / text_answer / max_iter / single_turn (3a) / no_tool_call / invalid_tool_call (3a: the
                       only call was rejected by Ollama, arguments not valid JSON) / llm_error
    code_in_text       a turn without tool call whose text holds a ```python block (the Step-1 habit)
    tool_call_as_text  a turn without tool call whose text looks like a tool call (template / parser problem)
"""
import json
import re
from collections import Counter

from src.tools import DISTRACTORS, error_signature


def _mine(entries, version):
    mine = [e for e in entries if e.get("version") == version]
    starts = [i for i, e in enumerate(mine) if e["kind"] == "version_start"]
    return mine[starts[-1]:] if starts else mine


NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _leaves(obj):
    """Every value of a (nested) results object; dict keys (the years) are not values."""
    if isinstance(obj, dict):
        for v in obj.values():
            yield from _leaves(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _leaves(v)
    elif not isinstance(obj, bool) and obj is not None:   # true/false can always be "found": not counted
        yield obj


def _seen(value, text, numbers):
    """A text value: it occurs in the output. A whole number: exactly this number was printed. A decimal: a printed
    number within rounding distance (4.1787 printed as 4.18 counts as seen)."""
    if isinstance(value, str):
        return value.strip() != "" and value.strip() in text
    if isinstance(value, (int, float)):
        if float(value).is_integer():
            return float(value) in numbers
        tol = max(0.005, 1e-3 * abs(value))
        return any(abs(n - value) <= tol for n in numbers)
    return False


def grounded_share(results, stdouts):
    """Share of the leaf values of results that occur in the printed outputs (see the module docstring)."""
    leaves = list(_leaves(results))
    if not leaves:
        return None
    text = re.sub(r"(?<=\d)[,'](?=\d{3}\b)", "", "\n".join(stdouts))     # 1,724 / 1'724 -> 1724
    numbers = [float(x) for x in NUMBER.findall(text)]
    return round(sum(_seen(v, text, numbers) for v in leaves) / len(leaves), 3)


def _submit_grounding(mine):
    """grounded_share of the last valid submit, against the stdout of every run before it."""
    submit = None
    for i, e in enumerate(mine):
        if e["kind"] == "tool" and e["name"] == "submit_results" and e["status"] == "ok":
            submit = i
    if submit is None:
        return None
    try:
        results = json.loads(mine[submit].get("arguments") or "{}").get("results")
    except (json.JSONDecodeError, AttributeError):
        return None
    stdouts = [e.get("stdout") or "" for e in mine[:submit] if e["kind"] == "exec"]
    return grounded_share(results, stdouts)


def _error_streaks(execs):
    """(same_error_repeats, longest_error_streak) over the executions in order."""
    repeats, streak, longest, last = 0, 0, 0, None
    for e in execs:
        sig = error_signature(e.get("stderr")) if e.get("exit_code") != 0 else None
        if sig and sig == last:
            repeats += 1
            streak += 1
        else:
            streak = 1 if sig else 0
        longest = max(longest, streak)
        last = sig
    return repeats, longest


def _turn(e):
    m = re.match(r"turn(\d+)", e.get("stage") or "")
    return int(m.group(1)) if m else None


def tool_metrics(entries, version):
    mine = _mine(entries, version)
    llm = [e for e in mine if e["kind"] == "llm" and e.get("label") != "plan"]   # turns of the loop, without the Step-4 plan
    tools = [e for e in mine if e["kind"] == "tool"]
    end = [e for e in mine if e["kind"] == "tool_loop_end"]
    by_tool = {}
    for t in tools:
        x = by_tool.setdefault(t["name"], {"calls": 0, "valid": 0})
        x["calls"] += 1
        x["valid"] += t["status"] == "ok"
    runs = [t for t in tools if t["name"] == "run_python" and t["status"] == "ok"]
    failed = [i for i, t in enumerate(runs) if t.get("exit_code") != 0]
    ok_turns = [_turn(t) for t in runs if t.get("exit_code") == 0]
    no_call = [e for e in llm if not e.get("tool_calls")]
    per_turn = Counter(_turn(t) for t in tools)
    repeats, longest = _error_streaks([e for e in mine if e["kind"] == "exec"])
    return {
        "turns": len(llm),
        "calls": len(tools),
        "valid": sum(t["status"] == "ok" for t in tools),
        "by_tool": by_tool,
        "status": dict(Counter(t["status"] for t in tools)),
        "runs": len(runs),
        "runs_failed": len(failed),
        "recovered": None if not failed else any(t.get("exit_code") == 0 for t in runs[failed[0] + 1:]),
        "turn_first_success": ok_turns[0] if ok_turns else None,
        "multi_call_turns": sum(n >= 2 for n in per_turn.values()),
        "distractor_calls": sum(t["name"] in DISTRACTORS for t in tools),
        "checks_used": sum(t["name"] == "check_results" and t["status"] == "ok" for t in tools),
        "same_error_repeats": repeats,
        "longest_error_streak": longest,
        "hints": sum(e["kind"] == "hint" for e in mine),
        "submitted": any(t["name"] == "submit_results" and t["status"] == "ok" for t in tools),
        "grounded": _submit_grounding(mine),
        "ended_by": end[-1].get("ended_by") if end else None,
        "code_in_text": any("```python" in (e.get("response") or "") for e in no_call),
        "tool_call_as_text": any(re.search(r"<tool_call>|\"name\"\s*:\s*\"(run_python|submit_results)\"",
                                           e.get("response") or "") for e in no_call),
    }


def tool_metrics_for_dir(version_dir):
    """tool_metrics() of an evaluated version folder (reads the trace.jsonl of its case); None if it has no tool calls."""
    trace = version_dir.parent / "trace.jsonl"
    if not trace.exists():
        return None
    entries = [json.loads(l) for l in trace.read_text(encoding="utf-8").splitlines()]
    m = tool_metrics(entries, version_dir.name)
    return m if m["turns"] and any(e["kind"] in ("tool", "tool_loop_end") for e in _mine(entries, version_dir.name)) else None
