"""Step 5s: one agent in the harness of M4 (S1). Shows what the split into roles contributes.

    python step5_single.py --exp S1_single_v2 --change "M4 with one agent: one identity, one shared memory, checks its own work"
    (same command again = resume your unfinished run; a further run needs --repeat)

Same as M4: steps and their order, number of analyses and follow-ups, tries, checks in code, report, and the instructions of every
step (the texts of M4, only the sentence about the role is exchanged, see WORDING).
Different from M4:
    identity   one agent instead of strategist, analyst, critic and reporter
    memory     every call contains the earlier steps (its answers and the reported values); in M4 a role sees only its part
    check      the agent checks work it remembers writing; in M4 the critic sees only the result
The memory is limited by the context of the model (16k tokens): the oldest steps are dropped first (logged as "memory").
"""
import argparse
import json
import re

import config
import step5_robust as s5
import step5_team as m4
from src.evaluate import summary_line
from src.experiment import Experiment, change_missing, parse_seeds
from src.robust import EPILOGUE, LOADER, PLOT_HOOK, REPORT, STATE_HOOK
from src.trace import Case

LEVEL = "5s"
MAX_CHARS = 32000               # all messages of one call: at most 12k of 16k tokens (M4 traces: 2.7-4.1 characters per token)
# M4 text -> text for one agent. Nothing else in the instructions is changed.
WORDING = {
    "You are the strategist in a team that explores a dataset. You decide which analyses are worth doing. You do not write code.":
        "Step: decide which analyses are worth doing. Do not write code in this step.",
    "(already being answered by others, do not repeat it)": "(already being answered in other steps, do not repeat it)",
    "What the team found so far": "What you found so far",
    "You are the analyst in a team that explores a dataset. You write short Python code for ONE job.":
        "Step: write short Python code for ONE job.",
    "Background, the research question of the team:": "Background, the research question:",
    "the reporter writes about it later": "you write about it in a later step",
    "You are the critic in a team that explores a dataset. You check ONE analysis before it goes into the report. You do not write code.":
        "Step: check ONE of your analyses before it goes into the report. Do not write code in this step.",
    "what the analyst must change": "what you must change",
    "You are the reporter in a team that explores a dataset. You write one section of the report for a reader who does not see the code.":
        "Step: write one section of the report for a reader who does not see the code.",
    "You are the reporter in a team that explores a dataset. You write the summary of the report: the answer to the research question.":
        "Step: write the summary of the report: the answer to the research question.",
    "You are the critic in a team that explores a dataset. You check the summary of the report. You do not write code.":
        "Step: check the summary of your report. Do not write code in this step.",
    "The critic says:": "Your own check says:",
    "The critic found:": "Your own check found:",
}
STEPS = {"strategist": "choose analyses", "analyst": "code", "critic": "check", "reporter": "write"}


def one_agent(text):
    """input: text of M4 / output: the same text without roles."""
    for team, single in WORDING.items():
        text = text.replace(team, single)
    return text


def read_prompt(name):
    return one_agent(m4.read_prompt(name))


class Agent(m4.Team):
    level = LEVEL
    prompt = staticmethod(read_prompt)

    def __init__(self, case, prof, meaning, fixes=m4.PARTS):
        super().__init__(case, prof, meaning, fixes)
        base = (config.ROOT / "prompts" / "step5s_agent_v1.txt").read_text(encoding="utf-8")
        self.system = s5.fill(base, QUESTION=s5.QUESTION, PROFILE=self.describe(self.usable))
        self.memory, self.news = [], ""         # memory: [(step, answer)]; news: values reported since the last call

    def short(self, step, text):
        """The step as it is remembered: what it was about, without the long instructions."""
        about = re.search(r"^(?:Your job|The job|The question of this section): (.*)", text, re.M)
        return f"Step ({step}): " + (about.group(1) if about else text.splitlines()[0].removeprefix("Step: "))

    def ask(self, role, text, **kw):
        """One call with the memory. role is only the name of the step."""
        step, text = STEPS[role], one_agent(text)
        self.turn += 1
        seed = self.case.seed + (1000 * self.turn if "reseed" in self.fixes else 0)
        news, self.news = self.news, ""
        room, kept = MAX_CHARS - len(self.system) - len(text) - len(news), []
        for user, answer in reversed(self.memory):
            room -= len(user) + len(answer)
            if room < 0:
                break
            kept.insert(0, (user, answer))
        messages = [{"role": "system", "content": self.system}]
        for user, answer in kept:
            messages += [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]
        messages.append({"role": "user", "content": news + text})
        self.ver.log("step", to=step, turn=self.turn)
        self.ver.log("memory", stage=f"turn{self.turn}", steps=len(self.memory), dropped=len(self.memory) - len(kept))
        try:
            answer = s5.chat(self.ver, messages, label=f"turn{self.turn}", seed=seed, **kw)
        except Exception as e:      # noqa: BLE001 - as in M3 / M4: one retry
            self.ver.log("error", stage=f"turn{self.turn}", error_type=type(e).__name__, error=f"retried once: {e}")
            answer = s5.chat(self.ver, messages, label=f"turn{self.turn}", seed=seed + 1, **kw)
        entry = (news + self.short(step, text), answer)
        if step == "code" and self.memory and self.memory[-1][0].endswith(self.short(step, text)):
            entry = (self.memory.pop()[0], answer)       # another try of the same job: only the last one is remembered
        self.memory.append(entry)
        return answer

    def accept(self, good):
        done = super().accept(good)
        values = self.done[-1]["text"]
        self.news = f"Your code ran. Reported values:\n{values[:1500]}\n\n" if values else "Your code ran.\n\n"
        return done

    def restore(self, state):
        super().restore(state)
        self.news = "This version was not kept, your first version stays in the report.\n\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. S1_single")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from M4_team (required for a new condition)")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from M4_team")
    config.DOCKER_IMAGE = config.DOCKER_IMAGE_ROBUST        # recorded in run.json
    s5.preflight()

    prof, meaning = s5.profile(), m4.meanings()
    prompts = {"agent": (config.ROOT / "prompts" / "step5s_agent_v1.txt").read_text(encoding="utf-8"),
               **{n: read_prompt(n) for n in m4.PROMPTS}, "question": s5.QUESTION, "contract": s5.contract(s5.CONTRACT),
               "core_jobs": json.dumps(m4.CORE, indent=1), "profile": prof[0],
               "meanings": json.dumps(meaning, indent=1, ensure_ascii=False), "loader": LOADER, "epilogue": EPILOGUE,
               "state_hook": STATE_HOOK, "plot_hook": PLOT_HOOK, "report": REPORT}
    setup = {"tools": ["run_python"], "distractors": 0, "max_iter": s5.TRIES, "max_checks": 0, "wiring": "single",
             "handover": "code block", "fixes": list(m4.PARTS), "image": config.DOCKER_IMAGE, "analyses": m4.N_FIRST,
             "followups": m4.N_FOLLOWUP, "memory_chars": MAX_CHARS}
    if config.REASONING:
        setup["reasoning"] = config.REASONING
    try:
        exp = Experiment(args.exp, LEVEL, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat, tool_setup=setup, compare_with="M4_team_v2")
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: one agent, model {config.MODEL}, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, LEVEL):
            print(f"s{seed} {LEVEL}  already done, skipped")
            continue
        print(summary_line(m4.run_team(Case(exp, seed), prof, meaning, make=Agent)))
    exp.finish()
    print(f"\nDone: {exp.dir}\nReports: {exp.dir}/s<seed>/{LEVEL}/report.html")
