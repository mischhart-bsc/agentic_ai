"""Step 3: tool use. The model gets tools as function descriptions (src/tools.py) and calls them itself.

The task, the data schema and the sandbox are those of B4_strong (prompt step1_baseline_v2, --schema, --shims):
only the hand-over changes. Instead of answering with a ```python block, the model calls run_python(code=...).
A tool run generates new code (it does not reflect on a frozen v1), so it has no base run; it is compared with
the condition named by --compare-with (default B4_strong).

    3a  one LLM turn: the model calls the tools, they are executed, the model never sees the result
        -> how often are tools called correctly?
    3b  loop: every tool result goes back to the model, it fixes its script itself, at most --max-iter turns
        -> recovery rate after errors, turns until success

A tool call whose arguments are not valid JSON is a model error, wherever it is caught: by src/tools.py (status
bad_json) or already by Ollama, which then answers HTTP 500 instead of returning the call (rejected_tool_call). Both
count as an invalid call; a seed without any valid call gets the error category invalid_tool_call (not an
infrastructure failure, so it stays in the score).

Run:  python step3_tools.py --exp T1_3a --level 3a --change "B4 setup, code handed over by the tool run_python, no feedback"
      python step3_tools.py --exp T2_3b --level 3b --max-iter 6 --change "T1 + loop: tool results go back, max 6 turns"
      python step3_tools.py --exp T3_submit --level 3b --tools run_python,submit_results --change "T2 + submit_results"
      python step3_tools.py --exp T4_d8 --level 3b --tools run_python,submit_results --distractors 8 --change "T3 + 8 useless tools"
      python step3_tools.py --exp T5_check --level 3b --tools run_python,submit_results,check_results --max-checks 1 --change "T3 + 2c check as a tool"
      python step3_tools.py --exp T6_submit_hint --level 3b --tools run_python,submit_results --repeat-hint --change "T3 + note when run_python fails with the same error as the run before"
      ./tools/run_step3_t3_t5.sh      T3, T5, T4 one after the other, then analyze.py
      (same command again = resume your unfinished run; an existing condition takes level and tools from its
       condition.json, a further run needs --repeat)

The version folder of a seed is named after the level (s101/3a/, s101/3b/); every run_python call has its own
folder below it (calls/01_run_python/ ...). Tool metrics: result.json "tool_use" (src/tool_metrics.py).
"""
import argparse
import json
import re

import config
from src.evaluate import INVALID_CALL, evaluate_version, summary_line
from src.experiment import Experiment, change_missing, parse_seeds
from src.llm import chat_tools
from src.schema import data_schema
from src.tool_metrics import tool_metrics
from src.tools import SAME_ERROR_HINT, ToolBox, schemas
from src.trace import Case

LEVELS = ("3a", "3b")
PROMPT_FILE = "step3_tools_v1"
V2 = (config.ROOT / "prompts" / "step1_baseline_v2.txt").read_text(encoding="utf-8")


def _v2_results_lines():
    """The output requirements of step1_baseline_v2 (B4), word for word: from 'Print your findings' up to the line
    before 'Answer with ...'. Taken from the file, so T1/T2 cannot drift away from B4 by a typo."""
    lines = V2.splitlines()
    start = next(i for i, l in enumerate(lines) if l.startswith("- Print your findings"))
    stop = next(i for i, l in enumerate(lines) if l.startswith("Answer with"))
    return "\n".join(lines[start:stop]).rstrip()


# The requirements on the SCRIPT are those of B4 in every Step-3 condition: the script prints the report and the
# RESULTS_JSON line, so the model sees its computed values. Everything about submit_results / check_results goes into
# the tool instructions below, never into the script requirements. Two failed attempts on 2026-12-02 (runs deleted,
# docs/changes.md): (1) the print lines were replaced by the submit instruction -> nothing printed, invented numbers;
# (2) the submit instruction stood in the script requirements -> scripts called submit_results(...) as a Python
# function (NameError) and built the report as long string literals for it (SyntaxError).
RESULTS_PRINT = _v2_results_lines()

TOOLS_3A = ("Do not answer with text. Call the tool run_python exactly once with the complete script as the argument "
            "`code`. The script runs in a sandbox (Python 3.11, no network); you will not see its output.")
TOOLS_3B = ("Run your script with the tool run_python (argument `code`: the complete script). Every call starts a fresh "
            "Python process, so each script must load the data itself. After each call you see the exit code, the "
            "printed output, any error and the saved plots. If the script fails or the output is incomplete, fix it "
            "and call run_python again. You have at most {max_iter} turns.")
TOOLS_NOT_IN_CODE = ("{names} {verb} that you call yourself, like run_python; {they} not exist inside the Python "
                     "script, so never call {them} from the code.")
TOOLS_CHECK = ("Before you finish you may call check_results (at most {max_checks} time(s)) with the values of your printed "
               "RESULTS_JSON line to check them against an independent computation; it says per key only supported, "
               "refuted or missing.")
END_SUBMIT = ("When the script has run successfully and printed the RESULTS_JSON line, finish by calling the tool "
              "submit_results: as `results` the values of the printed RESULTS_JSON line, as `report` the report text "
              "your script printed. Copy both from the printed output; do not compute or write them again.")
END_TEXT = ("When the script has run successfully and printed the RESULTS_JSON line, reply with one short sentence "
            "and no tool call.")


def build_prompt(level, tool_names, max_iter, max_checks):
    """The generate prompt for this setup (still with {SCHEMA}); every part is fixed text, so it is hashed."""
    template = (config.ROOT / "prompts" / f"{PROMPT_FILE}.txt").read_text(encoding="utf-8")
    if level == "3a":
        howto = TOOLS_3A
    else:
        howto = TOOLS_3B.format(max_iter=max_iter)
        extra = [n for n in ("check_results", "submit_results") if n in tool_names]
        if extra:
            many = len(extra) > 1
            howto += " " + TOOLS_NOT_IN_CODE.format(names=" and ".join(extra), verb="are tools" if many else "is a tool",
                                                    they="they do" if many else "it does", them="them" if many else "it")
        if "check_results" in tool_names:
            howto += " " + TOOLS_CHECK.format(max_checks=max_checks)
        howto += " " + (END_SUBMIT if "submit_results" in tool_names else END_TEXT)
    # the same script requirements (B4) for every tool set: only the tool instructions differ between T conditions
    return template.replace("{RESULTS_INSTRUCTIONS}", RESULTS_PRINT).replace("{TOOL_INSTRUCTIONS}", howto)


def _assistant_message(text, calls, turn):
    """The model's turn as it goes back into the history. A call without id gets one; arguments that are not valid
    JSON are sent back as '{}' (Ollama rejects a history it cannot parse); the tool answer names the error."""
    out = []
    for i, c in enumerate(calls):
        c["id"] = c.get("id") or f"call_{turn}_{i}"
        try:
            args = c["arguments"] if isinstance(json.loads(c["arguments"] or "{}"), dict) else "{}"
        except (json.JSONDecodeError, TypeError):
            args = "{}"
        out.append({"id": c["id"], "type": "function", "function": {"name": c.get("name") or "", "arguments": args}})
    return {"role": "assistant", "content": text or "", "tool_calls": out}


REJECTED = re.compile(r'invalid tool call arguments for "([^"]+)"')
REJECTED_FEEDBACK = ("Your tool call was rejected before it could run: the arguments of {name} were not valid JSON "
                     "({detail}). Call the tool again with valid JSON arguments.")


def rejected_tool_call(error):
    """(tool name, detail) if Ollama rejected the model's tool call because its arguments were not valid JSON
    (seen in T1_3a s101: HTTP 500 'llama-server returned invalid tool call arguments for "run_python": unexpected
    end of JSON input'). That is a malformed call of the MODEL, not an infrastructure failure: it is counted as a
    tool call with status bad_json. None for every other error."""
    m = REJECTED.search(str(error))
    return (m.group(1), str(error).split(": ", 1)[-1][:300]) if m else None


def run_tools(case, prompt, level, tools, shims=False, max_iter=6, max_checks=1, repeat_hint=False, prepare=None):
    """One seed: the tool loop -> evaluate the last executed script. Returns the result of this level.
    repeat_hint (T6): a note in the tool answer when run_python fails with the same error as the run before."""
    ver = case.version(level)
    box = ToolBox(ver, tools, shims=shims, max_checks=max_checks, repeat_hint=repeat_hint)
    turns = 1 if level == "3a" else max_iter
    ended_by, llm_error = "max_iter", None
    if prepare is not None:        # Step 4: one or more calls before the loop (the plan) that extend the prompt
        try:
            prompt = prepare(ver, prompt)
        except Exception as e:      # noqa: BLE001
            ver.log("error", stage="plan", error_type=type(e).__name__, error=str(e))
            turns, ended_by, llm_error = 0, "llm_error", type(e).__name__
    messages = [{"role": "user", "content": prompt}]
    turn = 0
    for turn in range(1, turns + 1):
        try:
            text, calls = chat_tools(ver, messages, tools, label=f"turn{turn}", seed=case.seed)
        except Exception as e:      # noqa: BLE001
            rejected = rejected_tool_call(e)
            if rejected:            # the model wrote a broken call: measured as bad_json, the loop goes on (3b)
                name, detail = rejected
                box.reject(name, "bad_json", f"rejected by Ollama: {detail}", turn)
                ended_by = "invalid_tool_call"
                if level != "3a":   # the error goes back like any tool error; there is no call id to answer
                    messages = messages + [{"role": "user",
                                            "content": REJECTED_FEEDBACK.format(name=name, detail=detail)}]
                    ended_by = "max_iter"
                    continue
                break
            # LLM call failed (timeout, connection lost, ...): record it, evaluate what exists
            ver.log("error", stage=f"turn{turn}", error_type=type(e).__name__, error=str(e))
            ended_by, llm_error = "llm_error", type(e).__name__
            break
        if not calls:
            ended_by = "no_tool_call" if turn == 1 else "text_answer"
            break
        messages = messages + [_assistant_message(text, calls, turn)]
        for c in calls:
            answer = box.execute(c, turn)
            messages = messages + [{"role": "tool", "tool_call_id": c["id"], "content": answer}]
        if box.submitted is not None:
            ended_by = "submit"
            break
        if level == "3a":
            ended_by = "single_turn"
    ver.log("tool_loop_end", ended_by=ended_by, turns=turn)
    ver.save("conversation.json", json.dumps(messages, indent=1, ensure_ascii=False))

    code, res = box.finalize()
    entries = [json.loads(l) for l in case.trace_file.read_text(encoding="utf-8").splitlines()]
    extra = {"tool_use": tool_metrics(entries, level)}
    if llm_error and res is None:
        return evaluate_version(ver, None, llm_error=llm_error, extra=extra)
    if res is None:
        res = {"exit_code": None, "stdout": "",
               "stderr": f"{INVALID_CALL}: every tool call was rejected (see tool_use.status)" if box.calls and all(c["status"] != "ok" for c in box.calls)
               else "no valid run_python call"}
    return evaluate_version(ver, code, res, extra=extra)


def tool_line(result):
    t = result["tool_use"]
    rec = {None: "-", True: "yes", False: "no"}[t["recovered"]]
    grounded = "" if t.get("grounded") is None else f", submitted values seen in output {t['grounded']:.0%}"
    grounded += f", same error again {t['same_error_repeats']}x" if t.get("same_error_repeats") else ""
    grounded += f" ({t['hints']} hints)" if t.get("hints") else ""
    return (f"   tools: {t['valid']}/{t['calls']} valid, {t['runs']} runs ({t['runs_failed']} failed), "
            f"recovered {rec}, turns {t['turns']}, ended by {t['ended_by']}{grounded}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. T1_3a")
    ap.add_argument("--level", choices=LEVELS, help="3a (no feedback) or 3b (loop); taken from an existing condition")
    ap.add_argument("--tools", default="run_python", help="comma-separated: run_python, submit_results, check_results")
    ap.add_argument("--distractors", type=int, default=0, help="add the first N useless tools (0-8)")
    ap.add_argument("--max-iter", type=int, default=6, help="3b: at most this many LLM turns per seed")
    ap.add_argument("--max-checks", type=int, default=1, help="check_results: at most this many calls per seed")
    ap.add_argument("--repeat-hint", action="store_true", help="3b: add a note to the tool answer when run_python fails "
                    "with the same error as the run before (T6)")
    ap.add_argument("--compare-with", default="B4_strong", help="condition this one is compared with (and whose "
                    "schema/shims setting is used)")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from the condition you compare with (required for a new one)")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from the one you compare with")

    cond_file = config.EXPERIMENTS_DIR / args.exp / "condition.json"
    if cond_file.exists():       # an existing condition: its setup wins, so a repetition cannot differ by accident
        cond = json.loads(cond_file.read_text(encoding="utf-8"))
        setup = cond.get("tool_setup") or {}
        args.level, args.compare_with = cond["level"], cond.get("compare_with") or args.compare_with
        tool_names, args.distractors = setup["tools"], setup["distractors"]
        args.max_iter, args.max_checks = setup["max_iter"], setup["max_checks"]
        args.repeat_hint = bool(setup.get("repeat_hint"))
    elif not args.level:
        ap.error("--level is required for a new condition")
    else:
        tool_names = [t.strip() for t in args.tools.split(",") if t.strip()]
    if args.level == "3a" and set(tool_names) - {"run_python"}:
        ap.error("3a gives no feedback, so only run_python makes sense there (use 3b for more tools)")
    if args.level == "3a" and args.repeat_hint:
        ap.error("--repeat-hint needs the loop (3b): in 3a the model never sees a tool answer")
    if "run_python" not in tool_names:
        ap.error("run_python is required: it is the only way to execute code")

    ref_file = config.EXPERIMENTS_DIR / args.compare_with / "condition.json"
    if not ref_file.exists():
        raise SystemExit(f"--compare-with: condition {args.compare_with} not found")
    ref = json.loads(ref_file.read_text(encoding="utf-8"))
    use_schema, shims = ref["data_context"] == "schema", bool(ref.get("runner_shims"))

    tools = schemas(tool_names, args.distractors)
    template = build_prompt(args.level, tool_names, args.max_iter, args.max_checks)
    schema = data_schema() if use_schema else ""
    prompt = template.replace("{SCHEMA}", schema)
    prompts = {"generate": template, **({"schema": schema} if schema else {}),
               "tools": json.dumps(tools, indent=1)}
    setup = {"tools": tool_names, "distractors": args.distractors, "max_iter": 1 if args.level == "3a" else args.max_iter,
             "max_checks": args.max_checks if "check_results" in tool_names else 0}
    if args.repeat_hint:            # only when on: the setup (fingerprint) of T1-T5 stays exactly as it was
        setup["repeat_hint"] = True
        prompts["repeat_hint"] = SAME_ERROR_HINT     # the hint text is hashed like a prompt
    try:
        exp = Experiment(args.exp, args.level, prompts, parse_seeds(args.seeds),
                         data_context="schema" if use_schema else "blind", runner_shims=shims,
                         change=args.change, note=args.note, new_run=args.repeat,
                         tool_setup=setup, compare_with=args.compare_with)
    except ValueError as e:              # same condition id with different conditions: a refusal, not a crash
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: level {args.level}, tools {', '.join(t['function']['name'] for t in tools)}, "
          f"seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, args.level):
            print(f"s{seed} {args.level}  already done, skipped")
            continue
        result = run_tools(Case(exp, seed), prompt, args.level, tools, shims=shims,
                           max_iter=setup["max_iter"], max_checks=setup["max_checks"],
                           repeat_hint=bool(setup.get("repeat_hint")))
        print(summary_line(result))
        print(tool_line(result))
    exp.finish()
    print(f"\nDone: {exp.dir}")
