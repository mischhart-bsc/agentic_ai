"""Step 5c: multi-agent that keeps going (M3). Built for a small local model.

    profiler (code) -> planner (LLM) -> analyst, one small job at a time (LLM) + verifier (code)
                    -> reporter (LLM) -> critic (LLM) -> at most one revision of the report

    python step5_robust.py --exp M3_robust --change "small self-contained jobs, state after a crash, checks in code"
    python step5_robust.py --exp M3_no_typed --without typed --change "M3 without typed loading"
    (same command again = resume your unfinished run; a further run needs --repeat)
    python step5_robust.py --exp M3_eda --eda --change "M3 with a broader exploratory report"
    python step5_robust.py --exp M3_robust --seeds 101        # one seed first

Every seed gets a report.html (src/report_html.py). With --eda an explorer (LLM) adds one job per kind in KINDS and the
reporter writes a section about each; the evaluated text (stdout.txt) stays the answer to the research question.

Different from M1 / M2 (reasons and numbers: docs/changes.md, "Step 5c"):
- The analyst answers with a ```python block; run_python is called by this script. Code inside a JSON tool argument was cut
  off at the first unescaped quote.
- Every job is a self-contained cell on a fresh copy of the data. A job that never works is left out, the others count.
- The report is text from the reporter, not a long f-string in the code. Numbers it did not see are rejected.
- The results line is printed by the script, so it is always valid JSON.
The critic and the verifier get no ground truth.
"""
import argparse
import json
import re
import subprocess

import pandas as pd

import config
from src.checker import KEYS, numbers_in
from src.evaluate import evaluate_version, sentences, summary_line
from src.feedback import _shorten
from src.experiment import Experiment, change_missing, model_digest, parse_seeds
from src.llm import chat
from src.report_html import build
from src.robust import (EPILOGUE, FIXES, LOADER, PLOT_HOOK, STATE_HOOK, assemble, drop_typed_prints, error_text, extract_code, fix_indent,
                        plot_problems, result_problems, split_output)
from src.schema import _fmt
from src.tool_metrics import NUMBER, tool_metrics
from src.tools import ToolBox, error_signature, schemas
from src.trace import Case

LEVEL = "5c"
TRIES = 4                       # model calls per job
MAX_JOBS = 8
DATA_PATH = f"/data/{config.DATA_FILE}"
PROMPTS = ("planner", "analyst", "reporter", "critic")
EDA_PROMPTS = ("explorer", "section")          # only with --eda
TITLE = "Solar flares seen by STIX: a short exploratory report"
# --eda: one more job per kind; the text is the job if the explorer names none
KINDS = {
    "distribution": "Show the distribution of one important numeric column; use a logarithmic scale if it is very skewed.",
    "relationship": ("Show how two columns of type int or float relate to each other and print their rank correlation. Use two "
                     "different quantities, exactly as they are in the data; do not turn text columns into numbers."),
    "comparison": "Compare one important numeric column between the groups of a column with few different values.",
}

QUESTION = ("How did the monthly number of flares evolve from February 2021 up to and including February 2026 "
            "(use all rows of the file), and did the share of strong flares change over the years?\n"
            "The data: solar flares observed by the STIX X-ray telescope on Solar Orbiter, one row per flare.\n"
            'Definition: a flare is "strong" when its STIX-estimated GOES class (column `goes_estimated_mean_class`) '
            "starts with M or X.")
# the output format of the task prompt (step1_baseline_v2), one line per key
CONTRACT = {
    "n_months": "int, number of months",
    "busiest_month": 'str "YYYY-MM"',
    "busiest_month_count": "int, number of flares in the busiest month",
    "flares_per_year": "dict {year: count}, one entry for every year in the data",
    "n_strong": "int, number of strong flares",
    "pct_strong_per_year": "dict {year: percent}, share of strong flares among all flares of the year, one "
                           "entry for every year in the data",
    "strong_share_increasing": "bool, True only if the yearly percentage of strong flares rises from each year to the "
                               "next across the full calendar years 2022-2025",
}


def read_prompt(name):
    return (config.ROOT / "prompts" / f"step5c_{name}_v1.txt").read_text(encoding="utf-8")


def fill(template, **values):
    return re.sub(r"\{([A-Z]+)\}", lambda m: values.get(m.group(1), m.group(0)), template)


def json_format(name, properties):
    """Ollama restricts the answer to this schema, so the JSON itself cannot be broken."""
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": {
        "type": "object", "properties": properties, "required": list(properties)}}}


def type_name(s):
    """Our own type names: pandas 2 and 3 name them differently, and then the prompt hash would differ per machine."""
    kinds = {"M": "datetime64", "b": "bool", "i": "int", "f": "float"}
    return kinds.get(getattr(s.dtype, "kind", "O"), "text" if s.dropna().map(type).eq(str).all() else "object")


def profile(typed=True):
    """The profiler: (text for the prompts, column names, number of rows). Same loader as in the sandbox."""
    scope = {}
    exec(LOADER, scope)          # noqa: S102 - our own text, see src/robust.py
    df = scope["load_data"](config.DATA_DIR / config.DATA_FILE, typed=typed)
    lines = [f"`df`: {len(df)} rows, {df.shape[1]} columns", "column | dtype | missing | content"]
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_datetime64_any_dtype(s):
            content = f"from {s.min():%Y-%m-%d} to {s.max():%Y-%m-%d}"
        elif pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            content = f"{_fmt(float(s.min()), 30)} to {_fmt(float(s.max()), 30)}"
        else:
            content = f"{s.nunique()} different values, e.g. " + ", ".join(str(v)[:25] for v in s.dropna().unique()[:4])
        lines.append(f"{col} | {type_name(s)} | {s.isna().sum()} | {content}")
    return "\n".join(lines), list(df.columns), len(df)


def contract(keys):
    return "\n".join(f'- "{k}": {CONTRACT[k]}' for k in keys)


def ungrounded(text, sources):
    """Numbers in the report that occur nowhere in the results or the printed output (rounding allowed)."""
    text = re.sub(r"\d+(?:\.\d+)?[eE][-+]?\d+", lambda m: f"{float(m.group(0)):f}", text)
    seen = [float(x) for x in NUMBER.findall(re.sub(r"(?<=\d)[,'](?=\d{3}\b)", "", sources))]
    return [n for n in numbers_in(text) if not any(abs(n - abs(s)) <= max(0.005 * abs(s), 0.051) for s in seen)]


class Team:
    level = LEVEL
    prompt = staticmethod(read_prompt)

    def __init__(self, case, prof, fixes=FIXES):
        self.case, self.fixes = case, fixes
        self.profile, self.columns, self.n_rows = prof
        self.ver = case.version(self.level)
        self.box = ToolBox(self.ver, schemas(["run_python"]), shims=True, 
                           preload=(STATE_HOOK if "state" in fixes else "") + (PLOT_HOOK if "verify" in fixes else ""))
        self.cells, self.results, self.output, self.report = [], {}, "", ""
        self.turn, self.failed, self.kept = 0, [], None
        self.plots, self.done = set(), []       # done: accepted jobs {"title", "goal", "text", "plots"} for the report

    def ask(self, role, text, **kw):
        """One model call; every call has its own seed (without "reseed": always the seed of the case)."""
        self.turn += 1
        seed = self.case.seed + (1000 * self.turn if "reseed" in self.fixes else 0)
        self.ver.log("handoff", to=role, turn=self.turn)
        messages = [{"role": "user", "content": text}]
        try:
            return chat(self.ver, messages, label=f"turn{self.turn}", seed=seed, **kw)
        except Exception as e:      # noqa: BLE001 - one timeout or lost connection must not end the seed
            self.ver.log("error", stage=f"turn{self.turn}", error_type=type(e).__name__, error=f"retried once: {e}")
            return chat(self.ver, messages, label=f"turn{self.turn}", seed=seed + 1, **kw)

    def ask_json(self, role, text, properties):
        answer = self.ask(role, text, response_format=json_format(role, properties))
        found = re.search(r"\{.*\}", answer, re.S)       # tolerant: some models wrap the object in ``` or text
        try:
            data = json.loads(found.group(0)) if found else None
        except json.JSONDecodeError:
            data = None
        if not isinstance(data, dict):
            self.ver.log("error", stage=role, error_type="unreadable_answer", error=answer[:300])
            return {}
        return data

    def clean(self, code, job):
        """Model code -> (code without typed-in numbers, the removed numbers)."""
        return drop_typed_prints(code, " ".join([*self.columns, job["goal"]]))

    def more_checks(self, job, code, text, stderr, new_plots):
        return []

    def script(self, cells):
        return assemble(cells, DATA_PATH, "typed" in self.fixes)

    def job_profile(self, job):
        """What the analyst is told about the data."""
        return self.profile

    def known_results(self):
        return json.dumps(self.results, ensure_ascii=False) if self.results else "(none yet)"

    # -------------------------------------------------- planner
    def plan(self):
        """Jobs of the planner. Checked in code: every result exactly once, a forgotten one gets its own job."""
        names = {"type": "array", "items": {"type": "string", "enum": self.columns}}
        keys = {"type": "array", "items": {"type": "string", "enum": list(KEYS)}}
        job = {"type": "object", "required": ["title", "goal", "columns", "results"],
               "properties": {"title": {"type": "string"}, "goal": {"type": "string"}, "columns": names, "results": {**keys, "maxItems": 3}}}
        data = self.ask_json("planner", fill(read_prompt("planner"), QUESTION=QUESTION, PROFILE=self.profile,
                                             KEYS=contract(KEYS)),
                             {"jobs": {"type": "array", "items": job, "minItems": 3, "maxItems": 6}})
        jobs, asked = [], [j for j in data.get("jobs") or [] if isinstance(j, dict) and str(j.get("goal") or "").strip()]
        owner = {}                  # named in several jobs: the one with the fewest results gets it
        for k in KEYS:
            named = [i for i, j in enumerate(asked) if k in (j.get("results") or [])]
            if named:
                owner[k] = min(named, key=lambda i: len(asked[i]["results"]))
        open_keys = [k for k in KEYS if k not in owner]
        for i, j in enumerate(asked):
            mine = [k for k in KEYS if owner.get(k) == i]
            if mine or not j.get("results"):
                jobs.append({"title": str(j.get("title") or "").strip()[:80], "goal": str(j["goal"]).strip(), "results": mine})
        if open_keys:
            jobs.append({"goal": "Compute the results listed below.", "results": open_keys})
        if sum(not j["results"] for j in jobs) < 2:
            jobs.append({"goal": "Make one plot that answers the first part of the research question and one plot that "
                                 "answers the second part.", "results": []})
        self.ver.save("plan.json", json.dumps({"planner": data, "jobs": jobs[:MAX_JOBS]}, indent=2, ensure_ascii=False))
        return jobs[:MAX_JOBS]

    def explore(self):
        """--eda: one job per kind of KINDS. A kind the explorer forgot gets its standard job."""
        item = {"type": "object", "required": ["kind", "title", "goal", "columns"], "properties": {
            "kind": {"type": "string", "enum": list(KINDS)}, "title": {"type": "string"}, "goal": {"type": "string"},
            "columns": {"type": "array", "items": {"type": "string", "enum": self.columns}}}}
        data = self.ask_json("explorer", fill(read_prompt("explorer"), QUESTION=QUESTION, PROFILE=self.profile,
                                              KINDS="\n".join(f'- "{k}": {v}' for k, v in KINDS.items())),
                             {"analyses": {"type": "array", "items": item, "minItems": len(KINDS), "maxItems": len(KINDS)}})
        numeric = {l.split(" | ")[0] for l in self.profile.splitlines() if l.split(" | ")[1:2] in (["int"], ["float"])}
        chosen = {}
        for a in data.get("analyses") or []:
            if isinstance(a, dict) and a.get("kind") in KINDS and str(a.get("goal") or "").strip():
                own = {c for c in a.get("columns") or [] if c in numeric and not c.endswith("_id")}
                if a["kind"] == "relationship" and len({c.split("_")[0] for c in own}) < 2:
                    continue                    # one quantity in two forms, or text: the standard job instead
                chosen.setdefault(a["kind"], a)
        jobs = []
        for kind, standard in KINDS.items():
            a = chosen.get(kind) or {}
            columns = [c for c in a.get("columns") or [] if c in self.columns]
            goal = str(a.get("goal") or standard).strip() + (f" Columns: {', '.join(columns)}." if columns else "")
            jobs.append({"title": str(a.get("title") or kind.capitalize()).strip()[:80], "goal": goal, "results": [], "eda": True})
        self.ver.save("explore.json", json.dumps({"explorer": data, "jobs": jobs}, indent=2, ensure_ascii=False))
        return jobs

    # -------------------------------------------------- analyst + verifier
    def run(self, cells):
        """Run the accepted cells plus the new one as one script. Returns (exit code, printed text, results, stderr, code)."""
        code = self.script(cells)
        self.box.execute({"name": "run_python", "arguments": json.dumps({"code": code})}, self.turn)
        res = self.box.last_run["res"]
        text, results = split_output(res["stdout"])
        return res["exit_code"], text, results, res["stderr"], code

    def work(self, job):
        """One job: at most TRIES attempts. A version that ran but failed the check is kept as second best."""
        deliver = ("Store the result in `results`, with plain Python values:\n" + contract(job["results"])
                   + "\nThis job makes no plot."
                   if job["results"] else "This job delivers no entry in `results`.")
        error, second, last = "", None, None
        tries, n = TRIES, 0
        while n < tries:
            n += 1
            answer = self.ask("analyst", fill(
                self.prompt("analyst"), QUESTION=QUESTION, PROFILE=self.job_profile(job), GOAL=job["goal"], DELIVER=deliver,
                DONE=self.known_results(), ERROR=job.get("note", "") + error))
            new = extract_code(answer)
            if new is None:
                error = "\nYour last answer had no ```python code block.\n"
                continue
            new, repaired = fix_indent(new)
            if repaired:
                self.ver.log("repair", stage=f"turn{self.turn}", kind_of_repair="stray_space", lines=repaired)
            typed = []
            if "verify" in self.fixes:
                new, typed = self.clean(new, job)
                if typed:
                    self.ver.log("repair", stage=f"turn{self.turn}", kind_of_repair="typed_numbers", numbers=typed)
            cells = [*self.cells, (job["goal"], new)]
            exit_code, text, results, stderr, code = self.run(cells)
            if exit_code == 0:
                problems = result_problems(results, job["results"], self.n_rows) if "verify" in self.fixes else []
                plots = {p.name for p in (self.box.last_run["dir"] / "outputs").glob("*.png")}
                if "verify" in self.fixes and not job["results"] and not plots - self.plots:
                    problems.append("no PNG file was saved in /outputs/: draw the plot with matplotlib and save it with plt.savefig")
                if "verify" in self.fixes:
                    problems += plot_problems(stderr, plots - self.plots)
                    if re.search(r"\bnan\b", text) and job.get("eda"):
                        problems.append("a printed result is nan: remove missing values before the calculation")
                if "verify" in self.fixes and job.get("eda") and not text:
                    problems.append("no computed number was printed, but the report needs them"
                                    + (f" (removed, because typed in by hand: {', '.join(typed[:6])})" if typed else ""))
                changed = [k for k in self.results if results.get(k) != self.results[k]]
                if changed:
                    problems.append(f"your code changed results of earlier jobs: {', '.join(changed)}")
                if "verify" in self.fixes:
                    problems += self.more_checks(job, new, text, stderr, plots - self.plots)
                good = (cells, text, results, plots, {**job, "problems": problems})
                if not problems:
                    return self.accept(good)
                self.ver.log("verify", stage=f"turn{self.turn}", problems=problems)
                if second is None:
                    tries = max(tries, n + 2)
                if not changed and (second is None or len(problems) < len(second[-1]["problems"])):
                    second = good
                feedback, signature = "It ran, but a check found:\n- " + "\n- ".join(problems), str(problems)
            else:
                if exit_code == 137:            # killed by the 2 GB limit of the sandbox: no traceback
                    stderr = "MemoryError: the code used more than 2 GB. Group into few categories or bins first."
                feedback, signature = error_text(stderr, code), error_signature(stderr)
            if signature == last:       # the same mistake twice: showing the code again only repeats it
                error = f"\nTwo attempts failed in the same way:\n{feedback}\nSolve the job in a different, simpler way.\n"
            else:
                error = f"\nYour last code was:\n```python\n{new}\n```\n{feedback}\nWrite the corrected code.\n"
            last = signature
        if second:
            self.failed.append(f"unverified: {job['goal']}")
            return self.accept(second)
        self.failed.append(f"left out: {job['goal']}")
        return False

    def accept(self, good):
        self.cells, text, results, plots, job = good
        self.output += f"{job['goal']}\n{_shorten(text, 2000)}\n\n"
        self.done.append({**job, "text": text, "plots": sorted(plots - self.plots)})
        self.plots = plots
        self.results = {k: results[k] for k in CONTRACT if k in results}
        self.kept = self.box.last_run if self.box.last_run["code"] == self.script(self.cells) else None
        return True

    # -------------------------------------------------- reporter + critic
    def grounded(self, prompt, sources, note="", **values):
        """Text of the reporter; numbers it never saw are sent back once, then their sentences are removed."""
        error = note
        for _ in range(2):
            text = self.ask("reporter", fill(self.prompt(prompt), QUESTION=QUESTION, ERROR=error, **values)).strip()
            invented = ungrounded(text, sources)
            if not invented:
                return text
            self.ver.log("verify", stage=f"turn{self.turn}", problems=[f"number not in the results: {n:g}" for n in invented])
            error = note + ("\nYour last text contained numbers that are not in the results: "
                            + ", ".join(f"{n:g}" for n in invented) + ". Leave them out.\n")
        return " ".join(s for s in sentences(text) if not ungrounded(s, sources))

    def write_report(self, note=""):
        """The answer to the research question (this text is evaluated and is the summary of report.html)."""
        output = "".join(f"{d['goal']}\n{_shorten(d['text'], 2000)}\n\n" for d in self.done if not d.get("eda"))
        return self.grounded("reporter", json.dumps(self.results, ensure_ascii=False) + "\n" + output, note,
                             OUTPUT=output[-4000:], RESULTS=json.dumps(self.results, indent=1, ensure_ascii=False))

    def write_sections(self):
        """--eda: a few sentences per exploratory job, each from the output of that job only."""
        for d in self.done:
            if d.get("eda"):
                d["section"] = self.grounded("section", d["goal"] + "\n" + d["text"], GOAL=d["goal"],
                                             OUTPUT=_shorten(d["text"], 2500))

    def review(self):
        data = self.ask_json("critic", fill(read_prompt("critic"), QUESTION=QUESTION, REPORT=self.report,
                                            RESULTS=json.dumps(self.results, indent=1, ensure_ascii=False)),
                             {"approved": {"type": "boolean"}, "problems": {"type": "array", "items": {"type": "string"}}})
        self.ver.save("critique.json", json.dumps(data, indent=2, ensure_ascii=False))
        problems = [str(p) for p in data.get("problems") or []]
        return [] if data.get("approved") is not False else problems


def run_robust(case, prof, fixes=FIXES, eda=False):
    """One seed. Whatever happens, the last script that ran is evaluated."""
    team, ended_by, llm_error = Team(case, prof, fixes), "approved", None
    try:
        jobs = team.plan() + (team.explore() if eda else [])
        for i, job in enumerate(jobs, 1):
            done = team.work(job)
            print(f"s{case.seed} job {i}/{len(jobs)}: {'ok  ' if done else 'left out'} {job['goal'][:80]}")
        if team.results:
            team.report = team.write_report()
            if problems := team.review() if "critic" in fixes else []:
                old = (f"\nYour last report was:\n{team.report}\nThe critic found:\n- " + "\n- ".join(problems)
                       + "\nThe critic can be wrong, the results above are right. Change only sentences that contradict the "
                         "results, add what is missing, and keep all other sentences word for word.\n")
                team.report, ended_by = team.write_report(old) or team.report, "revised"
        else:
            ended_by = "no_results"
        if eda:
            team.write_sections()
    except Exception as e:          # noqa: BLE001 - model call failed: record it, evaluate what exists
        team.ver.log("error", stage=f"turn{team.turn}", error_type=type(e).__name__, error=str(e))
        ended_by, llm_error = "llm_error", type(e).__name__
    return finish(team, ended_by, llm_error)


def save_html(team, out_dir):
    """report.html of the seed: texts of the reporter, tables and layout from code."""
    sections = []
    for d in team.done:
        bad = [p for p in d["plots"] if any(x.startswith(p + ":") for x in d["problems"])]
        if d["plots"]:
            sections.append({"title": d.get("title") or d["goal"].rstrip("."), "text": d.get("section"),
                             "warning": re.sub(r" \(removed, because[^)]*\)", "", "; ".join(d["problems"])), "plots": [out_dir / p for p in d["plots"] if p not in bad]})
    dates = [l.split(" | ") for l in team.profile.splitlines() if " | datetime64 | " in l]
    missing = sum(l.split(" | ")[2] not in ("0", "missing") for l in team.profile.splitlines() if l.count(" | ") >= 3)
    overview = [("Rows", f"{team.n_rows:,}"), ("Columns", len(team.columns)), ("Columns with missing values", missing),
                *[(f"Period ({d[0]})", d[3].replace("from ", "")) for d in dates[:1]]]
    empty = [(l.split(" | ")[0], int(l.split(" | ")[2])) for l in team.profile.splitlines()[2:] if l.split(" | ")[2] != "0"]
    if empty:
        sections.append({"title": "Missing values", "text": "", "plots": [], "table": (
            ("Column", "Missing", "% of rows"),
            [(c, f"{n:,}", f"{100 * n / team.n_rows:.1f}") for c, n in sorted(empty, key=lambda x: -x[1])])})
    notes = ["Texts were written by a language model. Numbers in them were compared with the computed output, the wording was not."]
    for f in team.failed:
        state, goal = f.split(": ", 1)
        notes.append(("Not analysed, no working code: " if state == "left out" else "Finished, but a consistency check failed: ") + goal)
    team.ver.save("report.html", build(TITLE, f"{config.MODEL} · {team.case.experiment.id} · seed {team.case.seed}", overview,
                                       team.report, {k: v for k, v in team.results.items() if k in KEYS}, sections, notes,
                                       f"Source: {config.DATA_FILE}. The complete code is in code.py next to this file."))


def finish(team, ended_by, llm_error):
    ver = team.ver
    if team.failed:
        ver.save("failed_jobs.txt", "\n".join(team.failed))
    if team.cells:                              # the accepted script, not a later attempt that failed
        if team.kept is None:
            team.run(team.cells)
            team.kept = team.box.last_run
        team.box.last_run = team.kept
    ver.log("tool_loop_end", ended_by=ended_by, turns=team.turn, failed_jobs=team.failed)
    code, res = team.box.finalize()
    if team.cells:
        ver.save("work_output.txt", team.output)       # what the jobs printed; stdout.txt = report + results line
        final = {k: v for k, v in team.results.items() if k in KEYS}
        save_html(team, ver.dir / "outputs")
        res["stdout"] = f"{team.report}\n\nRESULTS_JSON: {json.dumps(final, ensure_ascii=False)}\n"
    entries = [json.loads(l) for l in team.case.trace_file.read_text(encoding="utf-8").splitlines()]
    extra = {"tool_use": tool_metrics(entries, team.level), "failed_jobs": team.failed}
    if res is None and llm_error:
        return evaluate_version(ver, None, llm_error=llm_error, extra=extra)
    return evaluate_version(ver, code, res or {"exit_code": None, "stdout": "", "stderr": "no code ran"}, extra=extra)


def preflight():
    """Stop before the first model call if the image or the model is missing."""
    try:
        image = subprocess.run(["docker", "image", "inspect", config.DOCKER_IMAGE], capture_output=True, text=True)
    except FileNotFoundError:
        raise SystemExit("docker not found: install and start Docker Desktop") from None
    if image.returncode:
        raise SystemExit(f"Docker is not running or the image {config.DOCKER_IMAGE} is missing: bash tools/setup_local.sh")
    if model_digest() is None:
        raise SystemExit(f"Ollama is not running or the model {config.MODEL} is missing: bash tools/setup_local.sh")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, help="condition id, e.g. M3_robust")
    ap.add_argument("--seeds", default="101-105", help="e.g. 101-105 or 101,103")
    ap.add_argument("--change", default="", help="what is different from M1_linear (required for a new condition)")
    ap.add_argument("--without", default="", help=f"switch parts off, comma-separated: {', '.join(FIXES)}")
    ap.add_argument("--eda", action="store_true", help="broader report: data quality, distribution, relationship, comparison")
    ap.add_argument("--note", default="", help="free text for the manifest")
    ap.add_argument("--repeat", action="store_true", help="start a further run of a condition you already ran")
    args = ap.parse_args()
    if change_missing(args.exp, args.change):
        ap.error("--change is required for a new experiment: one sentence on what is different from M1_linear")
    off = {x.strip() for x in args.without.split(",") if x.strip()}
    if off - set(FIXES):
        ap.error(f"--without knows only: {', '.join(FIXES)}")
    fixes = tuple(f for f in FIXES if f not in off)
    config.DOCKER_IMAGE = config.DOCKER_IMAGE_ROBUST        # recorded in run.json

    preflight()

    prof = profile("typed" in fixes)
    prompts = {**{n: read_prompt(n) for n in PROMPTS}, "question": QUESTION, "contract": contract(KEYS),
               "profile": prof[0], "loader": LOADER, "epilogue": EPILOGUE, "state_hook": STATE_HOOK, "plot_hook": PLOT_HOOK}
    setup = {"tools": ["run_python"], "distractors": 0, "max_iter": TRIES, "max_checks": 0, "wiring": "jobs",
             "handover": "code block", "fixes": list(fixes), "image": config.DOCKER_IMAGE}
    if args.eda:
        setup["scope"] = "eda"
        prompts.update({n: read_prompt(n) for n in EDA_PROMPTS}, kinds=json.dumps(KINDS))
    if config.REASONING:
        setup["reasoning"] = config.REASONING
    try:
        exp = Experiment(args.exp, LEVEL, prompts, parse_seeds(args.seeds), data_context="schema", runner_shims=True,
                         change=args.change, note=args.note, new_run=args.repeat, tool_setup=setup,
                         compare_with="M1_linear")
    except ValueError as e:
        raise SystemExit(str(e))

    print(f"Experiment {exp.id}: model {config.MODEL}, fixes {', '.join(fixes) or 'none'}, seeds {exp.seeds}")
    for seed in exp.seeds:
        if exp.is_done(seed, LEVEL):
            print(f"s{seed} {LEVEL}  already done, skipped")
            continue
        print(summary_line(run_robust(Case(exp, seed), prof, fixes, args.eda)))
    exp.finish()
    print(f"\nDone: {exp.dir}\nReports: {exp.dir}/s<seed>/{LEVEL}/report.html")
