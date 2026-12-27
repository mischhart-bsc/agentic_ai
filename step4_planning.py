"""Step 4: planning. The model first writes a plan, then works on the task with the T2 tool loop.

    P1_plan_text    T2_3b + one call before the loop: a plan as free text, which is added to the task prompt

    python step4_planning.py --exp P1_plan_text --change "T2 + a free-text plan written before the loop"
    (same command again = resume your unfinished run; a further run needs --repeat)

Everything after the plan is T2: same task prompt, tool run_python, at most 6 turns, same seeds. The plan call is
logged with label "plan" in the version of the seed, so its tokens and time count towards the cost.
"""
import argparse

from src.evaluate import summary_line
from src.experiment import Experiment, change_missing, parse_seeds
from src.llm import chat
from src.schema import data_schema
from src.tools import schemas
from src.trace import Case

import config
import step3_tools as s3

LEVEL = "4a"
TOOLS = ["run_python"]
MAX_ITER = 6
PLAN_FILE = "step4_plan_v1"
FOLLOW = "\n\nYou wrote this plan for the task before. Follow it:\n\n"


def plan_prompt(task):
    return (config.ROOT / "prompts" / f"{PLAN_FILE}.txt").read_text(encoding="utf-8").replace("{TASK}", task)


def run_planned(case, prompt, tools, shims=False):
    """One seed: plan -> T2 loop with the plan in the prompt -> evaluate the last executed script."""
    def prepare(ver, task):
        plan = chat(ver, [{"role": "user", "content": plan_prompt(task)}], label="plan", seed=case.seed)
        ver.save("plan.md", plan)
        return task + FOLLOW + plan

    return s3.run_tools(case, prompt, LEVEL, tools, shims=shims, max_iter=MAX_ITER, prepare=prepare)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. P1_plan_text")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from T2_3b (required for a new condition)")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from T2_3b")

    tools = schemas(TOOLS)
    template = s3.build_prompt("3b", TOOLS, MAX_ITER, 1)          # the task prompt of T2, unchanged
    schema = data_schema()
    prompt = template.replace("{SCHEMA}", schema)
    prompts = {"generate": template, "schema": schema, "tools": str(tools),
               "plan": plan_prompt("{TASK}"), "follow": FOLLOW}
    try:
        exp = Experiment(args.exp, LEVEL, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat,
                         tool_setup={"tools": TOOLS, "distractors": 0, "max_iter": MAX_ITER, "max_checks": 0},
                         compare_with="T2_3b")
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: plan + tool loop, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, LEVEL):
            print(f"s{seed} {LEVEL}  already done, skipped")
            continue
        result = run_planned(Case(exp, seed), prompt, tools, shims=True)
        print(summary_line(result))
        print(s3.tool_line(result))
    exp.finish()
    print(f"\nDone: {exp.dir}")
