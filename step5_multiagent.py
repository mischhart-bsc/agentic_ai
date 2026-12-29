"""Step 5: multi-agent. 5a: a fixed hand-off between three roles. 5b: a manager decides who works next.

    M2_manager (--wiring manager): the manager picks preparer / analyst / critic / finish and words the job, at most
    MAX_HANDOFFS times. Workers get only their job, not the whole task. The last script that ran is evaluated.

    python step5_multiagent.py --exp M2_manager --wiring manager --change "a manager decides instead of a fixed order"

    data preparer (run_python) -> analyst (run_python) -> critic (no tool) -> at most one revision by the analyst

    python step5_multiagent.py --exp M1_linear --change "three roles in a fixed order instead of one planning agent"
    (same command again = resume your unfinished run; a further run needs --repeat)

Every role starts a fresh conversation. What is handed over is the code that ran and its output (as in P3). The critic
gets no ground truth. If the revision never runs, the analyst's version from before the critique is evaluated.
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
import step4_planning as s4

LEVEL = "5a"
TOOLS = ["run_python"]
TRIES = 3                      # model calls per role until its code runs
PROMPTS = ("preparer", "analyst", "work", "critic")
MANAGER_PROMPTS = ("manager", "analyst_job", "preparer", "work", "critic")
MAX_HANDOFFS = 8               # 5b: decisions of the manager per seed
WORKERS = ("preparer", "analyst")
PREPARED = "The data preparer has already loaded and prepared the data."
NOT_PREPARED = "The data preparer failed, so nothing is loaded: load and prepare the data yourself first."


def read_prompt(name):
    return (config.ROOT / "prompts" / f"step5_{name}_v1.txt").read_text(encoding="utf-8")


def fill(template, **values):
    for key, value in values.items():
        template = template.replace("{" + key + "}", value)
    return template


class Team:
    def __init__(self, case, task, schema, tools, shims, level=LEVEL):
        self.case, self.task, self.schema, self.tools = case, task, schema, tools
        self.ver, self.level = case.version(level), level
        self.box = ToolBox(self.ver, tools, shims=shims)
        self.turn = 0

    def work(self, role, good, output, note="", job=None):
        """One role writes code behind `good`. Returns (code, output) of the run that finished, else None."""
        error = note
        for _ in range(TRIES):
            self.turn += 1
            name = "analyst_job" if job and role == "analyst" else role
            who = fill(read_prompt(name), DATA=PREPARED if good else NOT_PREPARED, SCHEMA=self.schema,
                       TASK=self.task, REQUIREMENTS=s3.RESULTS_PRINT)
            if job:
                who += f"\n\nYour job now, given by the manager: {job}"
            text = fill(read_prompt("work"), ROLE=who, CODE=good or "# nothing yet",
                        OUTPUT=output or "(nothing yet)", ERROR=error)
            self.ver.log("handoff", to=role, turn=self.turn)
            try:
                _, calls = chat_tools(self.ver, [{"role": "user", "content": text}], self.tools,
                                      label=f"turn{self.turn}", seed=self.case.seed)
            except Exception as e:      # noqa: BLE001
                rejected = s3.rejected_tool_call(e)
                if not rejected:
                    raise
                self.box.reject(rejected[0], "bad_json", f"rejected by Ollama: {rejected[1]}", self.turn)
                error = note + "\n\nYour last tool call was not valid JSON."
                continue
            if not calls:
                error = note + "\n\nYou answered without calling run_python."
                continue
            call = dict(calls[0])
            try:
                new = json.loads(call["arguments"])["code"]
                full = f"{good}\n\n{new}".strip()
                call["arguments"] = json.dumps({"code": full})
            except (json.JSONDecodeError, KeyError, TypeError):
                new, full = None, None                      # ToolBox rejects and records it
            answer = self.box.execute(call, self.turn)
            if new and self.box.calls[-1]["exit_code"] == 0:
                return full, self.box.last_run["res"]["stdout"][-3000:] or "(nothing)"
            error = note + f"\n\nYour last code was:\n```python\n{new}\n```\nResult:\n{answer[-2000:]}"
        return None

    def critique(self, code, output):
        """(approved, problems). An answer that cannot be read counts as approved and is recorded."""
        text = fill(read_prompt("critic"), TASK=self.task, CODE=code, OUTPUT=output)
        self.ver.log("handoff", to="critic", turn=self.turn)
        answer = chat(self.ver, [{"role": "user", "content": text}], label="critic", seed=self.case.seed,
                      response_format={"type": "json_object"})
        try:
            data = json.loads(answer)
            approved, problems = data["approved"] is True, [str(p) for p in data.get("problems") or []]
        except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
            self.ver.log("error", stage="critic", error_type="unreadable_critique", error=answer[:300])
            approved, problems = True, []
        self.ver.save("critique.json", json.dumps({"approved": approved, "problems": problems}, indent=2))
        print(f"s{self.case.seed} critic: {'approved' if approved else f'{len(problems)} problem(s)'}")
        return approved, problems


def run_linear(case, task, schema, tools, shims=False):
    """One seed: preparer -> analyst -> critic -> (revision) -> evaluate the final script."""
    team = Team(case, task, schema, tools, shims)
    ended_by, llm_error = "approved", None
    try:
        prepared = team.work("preparer", "", "") or ("", "")          # failed: the analyst starts from nothing
        done = team.work("analyst", *prepared)
        if done is None:
            ended_by = "analyst_failed"
        else:
            approved, problems = team.critique(*done)
            if not approved:
                kept = team.box.last_run
                previous = done[0][len(prepared[0]):].strip()
                note = (f"\n\nYour previous code was:\n```python\n{previous}\n```\nThe critic found these problems:\n- "
                        + "\n- ".join(problems) + "\nWrite your corrected code.")
                if team.work("analyst", *prepared, note=note):
                    ended_by = "revised"
                else:
                    team.box.last_run, ended_by = kept, "revision_failed"
    except Exception as e:          # noqa: BLE001 - LLM call failed: record it, evaluate what exists
        team.ver.log("error", stage=f"turn{team.turn}", error_type=type(e).__name__, error=str(e))
        ended_by, llm_error = "llm_error", type(e).__name__
    return finish(team, ended_by, llm_error)


def finish(team, ended_by, llm_error):
    """Evaluate the script that is left in the toolbox, for both wirings."""
    case = team.case
    team.ver.log("tool_loop_end", ended_by=ended_by, turns=team.turn)
    code, res = team.box.finalize()
    entries = [json.loads(l) for l in case.trace_file.read_text(encoding="utf-8").splitlines()]
    extra = {"tool_use": tool_metrics(entries, team.level)}
    if res is None:
        if llm_error:
            return evaluate_version(team.ver, None, llm_error=llm_error, extra=extra)
        res = {"exit_code": None, "stdout": "", "stderr": "no valid run_python call"}
    return evaluate_version(team.ver, code, res, extra=extra)


def decide(team, history, output, left):
    """(next, job) of the manager; next is None if the answer cannot be read."""
    text = fill(read_prompt("manager"), TASK=team.task, HISTORY="\n".join(history) or "(nothing yet)",
                OUTPUT=output or "(nothing yet)", LEFT=str(left))
    answer = chat(team.ver, [{"role": "user", "content": text}], label="manager", seed=team.case.seed,
                  response_format={"type": "json_object"})
    try:
        data = json.loads(answer)
        who, job = str(data["next"]).strip().lower(), str(data.get("job") or "")
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
        return None, answer[:200]
    return (who, job) if who in (*WORKERS, "critic", "finish") else (None, answer[:200])


def run_managed(case, task, schema, tools, shims=False):
    """One seed of 5b: the manager decides, the roles work, until "finish" or MAX_HANDOFFS."""
    team = Team(case, task, schema, tools, shims, level="5b")
    good, output, history, kept = "", "", [], None
    ended_by, llm_error = "max_handoffs", None
    try:
        for n in range(1, MAX_HANDOFFS + 1):
            who, job = decide(team, history, output, MAX_HANDOFFS - n + 1)
            print(f"s{case.seed} manager {n}: {who or 'unreadable'} - {job[:90]}")
            if who == "finish":
                ended_by = "finish"
                break
            if who is None:
                history.append(f"{n}. your answer could not be read")
            elif who == "critic":
                if not good:
                    history.append(f"{n}. critic: there is no code to check yet")
                    continue
                approved, problems = team.critique(good, output)
                history.append(f"{n}. critic: " + ("approved" if approved else "problems: " + " | ".join(problems)))
            else:
                done = team.work(who, good, output, job=job or "do your part of the task")
                if done:
                    good, output, kept = done[0], done[1], team.box.last_run
                history.append(f"{n}. {who}, job: {job} -> " + ("done" if done else "failed, its code did not run"))
    except Exception as e:          # noqa: BLE001
        team.ver.log("error", stage=f"turn{team.turn}", error_type=type(e).__name__, error=str(e))
        ended_by, llm_error = "llm_error", type(e).__name__
    if kept:
        team.box.last_run = kept
    return finish(team, ended_by, llm_error)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. M1_linear")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from P3_steps (required for a new condition)")
    ap.add_argument("--wiring", choices=("linear", "manager"), default="linear", help="5a fixed order, 5b manager")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from P3_steps")

    tools = schemas(TOOLS)
    schema = data_schema()
    task = s4.step_task()                                   # the same task text as P3
    prompts = {"step_task": task, "schema": schema, "tools": str(tools), **{n: read_prompt(n) for n in PROMPTS},
               "prepared": PREPARED, "not_prepared": NOT_PREPARED}
    setup = {"tools": TOOLS, "distractors": 0, "max_iter": TRIES, "max_checks": 0, "wiring": args.wiring}
    level, reference, run_seed = LEVEL, "P3_steps", run_linear
    if args.wiring == "manager":
        level, reference, run_seed = "5b", "M1_linear", run_managed
        setup["max_handoffs"] = MAX_HANDOFFS
        prompts = {"step_task": task, "schema": schema, "tools": str(tools), "prepared": PREPARED,
                   "not_prepared": NOT_PREPARED, **{n: read_prompt(n) for n in MANAGER_PROMPTS}}
    try:
        exp = Experiment(args.exp, level, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat,
                         tool_setup=setup, compare_with=reference)
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: {args.wiring}, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, level):
            print(f"s{seed} {level}  already done, skipped")
            continue
        result = run_seed(Case(exp, seed), task.replace("{SCHEMA}", schema), schema, tools, shims=True)
        print(summary_line(result))
        print(s3.tool_line(result))
    exp.finish()
    print(f"\nDone: {exp.dir}")
