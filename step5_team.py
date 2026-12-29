"""Step 5d: multi-agent with feedback between the roles (M4). Compared with the baseline (B4) and with planning (P3).

    core jobs (fixed) -> analyst
    strategist -> 3 analyses -> analyst <-> critic (each analysis can go back once)
    strategist sees the findings -> 2 follow-up analyses -> analyst <-> critic
    reporter: a section per analysis, then the summary <-> critic (the summary can go back once)

    Role        decides / delivers                                  sees
    strategist  WHAT is worth analysing; follow-up questions        column meanings (handout), findings; no code
    analyst     HOW it is computed: code, plot, numbers             one job, its columns, results so far
    critic      WHETHER it is good enough: fixed yes/no questions   one analysis (question, code, output) or the summary
    reporter    WHAT it means for the reader: text                  computed numbers only; no code

    python step5_team.py --exp M4_team --change "strategist with column meanings and follow-ups, critic after every analysis"
    (same command again = resume your unfinished run; a further run needs --repeat)

Done by code, because there is nothing to decide: loading, the split of the seven required results, all checks of
src/robust.py, the summary of the monthly series (development) and the layout. No role and no check sees the ground truth.
Everything around the generated code comes from step5_robust.py (M3).
"""
import argparse
import copy
import json
import re

import config
import step5_robust as s5
from src.checker import KEYS
from src.evaluate import MONTHS, summary_line, text_claims
from src.experiment import Experiment, change_missing, parse_seeds
from src.feedback import _shorten
from src.robust import (EPILOGUE, LOADER, PLOT_HOOK, REPORT, SHOW_NEW, SHOW_START, STATE_HOOK, assemble, drop_typed_prints,
                        only_computed, plotted_data, typed_data)
from src.trace import Case

LEVEL = "5d"
PARTS = ("typed", "state", "reseed", "verify", "critic", "followup")
PROMPTS = ("strategist", "analyst", "critic", "section", "reporter", "final")
N_FIRST, N_FOLLOWUP = 3, 2
QUESTION = s5.QUESTION
# Every kind of analysis has one clear deliverable: which plot and which numbers.
DELIVERS = {
    "distribution": "Plot: a histogram; if the values span several powers of ten, of the logarithm. Numbers: count, minimum, quartiles, "
                    "median and maximum of the column.",
    "relationship": "Plot: a scatter plot of all rows with small points; a logarithmic axis for a quantity that spans several powers of ten. "
                    "Numbers: rank_correlation(df[first column], df[second column]) (this function is already there), and the median of the second column in four "
                    "equally large groups (pd.qcut) of the first column.",
    "comparison": "Plot: one bar or box per group. Numbers: how many flares each group has, and the median of the quantity in each group, each "
                  "as one Series with the group names as index.",
}
# Drawn by code only if the analyst does not manage a required plot; marked in the report and in failed_jobs.
FALLBACK = {
    "month": "s = pd.Series(results['flares_per_month'])\nplt.figure(figsize=(10, 4))\nplt.plot(range(len(s)), s.values)\n"
             "plt.xticks(range(0, len(s), 6), s.index[::6], rotation=45)\nplt.title('Flares per month')\nplt.xlabel('Month')\n"
             "plt.ylabel('Number of flares')\nplt.tight_layout()\nplt.savefig('/outputs/fallback_month.png')",
    "year": "s = pd.Series(results['pct_strong_per_year'])\nplt.figure(figsize=(8, 4))\nplt.bar(s.index, s.values)\n"
            "plt.title('Share of strong flares per year')\nplt.xlabel('Year')\nplt.ylabel('Percent of all flares')\n"
            "plt.tight_layout()\nplt.savefig('/outputs/fallback_year.png')",
}
s5.CONTRACT.setdefault("flares_per_month", 'dict {"YYYY-MM": count}, one entry for every month in the data')

# The seven required results are fixed by the task, so their split is fixed too (in M3 the planner did it and sometimes narrowed it).
CORE = (
    {"title": "", "goal": "Count the flares per calendar month (by `start_UTC`) and find the busiest month.", "columns": ["start_UTC"],
     "results": ["flares_per_month", "n_months", "busiest_month", "busiest_month_count"]},
    {"title": "", "goal": "Count all flares and the strong flares per calendar year, for every year in the data.",
     "columns": ["start_UTC", "goes_estimated_mean_class"], "results": ["flares_per_year", "n_strong", "pct_strong_per_year"]},
    {"title": "", "goal": "Decide from results[\"pct_strong_per_year\"] whether the share of strong flares rises from each year to the next.",
     "columns": [], "results": ["strong_share_increasing"]},
    {"title": "Flares per month", "goal": "Draw a line plot of the Series `monthly` (index: month as text, values: number of flares) with a "
     "tick label every 6 months.", "setup": "monthly = pd.Series(results['flares_per_month'])", "question": "How did the number of flares per month develop?", "columns": ["start_UTC"], "results": [], "core": "month"},
    {"title": "Share of strong flares per year", "goal": "Draw a bar plot of the Series `share` (index: year as text, values: percent of strong "
     "flares) for all years.", "setup": "share = pd.Series(results['pct_strong_per_year'])",
     "question": "Did the share of strong flares change over the years?", "columns": ["goes_estimated_mean_class"], "results": [],
     "core": "year"},
)


def read_prompt(name):
    return (config.ROOT / "prompts" / f"step5d_{name}_v1.txt").read_text(encoding="utf-8")


def meanings():
    """{column: meaning} from the handout's data dictionary (docs/data_dictionary.md). Only the handout's own words, not our
    notes about traps. Columns the handout does not describe are left out: nobody could interpret them."""
    out = {}
    for line in (config.ROOT / "docs" / "data_dictionary.md").read_text(encoding="utf-8").splitlines():
        cell = [c.strip() for c in line.split("|")]
        if len(cell) >= 8 and cell[1].isdigit() and cell[5] == "✓":
            out[cell[2].strip("`")] = cell[6]
    return out


def development(series, busiest=3):
    """input: {month: count} of the analyst / output: sentences about its course, for the reporter. Only arithmetic."""
    months = sorted(series)
    ranked = sorted(months, key=lambda m: -series[m])
    steps = [(series[b] - series[a], a, b) for a, b in zip(months, months[1:])]
    show = lambda ms: ", ".join(f"{m} ({series[m]:.0f})" for m in ms)      # noqa: E731
    lines = [f"First month {show(months[:1])}, last month {show(months[-1:])}.",
             f"Months with the most flares: {show(ranked[:busiest])}.",
             f"Months with the fewest flares: {show(sorted(ranked[-busiest:]))}."]
    if steps:
        up, down = max(steps), min(steps)
        lines.append(f"Largest rise from one month to the next: from {show([up[1]])} to {show([up[2]])}. "
                     f"Largest drop: from {show([down[1]])} to {show([down[2]])}.")
    peak = months.index(ranked[0])
    before, after = months[max(0, peak - 12):peak], months[peak + 1:peak + 13]
    if before and after:
        a, b = (sum(series[m] for m in ms) / len(ms) for ms in (before, after))
        lines.append(f"Average per month in the {len(before)} months before the busiest month: {a:.0f}, in the {len(after)} months after it: {b:.0f}.")
    for year in sorted({m[:4] for m in months}):
        mine = [m for m in months if m[:4] == year]
        top = max(mine, key=series.get)
        lines.append(f"{year}: on average {sum(series[m] for m in mine) / len(mine):.0f} flares per month, highest {show([top])}, "
                     + ("12 months with data." if len(mine) == 12 else f"INCOMPLETE year, only {len(mine)} months with data."))
    return "\n".join(lines)


class Team(s5.Team):
    level = LEVEL
    prompt = staticmethod(read_prompt)

    def __init__(self, case, prof, meaning, fixes=PARTS):
        super().__init__(case, prof, fixes)
        self.lines = {l.split(" | ")[0]: l for l in self.profile.splitlines()[2:]}
        self.meaning = {c: m for c, m in meaning.items() if c in self.lines}
        self.usable = [c for c in self.meaning if not c.endswith("_id")] or [c for c in self.columns]
        self.reviews = []

    # -------------------------------------------------- code of the analyst
    def script(self, cells):
        return assemble(cells, s5.DATA_PATH, "typed" in self.fixes, helper=REPORT)

    def clean(self, code, job):
        """Only computed values are reported. If nothing is left, the small tables the code has computed are shown."""
        code, typed = drop_typed_prints(code, " ".join([*self.columns, job["goal"]]))
        code, removed, reports = only_computed(code)
        if removed:
            self.ver.log("repair", stage=f"turn{self.turn}", kind_of_repair="text_without_value", statements=removed)
        if job.get("setup"):
            code = f"{job['setup']}\n{code}"
        return (code if reports or not job.get("eda") else SHOW_START + code + SHOW_NEW), typed

    def more_checks(self, job, code, text, stderr, new_plots):
        bad = []
        if typed_data(code):
            bad.append(f"the code contains typed-in data ({', '.join(map(str, typed_data(code)))}, ...): compute it from df or results")
        if job.get("eda") and text and not re.search(r"\d", text):
            bad.append("no computed number was reported: use report(name, value) with a computed value")
        if job.get("kind") == "relationship" and not re.search(        # a Pearson correlation was reported as "spearman" (M4_try3)
                r"rank_correlation\(|spearmanr\(|corr\([^)]*spearman", code):
            bad.append("the rank correlation is missing: report(\"rank correlation\", rank_correlation(df[...], df[...]))")
        source = self.results.get({"month": "flares_per_month", "year": "pct_strong_per_year"}.get(job.get("core")))
        if source and new_plots:                # the two required plots must show the results, in order
            want = [round(float(source[k]), 4) for k in sorted(source)]
            drawn = [y for name in new_plots for y in plotted_data(stderr, name)]
            if drawn and want not in drawn:
                k = sorted(source)
                bad.append(f"the plot does not show the values in the order of time: it starts with {drawn[0][:3]}, but "
                           f"{k[0]} is {want[0]:g}, {k[1]} is {want[1]:g}, {k[2]} is {want[2]:g}")
        return bad

    # -------------------------------------------------- what each role is told
    def describe(self, columns):
        return "\n".join(self.lines[c] + (f" | {self.meaning[c]}" if c in self.meaning else "") for c in columns if c in self.lines)

    def job_profile(self, job):
        mine = [c for c in job.get("columns") or [] if c in self.lines]
        text = self.profile.splitlines()[0] + "\n"
        if mine:
            text += "Columns for this job (name | type | missing | content | meaning):\n" + self.describe(mine) + "\n"
        if job.get("setup"):
            text += f"Also there for this job, already run: {job['setup']}\n"
        return text + "All columns: " + ", ".join(f"{c} ({l.split(' | ')[1]})" for c, l in self.lines.items())

    def shown(self):
        """The required results as text: years in order, two decimals."""
        neat = lambda v: ({y: neat(v[y]) for y in sorted(v)} if isinstance(v, dict) else round(v, 2) if isinstance(v, float) else v)  # noqa: E731
        return "\n".join(f'"{k}": {json.dumps(neat(self.results[k]))}' for k in KEYS if k in self.results)

    def known_results(self):
        if not self.results:
            return "(none yet)"
        text = self.shown()
        series = self.results.get("flares_per_month")
        if series:
            m = sorted(series)
            text += f'\nand results["flares_per_month"] = {{"{m[0]}": {series[m[0]]:g}, "{m[1 % len(m)]}": {series[m[1 % len(m)]]:g}, ...}} ({len(m)} months)'
        return text

    # -------------------------------------------------- strategist
    def shape(self, a, taken):
        """input: one idea of the strategist / output: (job, "") or (None, why it is refused). The kind follows from the columns."""
        words = f"{a.get('question')} {a.get('goal')} {a.get('title')}"
        columns, goal = [], str(a.get("goal") or "").strip()
        for c in a.get("columns") or []:
            many = re.search(r"\| (\d+) different values", self.lines.get(c, ""))
            if c in self.usable and many and int(many.group(1)) > 12:          # e.g. 40 flare classes: no axis, no groups
                if re.search(r"\bstrong|\bM or X\b|\bM/X\b", words):
                    goal += f" Use two groups: strong flares ({c} starts with M or X) and all other flares."
                else:                                                         # the same quantity as a number, if there is one
                    twin = [x for x in self.usable if self.meaning.get(x) == self.meaning.get(c) and self.is_number(x)]
                    if not twin:
                        return None, f"{c} has {many.group(1)} different text values, too many for groups or a plot"
                    goal += f" Use the numeric column {twin[0]} instead of {c}."
                    c = twin[0]
            if c in self.usable and c not in columns:
                columns.append(c)
        numbers = [c for c in columns if self.is_number(c)]
        groups = [c for c in columns if not self.is_number(c)]
        if not goal or not numbers:
            return None, "it needs a goal and at least one numeric column"
        if len(numbers) > 1 and len({self.meaning.get(c, c) for c in numbers}) == 1 and not groups and len(numbers) != 2:
            return None, "these columns describe the same thing"
        kind = "comparison" if groups else "relationship" if len({self.meaning.get(c, c) for c in numbers}) > 1 else "distribution"
        if len(columns) > 3:
            return None, "at most three columns"
        if self.topic(columns) in taken:
            return None, "these quantities were already analysed together"
        return {"title": str(a.get("title") or kind).strip()[:80], "question": str(a.get("question") or goal).strip(), "kind": kind,
                "goal": f"{goal}\n{DELIVERS[kind]}", "columns": columns, "results": [], "eda": True}, ""

    def topic(self, columns):
        """The quantities behind the columns: class and flux of a flare are one."""
        return frozenset(self.meaning.get(c, c) for c in columns)

    def is_number(self, column):
        return self.lines[column].split(" | ")[1] in ("int", "float")

    def choose(self, n, context=""):
        """n analyses of the strategist. Refused ones go back once with the reason."""
        columns = {"type": "array", "items": {"type": "string", "enum": self.usable}}
        text = {"type": "string"}
        item = {"type": "object", "required": ["question", "title", "columns", "goal"], "properties": {
            "question": text, "title": text, "columns": columns, "goal": text}}
        taken = {self.topic(j["columns"]) for j in self.done if j.get("eda")}
        jobs, error, asked = [], "", []
        for _ in range(3):
            left = n - len(jobs)
            data = self.ask_json("strategist", s5.fill(
                self.prompt("strategist"), N=str(left), QUESTION=QUESTION, PROFILE=self.describe(self.usable), CONTEXT=context,
                ERROR=error), {"analyses": {"type": "array", "items": item, "minItems": left, "maxItems": left}})
            refused = []
            for a in [a for a in data.get("analyses") or [] if isinstance(a, dict)][:left]:
                job, reason = self.shape(a, taken)
                asked.append({**a, "refused": reason, "job": job})
                if reason:
                    refused.append(f'- "{a.get("title")}": {reason}')
                    continue
                taken.add(self.topic(job["columns"]))
                jobs.append(job)
            if len(jobs) >= n:
                break
            error = ("\nYou already have: " + ("; ".join(j["title"] for j in jobs) or "nothing")
                     + ("\nThese ideas were refused:\n" + "\n".join(refused) if refused else "") + "\nChoose different ones.\n")
        self.ver.save(f"strategy_{'2_followup' if context else '1'}.json", json.dumps(asked, indent=2, ensure_ascii=False))
        return jobs

    def findings(self):
        """What the strategist sees before the follow-ups: the questions and the computed numbers."""
        parts = [f"- {d['question']}\n  {_shorten(d['text'], 600)}" for d in self.done if d.get("eda")]
        return ("What the team found so far (computed):\nMonthly development:\n" + self.course() + "\n" + "\n".join(parts)
                + "\n\nNow choose follow-up analyses: each one must look closer at a finding above that is surprising, or check what "
                  "could explain it or distort it.\n")

    # -------------------------------------------------- analyst <-> critic
    def analyse(self, job):
        """Analyst, then critic. A refused analysis is done once more; the first version stays if the second one is not clean."""
        output, before, n_failed = self.output, self.snapshot(), len(self.failed)
        done = self.work(job)
        if job.get("core") and len(self.failed) > n_failed:
            return self.draw(job, before)
        if not done:
            return "left out"
        if not job.get("eda") or "critic" not in self.fixes:
            return "ok"
        if not re.search(r"\d", self.done[-1]["text"]):
            return "ok, but without numbers: plot only"
        fix = self.check(self.done[-1])
        if not fix:
            return "ok, critic agrees"
        first = self.snapshot()
        self.cells, self.done, self.output = self.cells[:-1], self.done[:-1], output
        self.plots = self.plots - set(first["done"][-1]["plots"])
        again = {**job, "note": f"\nYour first version was:\n```python\n{first['cells'][-1][1]}\n```\nThe critic says: {fix}\n"
                                "Write an improved version of the complete code for this job.\n"}
        n_failed = len(self.failed)
        if self.work(again) and len(self.failed) == n_failed:
            self.done[-1].pop("note", None)
            return "ok, revised after the critic"
        self.restore(first)
        return "ok, revision failed, first version kept"

    def snapshot(self):
        return {k: copy.copy(getattr(self, k)) for k in ("cells", "output", "results", "done", "plots", "failed", "kept")}

    def restore(self, state):
        for k, v in state.items():
            setattr(self, k, v)

    def draw(self, job, before):
        """A required plot the analyst did not manage is drawn by code, visibly marked."""
        failed = self.failed
        self.restore(before)
        self.failed = failed
        cells = [*self.cells, (job["goal"], FALLBACK[job["core"]])]
        exit_code, text, results, _, _ = self.run(cells)
        if exit_code != 0:
            return "left out"
        plots = {p.name for p in (self.box.last_run["dir"] / "outputs").glob("*.png")}
        self.ver.log("fallback", stage=f"turn{self.turn}", plot=job["core"])
        self.accept((cells, text, results, plots, {**job, "problems": ["the plot of the analyst; this one was drawn by code"]}))
        return "analyst failed, drawn by code"

    def check(self, d):
        """Fixed yes/no questions about one analysis. Returns what to change, or ''."""
        yes_no = ("answers_question", "names_clear", "method_fits")
        data = self.ask_json("critic", s5.fill(
            self.prompt("critic"), QUESTION=d["question"], GOAL=d["goal"], PROFILE=self.describe(d["columns"]),
            CODE=self.cells[-1][1], OUTPUT=_shorten(d["text"], 2500)),
            {**{k: {"type": "boolean"} for k in yes_no}, "fix": {"type": "string"}})
        no, fix = [k for k in yes_no if data.get(k) is False], str(data.get("fix") or "").strip()
        self.reviews.append({"title": d["title"], **data})
        return fix if no and fix else ""

    # -------------------------------------------------- reporter <-> critic
    def course(self):
        series = self.results.get("flares_per_month")
        return development(series) if series else "(the monthly series is missing)"

    def write_sections(self):
        for d in self.done:
            if d.get("question") and d["plots"] and (d.get("core") or re.search(r"\d", d["text"])):      # no numbers, no text
                numbers = {"month": self.course(), "year": "Share of strong flares: " + ", ".join(
                               f"{y}: {v:.1f} %" for y, v in sorted(self.results.get("pct_strong_per_year", {}).items()))}.get(d.get("core"), d["text"])
                d["section"] = self.grounded("section", d["goal"] + "\n" + numbers, GOAL=d["question"],
                                             PROFILE=self.describe(d["columns"]), OUTPUT=_shorten(numbers, 2500))

    def write_report(self, note=""):
        shown = self.shown()
        return self.grounded("reporter", shown + "\n" + self.course(), note, DEVELOPMENT=self.course(), RESULTS=shown)

    def contradictions(self):
        """Statements of the summary that do not fit the team's own results (code, no ground truth)."""
        claims, r, bad = text_claims(self.report), self.results, []
        month = r.get("busiest_month")
        if month and month not in self.report and f"{MONTHS[int(month[5:7]) - 1]} {month[:4]}" not in self.report.lower():
            bad.append(f"The busiest month {month} is not named.")
        if claims["n_strong"] is not None and "n_strong" in r and abs(claims["n_strong"] - r["n_strong"]) > 0.5:
            bad.append(f"The number of strong flares is {r['n_strong']}, not {claims['n_strong']:g}.")
        return bad

    def review(self):
        """The summary: checks in code plus fixed questions to the critic. A quoted sentence counts only if it is in the summary."""
        problems = self.contradictions()
        yes_no = {"months_described": "Say how the number per month developed: low and high phases, not only totals of the years.",
                  "strong_answered": "Say whether the share of strong flares rose from year to year.",
                  "limits_named": "Say which years are incomplete."}
        shown = self.shown()
        data = self.ask_json("critic", s5.fill(self.prompt("final"), QUESTION=QUESTION, REPORT=self.report, RESULTS=shown,
                                               DEVELOPMENT=self.course()),
                             {**{k: {"type": "boolean"} for k in yes_no}, "wrong_sentence": {"type": "string"}})
        problems += [text for k, text in yes_no.items() if data.get(k) is False]
        wrong = str(data.get("wrong_sentence") or "").strip()
        if len(wrong) > 15 and wrong in self.report:
            problems.append(f'Compare this sentence with the results and correct it only if it is wrong: "{wrong}"')
        self.reviews.append({"title": "summary", **data, "problems": problems})
        return problems


def run_team(case, prof, meaning, fixes=PARTS, make=Team):
    """One seed. Whatever happens, the last script that ran is evaluated."""
    team, ended_by, llm_error = make(case, prof, meaning, fixes), "approved", None

    def do(jobs, name):
        for job in jobs:
            print(f"s{case.seed} {name}: {(job.get('title') or job['goal'])[:60]} -> {team.analyse(dict(job))}")

    try:
        do(CORE, "core")
        do(team.choose(N_FIRST), "analysis")
        if "followup" in fixes:
            do(team.choose(N_FOLLOWUP, team.findings()), "follow-up")
        if team.results:
            team.write_sections()
            team.report = team.write_report()
            if problems := team.review() if "critic" in fixes else []:
                note = (f"\nYour last summary was:\n{team.report}\nThe critic found:\n- " + "\n- ".join(problems)
                        + "\nThe computed numbers are right. Improve these points and keep all other sentences.\n")
                team.report, ended_by = team.write_report(note) or team.report, "revised"
        else:
            ended_by = "no_results"
    except Exception as e:          # noqa: BLE001 - model call failed: record it, evaluate what exists
        team.ver.log("error", stage=f"turn{team.turn}", error_type=type(e).__name__, error=str(e))
        ended_by, llm_error = "llm_error", type(e).__name__
    team.ver.save("reviews.json", json.dumps(team.reviews, indent=2, ensure_ascii=False))
    return s5.finish(team, ended_by, llm_error)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. M4_team")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from P3_steps (required for a new condition)")
    ap.add_argument("--without", default="", help=f"switch parts off, comma-separated: {', '.join(PARTS)}")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from P3_steps")
    off = {x.strip() for x in args.without.split(",") if x.strip()}
    if off - set(PARTS):
        ap.error(f"--without knows only: {', '.join(PARTS)}")
    fixes = tuple(p for p in PARTS if p not in off)
    config.DOCKER_IMAGE = config.DOCKER_IMAGE_ROBUST        # recorded in run.json
    s5.preflight()

    prof, meaning = s5.profile("typed" in fixes), meanings()
    prompts = {**{n: read_prompt(n) for n in PROMPTS}, "question": QUESTION, "contract": s5.contract(s5.CONTRACT),
               "core_jobs": json.dumps(CORE, indent=1), "profile": prof[0], "meanings": json.dumps(meaning, indent=1, ensure_ascii=False),
               "loader": LOADER, "epilogue": EPILOGUE, "state_hook": STATE_HOOK, "plot_hook": PLOT_HOOK, "report": REPORT}
    setup = {"tools": ["run_python"], "distractors": 0, "max_iter": s5.TRIES, "max_checks": 0, "wiring": "team",
             "handover": "code block", "fixes": list(fixes), "image": config.DOCKER_IMAGE,
             "analyses": N_FIRST, "followups": N_FOLLOWUP}
    if config.REASONING:
        setup["reasoning"] = config.REASONING
    try:
        exp = Experiment(args.exp, LEVEL, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat, tool_setup=setup, compare_with="M4_team_v2" if off else "P3_steps")
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: model {config.MODEL}, parts {', '.join(fixes) or 'none'}, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, LEVEL):
            print(f"s{seed} {LEVEL}  already done, skipped")
            continue
        print(summary_line(run_team(Case(exp, seed), prof, meaning, fixes)))
    exp.finish()
    print(f"\nDone: {exp.dir}\nReports: {exp.dir}/s<seed>/{LEVEL}/report.html")
