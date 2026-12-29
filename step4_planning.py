"""Step 4: planning. The model first writes a plan, then works on the task with the T2 tool loop.

    P1_plan_text    T2_3b + one call before the loop: a plan as free text, which is added to the task prompt

    P2_plan_json    P1, but the plan is one JSON object {"steps": [{"step", "action", "columns"}]}

    P3_steps        P2, but every plan step is its own model call; code that ran is kept

    python step4_planning.py --exp P3_steps --stepwise --change "P2, but one model call per plan step"
    python step4_planning.py --exp P1_plan_text --change "T2 + a free-text plan written before the loop"
    python step4_planning.py --exp P2_plan_json --plan json --change "P1, but the plan is JSON instead of free text"
    (same command again = resume your unfinished run; a further run needs --repeat)

Everything after the plan is T2: same task prompt, tool run_python, at most 6 turns, same seeds. The plan call is
logged with label "plan" in the version of the seed, so its tokens and time count towards the cost.
With --plan json Ollama is set to JSON mode and plan_check.json records per seed whether the plan has the format.
An invalid plan is passed on unchanged: it is measured, not repaired.
"""
import argparse
import json

from src.evaluate import evaluate_version, summary_line
from src.experiment import Experiment, change_missing, parse_seeds
from src.llm import chat, chat_tools
from src.schema import data_schema
from src.tool_metrics import tool_metrics
from src.tools import ToolBox, schemas
from src.trace import Case

import config
import step3_tools as s3

LEVEL = "4a"
TOOLS = ["run_python"]
MAX_ITER = 6
MAX_STEPS = 10                 # P3: at most this many plan steps, then one fixed last step
TRIES = 3                      # P3: model calls per step before it is skipped
LAST_STEP = "Print the report and the RESULTS_JSON line exactly as the task requires, and save any plot still missing."
PLAN_FILES = {"text": "step4_plan_v1", "json": "step4_plan_v2"}
FOLLOW = "\n\nYou wrote this plan for the task before. Follow it:\n\n"


def plan_prompt(task, fmt="text"):
    return (config.ROOT / "prompts" / f"{PLAN_FILES[fmt]}.txt").read_text(encoding="utf-8").replace("{TASK}", task)


def check_plan(plan):
    """(valid, reason): is the plan one JSON object with a non-empty list of steps in the asked format?"""
    try:
        steps = json.loads(plan)["steps"]
    except json.JSONDecodeError:
        return False, "not JSON"
    except (KeyError, TypeError):
        return False, "no key 'steps'"
    if not isinstance(steps, list) or not steps:
        return False, "'steps' is not a non-empty list"
    for i, s in enumerate(steps, 1):
        if not (isinstance(s, dict) and isinstance(s.get("step"), int) and isinstance(s.get("action"), str) and s["action"]
                and isinstance(s.get("columns"), list) and all(isinstance(c, str) for c in s["columns"])):
            return False, f"step {i} does not have step (number), action (text), columns (list of names)"
    return True, "ok"


def make_plan(case, fmt):
    """The planning call, as a function of the run's version and the task prompt."""
    def prepare(ver, task):
        kw = {"response_format": {"type": "json_object"}} if fmt == "json" else {}
        plan = chat(ver, [{"role": "user", "content": plan_prompt(task, fmt)}], label="plan", seed=case.seed, **kw)
        ver.save("plan.json" if fmt == "json" else "plan.md", plan)
        if fmt == "json":
            valid, reason = check_plan(plan)
            ver.save("plan_check.json", json.dumps({"valid": valid, "reason": reason}))
            print(f"s{case.seed} plan: {'valid JSON' if valid else 'INVALID, ' + reason}")
        return task + FOLLOW + plan

    return prepare


def run_planned(case, prompt, tools, shims=False, fmt="text"):
    """One seed: plan -> T2 loop with the plan in the prompt -> evaluate the last executed script."""
    return s3.run_tools(case, prompt, LEVEL, tools, shims=shims, max_iter=MAX_ITER, prepare=make_plan(case, fmt))


def step_task():
    """The task of T2 without the tool instructions (those are in the step prompt)."""
    template = (config.ROOT / "prompts" / f"{s3.PROMPT_FILE}.txt").read_text(encoding="utf-8")
    return template.replace("{RESULTS_INSTRUCTIONS}", s3.RESULTS_PRINT).replace("{TOOL_INSTRUCTIONS}", "").rstrip()


def step_prompt():
    return (config.ROOT / "prompts" / "step4_step_v1.txt").read_text(encoding="utf-8")


def run_stepwise(case, prompt, task, tools, shims=False):
    """P3, one seed: the plan of P2 -> one call per step; new code is run behind the code that already worked."""
    ver = case.version(LEVEL)
    box = ToolBox(ver, tools, shims=shims)
    good, output, turn, ended_by, llm_error = "", "(nothing yet)", 0, "steps_done", None
    try:
        plan = make_plan(case, "json")(ver, prompt).split(FOLLOW, 1)[1]
        steps = [s["action"] for s in json.loads(plan)["steps"]][:MAX_STEPS] if check_plan(plan)[0] else []
        listed = "\n".join(f"{i}. {s}" for i, s in enumerate(steps, 1))
        for step in [*steps, LAST_STEP]:
            error = ""
            for _ in range(TRIES):
                turn += 1
                text = step_prompt()
                for key, value in (("TASK", task), ("PLAN", listed), ("CODE", good), ("OUTPUT", output),
                                   ("STEP", step), ("ERROR", error)):
                    text = text.replace("{" + key + "}", value)
                try:
                    _, calls = chat_tools(ver, [{"role": "user", "content": text}], tools, label=f"turn{turn}",
                                          seed=case.seed)
                except Exception as e:      # noqa: BLE001
                    rejected = s3.rejected_tool_call(e)
                    if not rejected:
                        raise
                    box.reject(rejected[0], "bad_json", f"rejected by Ollama: {rejected[1]}", turn)
                    error = "\n\nYour last tool call was not valid JSON."
                    continue
                if not calls:
                    error = "\n\nYou answered without calling run_python."
                    continue
                call = dict(calls[0])
                try:
                    new = json.loads(call["arguments"])["code"]
                    call["arguments"] = json.dumps({"code": f"{good}\n\n{new}".strip()})
                except (json.JSONDecodeError, KeyError, TypeError):
                    new = None                                  # ToolBox rejects and records it
                answer = box.execute(call, turn)
                if new and box.calls[-1]["exit_code"] == 0:
                    good, output = f"{good}\n\n{new}".strip(), box.last_run["res"]["stdout"][-2000:] or "(nothing)"
                    break
                error = f"\n\nYour last code for this step was:\n```python\n{new}\n```\nResult:\n{answer[-2000:]}"
    except Exception as e:          # noqa: BLE001 - LLM call failed: record it, evaluate what exists
        ver.log("error", stage=f"turn{turn}", error_type=type(e).__name__, error=str(e))
        ended_by, llm_error = "llm_error", type(e).__name__
    ver.log("tool_loop_end", ended_by=ended_by, turns=turn)
    code, res = box.finalize()
    entries = [json.loads(l) for l in case.trace_file.read_text(encoding="utf-8").splitlines()]
    extra = {"tool_use": tool_metrics(entries, LEVEL)}
    if res is None:
        if llm_error:
            return evaluate_version(ver, None, llm_error=llm_error, extra=extra)
        res = {"exit_code": None, "stdout": "", "stderr": "no valid run_python call"}
    return evaluate_version(ver, code, res, extra=extra)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. P1_plan_text")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from T2_3b (required for a new condition)")
    ap.add_argument("--plan", choices=sorted(PLAN_FILES), default="text", help="form of the plan: P1 text, P2 json")
    ap.add_argument("--stepwise", action="store_true", help="P3: one model call per plan step (plan is JSON)")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if args.stepwise:
        args.plan = "json"
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from T2_3b")

    tools = schemas(TOOLS)
    template = s3.build_prompt("3b", TOOLS, MAX_ITER, 1)          # the task prompt of T2, unchanged
    schema = data_schema()
    prompt = template.replace("{SCHEMA}", schema)
    prompts = {"generate": template, "schema": schema, "tools": str(tools),
               "plan": plan_prompt("{TASK}", args.plan), "follow": FOLLOW}
    setup = {"tools": TOOLS, "distractors": 0, "max_iter": MAX_ITER, "max_checks": 0}
    if args.plan == "json":                                       # only here, so P1 keeps its recorded conditions
        setup["plan_format"] = "json"
    if args.stepwise:
        setup.update(max_iter=TRIES, max_steps=MAX_STEPS, execution="steps")
        prompts.update(step=step_prompt(), step_task=step_task(), last_step=LAST_STEP)
    try:
        exp = Experiment(args.exp, LEVEL, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat,
                         tool_setup=setup, compare_with="T2_3b")
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: plan + tool loop, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, LEVEL):
            print(f"s{seed} {LEVEL}  already done, skipped")
            continue
        if args.stepwise:
            result = run_stepwise(Case(exp, seed), prompt, step_task().replace("{SCHEMA}", schema), tools, shims=True)
        else:
            result = run_planned(Case(exp, seed), prompt, tools, shims=True, fmt=args.plan)
        print(summary_line(result))
        print(s3.tool_line(result))
    exp.finish()
    print(f"\nDone: {exp.dir}")
