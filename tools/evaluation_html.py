"""HTML pages for the evaluation. Fixed code; only "judge" calls a model.

Run:  python tools/evaluation_html.py rating        10 reports without names, to rate them yourself
      python tools/evaluation_html.py judge         the LLM judge on all reports of the seven systems (needs Ollama)
      python tools/evaluation_html.py claude-packet <new folder>   anonymous reports and plots for Claude as second rater
      python tools/evaluation_html.py claude-merge <ratings.csv>  the answers of Claude -> results/claude_scores.csv
      python tools/evaluation_html.py claude-code-packet <new folder>, claude-code-merge <ratings.csv>   the same for the code
      python tools/evaluation_html.py summary       the overview: results/evaluation.html (from results/, judge.json and ratings);
                                                    `python analyze.py` also writes it, after refreshing results/*.csv
"rating" writes results/rating.html and results/rating_key.txt (which letter is which run: open it only after rating).
The page offers the ratings as human_scores.csv, in the format `python analyze.py --agreement` reads.
"""
import csv
import itertools
import json
import math
import random
import shutil
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project folder: config.py, src/

import config  # noqa: E402
from src.evaluate import report_quality_for_dir  # noqa: E402
from src.judge import CRITERIA, RUBRIC, judge_report, reference_facts  # noqa: E402
from src.metrics import SCORE_WEIGHTS  # noqa: E402
from src.judge_code import RUBRIC as CODE, build_messages as code_messages  # noqa: E402
from src.report_html import CSS, _figures  # noqa: E402

PERSON = "vanessa"              # the judged and rated reports come from one machine; scores and cost use the runs of ALL computers
SAMPLE = {"B4_strong": 2, "R3_2c": 1, "T2_3b": 1, "P3_steps": 2, "M2_manager": 2, "M4_team_v2": 1, "S1_single_v2": 1}
PICK_SEED = 7                   # fixed: the same 10 reports and the same order for everybody who rates

# Plot questions, rated by hand (and by Claude); the local judge reads text only.
# Built like the text rubric: first "are both parts there", then "is it right". {} = yes/no, no n/a.
PLOTS = {
    "plot_exists": ("Was at least one plot generated?", {}),
    "plot_answers": ("Do the plots show BOTH parts of the research question (monthly evolution AND change of the strong-flare share)?",
                     {1: "shows neither part", 2: "shows one part vaguely", 3: "shows one part clearly",
                      4: "shows both parts, one only vaguely", 5: "shows both parts clearly and directly"}),
    "plot_correct": ("Are the plotted values consistent with the REFERENCE FACTS above (whole period)?",
                     {1: "contradicts the facts or empty", 2: "several important errors",
                      3: "mostly right, one important error (e.g. years missing)", 4: "only minor deviations",
                      5: "fully consistent with the facts"}),
    "plot_form": ("Is the chosen form sensible (chart type, labelled axes, readable)?",
                  {1: "unsuitable or unreadable", 2: "hard to read", 3: "understandable, clear weaknesses",
                   4: "suitable, minor weaknesses", 5: "suitable and easy to read"}),
    "plot_extra": ("Do any plots show more than the research question asks for?", {}),
}

HARNESS = ("M4_team_v2", "S1_single_v2")     # their code.py contains code of the harness: the code is not rated

EXTRA = """
img{max-width:100%;border:1px solid #d1d9e0}
article{border-top:2px solid #d1d9e0;margin-top:40px}
.text{white-space:pre-wrap;background:#f6f8fa;padding:14px 16px;max-height:420px;overflow:auto}
fieldset{border:0;border-bottom:1px solid #d1d9e0;padding:10px 0;margin:0}
label{display:inline-block;margin-right:14px}textarea,input[type=text]{width:100%;font:inherit;box-sizing:border-box}
.levels{color:#59636e;font-size:14px}pre{white-space:pre-wrap;font-size:13px}
button{font:inherit;padding:8px 18px;margin:28px 0}
"""

SCRIPT = """
const store = "rating-v1";
const fields = () => [...document.querySelectorAll("input:not(.na):not(.plot),textarea")];
const plots = () => [...document.querySelectorAll("input.plot")];
const na = () => [...document.querySelectorAll("input.na")];
const save = () => {
  localStorage.setItem(store, JSON.stringify(fields().map(f => f.type === "radio" ? f.checked : f.value)));
  localStorage.setItem(store + "-plots", JSON.stringify(plots().filter(f => f.checked).map(f => [f.name, f.value])));
  localStorage.setItem(store + "-na", JSON.stringify(na().filter(f => f.checked).map(f => f.name)));
};
const old = JSON.parse(localStorage.getItem(store) || "null");
if (old) fields().forEach((f, i) => { if (f.type === "radio") f.checked = old[i]; else f.value = old[i] || ""; });
(JSON.parse(localStorage.getItem(store + "-na") || "[]")).forEach((v, i) => {
  const name = typeof v === "string" ? v : v && `r${i}-factual_consistency`;
  na().forEach(f => { if (f.name === name) f.checked = true; });
});
(JSON.parse(localStorage.getItem(store + "-plots") || "[]")).forEach(([name, value]) => {
  plots().forEach(f => { if (f.name === name && f.value === value) f.checked = true; });
});
document.addEventListener("input", save);
const quote = v => '"' + String(v).replaceAll('"', '""') + '"';
document.getElementById("download").onclick = () => {
  const rater = document.getElementById("rater").value.trim(), missing = [];
  const rows = [["run_id", "rater", ...CRITERIA, ...PLOTS, "comment"].join(",")];
  RUNS.forEach((run, i) => {
    const scores = CRITERIA.map(c => (document.querySelector(`input[name="r${i}-${c}"]:checked`) || {}).value || "");
    const seen = PLOTS.map(c => (document.querySelector(`input[name="r${i}-${c}"]:checked`) || {}).value || "");
    const open = PLOTS.some((c, k) => !seen[k] && document.querySelector(`input[name="r${i}-${c}"]`));
    if (scores.includes("") || open) missing.push(String.fromCharCode(65 + i));
    rows.push([run, rater, ...scores.map(s => s === "n/a" ? "" : s), ...seen, document.getElementById("comment" + i).value].map(quote).join(","));
  });
  if (!rater) return alert("Please enter your name at the top.");
  if (missing.length && !confirm("Not complete yet: " + missing.join(", ") + ". Save anyway?")) return;
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([rows.join("\\n") + "\\n"], {type: "text/csv"}));
  a.download = "human_scores.csv";
  a.click();
};
"""


def texts(condition):
    """[(run id, report text)] of one system; seeds without a text are left out."""
    found = []
    for result in sorted(config.EXPERIMENTS_DIR.glob(f"{condition}/{PERSON}_1/s*/*/result.json")):
        text = report_quality_for_dir(result.parent)["report_text"]     # the text the judge gets
        if text.strip():
            found.append((result.parent.relative_to(config.EXPERIMENTS_DIR).as_posix(), text))
    return found


def reports():
    """[(run id, report text)]: the sample, shuffled."""
    pick, out = random.Random(PICK_SEED), []
    for condition, n in SAMPLE.items():
        found = texts(condition)
        if len(found) < n:
            raise SystemExit(f"{condition}: only {len(found)} reports with text, {n} wanted")
        out += pick.sample(found, n)
    pick.shuffle(out)
    return out


def question(i, name):
    c = RUBRIC[name]
    buttons = "".join(f'<label><input type="radio" name="r{i}-{name}" value="{k}"> {k}</label>' for k in c["levels"])
    buttons += f'<label><input type="radio" class="na" name="r{i}-{name}" value="n/a"> n/a</label>'
    levels = " · ".join(f"{k} = {escape(v)}" for k, v in c["levels"].items())
    return f'<fieldset><b>{name}</b>: {escape(c["question"].replace("FACTS below", "FACTS above"))}<div class="levels">{levels}</div>{buttons}</fieldset>'


def plot_block(i, run):
    files = sorted((config.EXPERIMENTS_DIR / run / "outputs").glob("*.png"))
    out = f"<h3>Plots ({len(files)})</h3>" + (_figures(files) or "<p><i>no plot saved</i></p>")
    for name, (text, levels) in PLOTS.items():
        options = [*levels] if levels else ["yes", "no"]
        options += ["n/a"] * bool(levels)           # yes/no questions are facts
        buttons = "".join(f'<label><input type="radio" class="plot" name="r{i}-{name}" value="{v}"> {v}</label>' for v in options)
        hint = " · ".join(f"{k} = {escape(v)}" for k, v in levels.items())
        out += f'<fieldset><b>{name}</b>: {escape(text)}<div class="levels">{hint}</div>{buttons}</fieldset>'
    return out


def rating():
    sample = reports()
    cards = "".join(
        f'<article><h2>Report {chr(65 + i)}</h2><div class="text">{escape(text.strip())}</div>'
        f'{"".join(question(i, c) for c in CRITERIA)}{plot_block(i, run)}<p>Comment (optional)</p><textarea id="comment{i}" rows="2"></textarea></article>'
        for i, (run, text) in enumerate(sample))
    data = f"const RUNS = {json.dumps([run for run, _ in sample])}, CRITERIA = {json.dumps(CRITERIA)}, PLOTS = {json.dumps([*PLOTS])};"
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Evaluate Reports</title><style>{CSS}{EXTRA}</style></head>'
            f'<body><h1>Evaluate Reports</h1><p class="meta">{len(sample)} randomly selected reports. We are judging based on the text also the '
            f'model judge sees (without plots). The plot questions under each report are answered from the plots. Please check, if the saving button works before filling the entire report. When filled fully, '
            f'save the report under downloads (this should happen automatically) and then move it to our project folder with your name added '
            f'as suffix. </p>'
            f'<h2>Reference facts (ground truth, the judge gets them too)</h2><pre>{escape(reference_facts())}</pre>'
            f'<p>Name</p><input type="text" id="rater">{cards}<button id="download">Save human_scores.csv</button>'
            f'<script>{data}{SCRIPT}</script></body></html>')
    out = config.ROOT / "results" / "rating.html"
    out.write_text(page, encoding="utf-8")
    out.with_name("rating_key.txt").write_text(
        "".join(f"Report {chr(65 + i)} = {run}\n" for i, (run, _) in enumerate(sample)), encoding="utf-8")
    print(out)


def judge():
    """judge.json into every report folder. Scores are not printed, so rating stays blind. Finished ones are skipped."""
    todo = [(run, text) for condition in SAMPLE for run, text in texts(condition)]
    failed = []
    for i, (run, text) in enumerate(todo, 1):
        folder = config.EXPERIMENTS_DIR / run
        if not (folder / "judge.json").exists() and judge_report(folder, text).get("scores") is None:
            failed.append(run)
        print(f"{i}/{len(todo)}", flush=True)
    print(f"done, {len(failed)} without a score (run again to retry)")


def code_folders():
    """Version folders whose script is the model's own: the seven systems without M4 and S1."""
    return [f.parent for condition in SAMPLE if condition not in HARNESS
            for f in sorted(config.EXPERIMENTS_DIR.glob(f"{condition}/{PERSON}_1/s*/*/code.py"))]


def blind_codes():
    """{label: version folder}, in a fixed random order."""
    found = code_folders()
    random.Random(PICK_SEED).shuffle(found)
    return {f"C{i:02d}": folder for i, folder in enumerate(found, 1)}


def claude_code_packet():
    """Each script inside the exact prompt of the local code judge, without system names, for Claude."""
    out = Path(sys.argv[2])
    out.mkdir(parents=True)
    for label, folder in blind_codes().items():
        messages = code_messages((folder / "code.py").read_text(encoding="utf-8"))
        (out / f"{label}.txt").write_text("\n\n".join(m["content"] for m in messages) + "\n", encoding="utf-8")
    print(len(blind_codes()), "scripts")


def claude_code_merge():
    """ratings.csv of Claude (labels C01..) -> results/claude_code_scores.csv."""
    folders = blind_codes()
    rows = list(csv.DictReader(open(sys.argv[2], encoding="utf-8")))
    if {r["script"] for r in rows} != set(folders):
        raise SystemExit("labels do not match the packet")
    out = config.ROOT / "results" / "claude_code_scores.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, ["run_id", "rater", *CODE, "comment"])
        writer.writeheader()
        for r in sorted(rows, key=lambda r: folders[r["script"]]):
            run = folders[r.pop("script")].relative_to(config.EXPERIMENTS_DIR).as_posix()
            writer.writerow({"run_id": run, "rater": "claude-sonnet-5-6", **r})
    print(out, len(rows))


def blind_reports():
    """{label: (run id, text)}: every report the local judge rates, in a fixed random order."""
    found = [r for condition in SAMPLE for r in texts(condition)]
    random.Random(PICK_SEED).shuffle(found)
    return {f"R{i:02d}": r for i, r in enumerate(found, 1)}


def claude_packet():
    """A folder without system names and without any ratings, for a second rater model (Claude)."""
    out = Path(sys.argv[2])
    out.mkdir(parents=True)
    for label, (run, text) in blind_reports().items():
        (out / f"{label}.txt").write_text(text.strip() + "\n", encoding="utf-8")
        for k, plot in enumerate(sorted((config.EXPERIMENTS_DIR / run / "outputs").glob("*.png")), 1):
            shutil.copy(plot, out / f"{label}_plot{k}.png")
    rules = ["# Rating task", "REFERENCE FACTS (ground truth):", reference_facts(), "## Text criteria (judge the text file only)"]
    for name, c in RUBRIC.items():
        rules.append(f"{name}: {c['question'].replace('FACTS below', 'FACTS above')}  "
                     + " | ".join(f"{k} = {v}" for k, v in c["levels"].items()) + " | n/a = cannot be judged")
    rules.append("## Plot criteria (judge the plot images of that report only)")
    for name, (question, levels) in PLOTS.items():
        rules.append(f"{name}: {question}  " + (" | ".join(f"{k} = {v}" for k, v in levels.items()) + " | n/a" if levels else "yes | no"))
    rules.append("A report without plot files: plot_exists no, plot_answers, plot_correct and plot_form n/a, plot_extra no.")
    (out / "rules.md").write_text("\n\n".join(rules) + "\n", encoding="utf-8")
    print(len(blind_reports()), "reports,", len(list(out.glob("*.png"))), "plots")


def claude_merge():
    """ratings.csv of the Claude rater (labels R01..) -> results/claude_scores.csv (run ids)."""
    runs = blind_reports()
    rows = list(csv.DictReader(open(sys.argv[2], encoding="utf-8")))
    if {r["report"] for r in rows} != set(runs):
        raise SystemExit("labels do not match the packet")
    out = config.ROOT / "results" / "claude_scores.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, ["run_id", "rater", *CRITERIA, *PLOTS, "comment"])
        writer.writeheader()
        for r in sorted(rows, key=lambda r: runs[r["report"]][0]):
            label = r.pop("report")
            writer.writerow({"run_id": runs[label][0], "rater": "claude-sonnet-5-6", **r})
    print(out, len(rows))


def scores_of(path):
    return {r["run_id"]: r for r in csv.DictReader(path.open(encoding="utf-8"))} if path.exists() else {}


def compare(mine, other, name):
    """'within 1 point / compared' (yes/no questions: 'equal / compared'); n/a on either side is left out."""
    pairs = [(mine[k].get(name, ""), other[k].get(name, "")) for k in mine if k in other]
    if name in PLOTS and not PLOTS[name][1]:
        pairs = [(a, b) for a, b in pairs if a and b]
        return f"{sum(a == b for a, b in pairs)}/{len(pairs)}" if pairs else "-"
    pairs = [(int(a), int(b)) for a, b in pairs if str(a).isdigit() and str(b).isdigit()]
    return f"{sum(abs(a - b) <= 1 for a, b in pairs)}/{len(pairs)}" if pairs else "-"


LIMIT = 0.8                     # usable: at least this share of the ratings within 1 point
HUMANS = ("vanessa", "jan")     # results/human_scores_<name>.csv: the same 10 reports, rated without system names


def human_scores():
    return {name: scores_of(config.ROOT / "results" / f"human_scores_{name}.csv") for name in HUMANS}


def pooled(humans, other, name):
    """compare() over all human raters together: every rated report counts once per rater."""
    counts = [tuple(map(int, cell.split("/"))) for r in humans.values() if (cell := compare(r, other, name)) != "-"]
    return f"{sum(h for h, _ in counts)}/{sum(n for _, n in counts)}" if counts else "-"


def usable(cell):
    hit, _, n = cell.partition("/")
    return bool(n) and int(hit) / int(n) >= LIMIT


def local_scores():
    """The grades of the local judge, by run id."""
    return {f.parent.relative_to(config.EXPERIMENTS_DIR).as_posix():
            {k: str(v) for k, v in (json.loads(f.read_text(encoding="utf-8")).get("scores") or {}).items()}
            for c in SAMPLE for f in config.EXPERIMENTS_DIR.glob(f"{c}/{PERSON}_1/s*/*/judge.json")}


def table(head, rows):
    cell = lambda tag, row: "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in row)      # noqa: E731
    return f"<table><tr>{cell('th', head)}</tr>" + "".join(f"<tr>{cell('td', r)}</tr>" for r in rows) + "</table>"


def mean(values):
    return sum(values) / len(values)


def failed_executions(condition):
    """'failed/all (share)' script executions of one system over all computers, from the traces of the finished seeds."""
    events = [json.loads(line) for f in config.EXPERIMENTS_DIR.glob(f"{condition}/*_[0-9]*/s*/trace.jsonl")
              if any(f.parent.glob("*/result.json"))
              for line in f.read_text(encoding="utf-8").splitlines()]
    runs = [e for e in events if e["kind"] == "exec"]
    failed = sum(e["exit_code"] != 0 for e in runs)
    return f"{failed}/{len(runs)} ({failed / len(runs):.0%})" if runs else "-"


DECISION = "M4_team_v2"          # decided by the group on 2026-12-30
STORY_CSS = (".decision{border:2px solid #1a7f37;background:#f0fff4;padding:4px 20px;border-radius:8px}"
             ".meaning{background:#f6f8fa;border-left:4px solid #0969da;padding:10px 14px}table{font-size:14px}")


def meaning(text):
    return f'<p class="meaning"><b>What this means:</b> {text}</p>'


def story(runs):
    """The interpretation on the overview. The sentences are written by hand, every number is read from the results."""
    value = lambda c, key="score": float(runs[c][key])                                  # noqa: E731
    one = lambda c: f"{value(c):.1f}"                                                   # noqa: E731
    k = lambda c: f"{value(c, 'tokens') / 1000:.0f}k"                                   # noqa: E731
    results = config.ROOT / "results"
    humans, claude, local = human_scores(), scores_of(results / "claude_scores.csv"), local_scores()
    local_ok = [c for c in CRITERIA if usable(pooled(humans, local, c))]
    claude_ok = [c for c in [*CRITERIA, *PLOTS] if usable(pooled(humans, claude, c))]
    m4_form = judge_values(DECISION + "/", claude, "plot_form")
    m4_human = " and ".join(judge_values(DECISION + "/", r, "plot_form") for r in humans.values())
    share = value(DECISION, "tokens") / value("S1_single_v2", "tokens")
    return {
        "decision": (
            '<div class="decision"><h2>Our decision: M4, the team of agents</h2>'
            f"<p><b>Score {one(DECISION)} of 100</b> with <b>{k(DECISION)} tokens per seed</b>.</p><ul>"
            f"<li>Better and cheaper than P3, the system it builds on (score {one('P3_steps')}, {k('P3_steps')} tokens).</li>"
            f"<li>As good as the single agent S1 (score {one('S1_single_v2')}), with {share:.0%} of its tokens ({k('S1_single_v2')}).</li>"
            f"<li>The price for the quality: about {value(DECISION, 'tokens') / value('R3_2c', 'tokens'):.0f} times the tokens of the "
            f"simple reflection R3 (score {one('R3_2c')}, {k('R3_2c')}).</li>"
            f"<li><b>M3 (version 3) scores higher: {one('M3_eda_v3')} with {k('M3_eda_v3')} tokens</b>, but it ran on "
            f"{runs['M3_eda_v3']['runs']} only, and no judge or human has rated its reports. M4 was built because the summaries of M3 "
            "leave out the development over the months (still true for version 3). That is half of the research question, and the score "
            "does not notice it.</li></ul></div>"),
        "errors": meaning("We built each step against an error we had seen: crashes led to reflection and tools, wrong values "
                          "and missing parts to planning and roles."),
        "cost": meaning(
            f"More expensive is not automatically better. M2 (several roles, {k('M2_manager')} tokens) scores {one('M2_manager')}, below "
            f"P3 with one agent ({one('P3_steps')}): roles alone do not help. The jump to M3, M4 and S1 comes with much stronger support "
            "in code. Between M4 and S1, the team wins on cost."),
        "agreement": meaning(
            "We trust a judge only where it matches the human ratings. Local judge: " + (", ".join(local_ok) or "none")
            + ". Claude: " + (", ".join(claude_ok) or "none") + ". The two complement each other."),
        "machines": meaning(
            "M4 and S1 give almost the same result on every computer. The earlier systems differ much more, "
            "so small differences between them prove nothing. A system that ran on one computer only is not confirmed."),
        "fails": (
            "<h2>What still fails</h2><ul>"
            "<li>M4 still needs retries: more than a quarter of its script runs fail.</li>"
            f"<li>Readability of the M4 plots is only medium (Claude: {m4_form} of 5). The two human raters gave the one rated M4 report "
            f"{m4_human}.</li>"
            f"<li>The score is close to its ceiling and does not look at the plots: {one(DECISION)} does not mean that nothing is wrong.</li>"
            "<li>Much of the quality of M4 comes from code that we wrote, not from the model.</li>"
            "<li>Without the critic the score is the same, so this role has not shown its value.</li></ul>"),
    }


# Decision path: node -> (column, the node it was built on, on the chosen path, number in the table below)
NODES = {
    "B1_original_prompt": (0, None, True, 0), "B2_schema": (1, "B1_original_prompt", True, 1), "B3_shims": (2, "B2_schema", True, 2),
    "B4_strong": (3, "B3_shims", True, 3), "R1_2a": (4, "B4_strong", False, 0), "R2_2b": (5, "R1_2a", False, 4),
    "R3_2c": (6, "R2_2b", False, 0), "T1_3a": (7, "B4_strong", True, 0), "T2_3b": (8, "T1_3a", True, 5),
    "P1_plan_text": (9, "T2_3b", True, 6), "P2_plan_json": (10, "P1_plan_text", True, 0), "P3_steps": (11, "P2_plan_json", True, 7),
    "M1_linear": (12, "P3_steps", False, 0), "M2_manager": (13, "M1_linear", False, 8), "M3_eda_v3": (14, "P3_steps", True, 9),
    "M4_team_v2": (15, "M3_eda_v3", True, 10), "S1_single_v2": (16, None, False, 0),      # comparison, no line
}
STEPS = (("Baseline", 0, 3), ("Reflection", 4, 6), ("Tools", 7, 8), ("Planning", 9, 11), ("Multi-agent", 12, 16))
CHANGES = (   # number, error we saw, what we changed, node before, node after, what followed
    (1, "wrong column names guessed", "column names in the prompt", "B1_original_prompt", "B2_schema", "kept"),
    (2, "pandas and numpy type errors", "small helpers in the sandbox (shims)", "B2_schema", "B3_shims", "kept"),
    (3, "invented definitions of a strong flare", "definition in the prompt", "B3_shims", "B4_strong", "kept"),
    (4, "the code crashes", "reflection: the model sees its output", "B4_strong", "R2_2b", "idea carried into the tool loop"),
    (5, "one attempt is not enough", "tool loop: errors go back to the model", "B4_strong", "T2_3b", "kept: planning needs a loop"),
    (6, "wrong values, missing parts", "a plan in the prompt", "T2_3b", "P1_plan_text", "did not help"),
    (7, "the plan is not followed", "one model call per plan step", "P2_plan_json", "P3_steps", "kept: big gain"),
    (8, "one agent does everything", "roles with a manager", "P3_steps", "M2_manager", "did not help"),
    (9, "crashes and wrong values remain", "roles with fixed jobs and much more code", "P3_steps", "M3_eda_v3", "kept: big gain"),
    (10, "summaries leave out the months, weak critic", "feedback between the roles, follow-up questions", "M3_eda_v3", "M4_team_v2", "our system"),
)


TIP = """<div id="tip" style="display:none;position:fixed;max-width:320px;white-space:pre-line;background:#1f2328;color:#fff;
padding:8px 12px;border-radius:6px;font:13px system-ui,sans-serif;pointer-events:none;z-index:9"></div><script>
const tip = document.getElementById("tip");
document.querySelectorAll("[data-tip]").forEach(e => {
  e.addEventListener("mousemove", m => {
    tip.textContent = e.dataset.tip;
    tip.style.display = "block";
    tip.style.left = Math.min(m.clientX + 14, innerWidth - tip.offsetWidth - 8) + "px";
    tip.style.top = Math.min(m.clientY + 14, innerHeight - tip.offsetHeight - 8) + "px";
  });
  e.addEventListener("mouseleave", () => tip.style.display = "none");
});
</script>"""


# one colour per step of the series (first letter of the condition); S1 is the single-agent comparison
PHASES = {"B": ("Baseline", "#257de0"), "R": ("Reflection", "#f47230"), "T": ("Tools", "#00b894"), "P": ("Planning", "#f2a600"),
          "M": ("Multi-agent", "#ee7fac"), "S": ("S1: single agent, comparison for M4", "#8c959f")}


def colour_of(condition):
    return PHASES[condition[0]][1]


def legend():
    items = "".join(f'<span style="margin-right:20px;white-space:nowrap"><span style="display:inline-block;width:12px;height:12px;'
                    f'border-radius:6px;background:{colour};margin-right:6px"></span>{name}</span>' for name, colour in PHASES.values())
    return f'<p style="font-size:14px">{items}</p>'


def path_chart(value):
    """Score (y) along the decisions (x): the chosen path in blue, side branches in grey."""
    x = lambda column: 62 + column * 54                             # noqa: E731
    y = lambda score: 610 - score * 5.5                             # noqa: E731
    out = ['<svg viewBox="0 0 960 670" role="img" aria-label="Score along our decisions" '
           f'style="width:100%;font:12px system-ui,sans-serif">']
    for tick in range(0, 101, 20):
        out.append(f'<line x1="36" x2="950" y1="{y(tick)}" y2="{y(tick)}" stroke="#e6e8eb"/>'
                   f'<text x="28" y="{y(tick) + 4}" text-anchor="end" fill="#59636e">{tick}</text>')
    out.append('<text x="4" y="20" fill="#59636e">score</text>')
    for name, first, last in STEPS:
        out.append(f'<line x1="{x(first) - 22}" x2="{x(last) + 22}" y1="642" y2="642" stroke="{PHASES[name[0]][1]}" stroke-width="6"/>'
                   f'<text x="{(x(first) + x(last)) / 2}" y="659" text-anchor="middle" fill="#1f2328">{name}</text>')
    for chosen in (False, True):                                    # the chosen path on top
        for name, (column, base, path, _) in NODES.items():
            if base and path == chosen:
                x1, y1, x2, y2 = x(NODES[base][0]), y(value(base)), x(column), y(value(name))
                out.append(f'<path d="M{x1} {y1} L{x2} {y2}" fill="none" '
                           + f'stroke="{colour_of(name)}" ' + ('stroke-width="3.5"/>' if path else 'stroke-width="1.8" stroke-dasharray="5 5"/>'))
    for name, (column, _, path, number) in NODES.items():
        score, short = value(name), name.split("_")[0]
        colour = colour_of(name)
        lines = [f"{name}: score {score:.1f}"]                          # the tooltip: the row of the table below
        for n, error, change, before, after, then in CHANGES:
            if n == number:
                lines += [f"No. {n}", f"Error we saw: {error}", f"What we changed: {change}",
                          f"Score: {value(before):.0f} → {value(after):.0f}", f"Result: {then}"]
        tip = escape("\n".join(lines)).replace("\n", "&#10;")
        out.append(f'<g data-tip="{tip}" style="cursor:pointer">')
        out.append(f'<circle cx="{x(column)}" cy="{y(score)}" r="{11 if name == DECISION else 7}" fill="{colour}" stroke="#fff" '
                   f'stroke-width="2"/>'
                   f'<text x="{x(column)}" y="{y(score) - 12}" text-anchor="middle" fill="#1f2328">{score:.0f}</text>'
                   f'<text x="{x(column)}" y="630" text-anchor="middle" fill="#59636e">{short}</text>')
        if number:
            out.append(f'<circle cx="{x(column)}" cy="{y(score) + 19}" r="9" fill="#fff" stroke="{colour}" stroke-width="1.5"/>'
                       f'<text x="{x(column)}" y="{y(score) + 23}" text-anchor="middle" fill="#1f2328">{number}</text>')
        out.append("</g>")
    rows = [(n, error, change, f"{value(before):.0f} → {value(after):.0f}", then) for n, error, change, before, after, then in CHANGES]
    return ("<h2>Our path: error, change, score</h2><p class='meta'>Hover over a point for details. Colour: the step of the series. Solid line: the path we built on, dashed: side branches. "
            "Mean over the runs of all computers; small differences prove nothing. T3-T6 (more tools) are left out: no clear gain. "
            "M3 is its last version, which was finished after M4 had been designed from versions 1 and 2.</p>"
            + legend() + "".join(out) + "</svg>" + table(("No.", "Error we saw", "What we changed", "Score", "Result"), rows))


# the order of the series; a condition that is not listed here is added at the end, so no run can be missing
ORDER = ("B1_original_prompt", "B2_schema", "B3_shims", "B4_strong", "R1_2a", "R2_2b", "R3_2c", "T1_3a", "T2_3b", "T3_submit",
         "T4_d8", "T5_check", "T6_submit_hint", "P1_plan_text", "P2_plan_json", "P3_steps", "M1_linear", "M2_manager",
         "M3_eda", "M3_eda_v2", "M3_eda_v3", "M4_team", "M4_team_v2", "M4_no_critic", "M4_no_followup", "M4_no_state",
         "M4_no_verify", "M4_no_typed", "M4_no_reseed", "S1_single", "S1_single_v2")
COMPUTERS = {"vanessa": "computer 1 (Vanessa)", "jan": "computer 2 (Jan)", "mischa": "computer 3 (Mischa)"}
SLOW = "mischa"                 # several times slower per model call, so its model time is not averaged with the others


def everything(conditions):
    """Every condition with a result, in the order of the series."""
    return [c for c in ORDER if c in conditions] + sorted(c for c in conditions if c not in ORDER)


def main_versions(conditions):
    """For the cost charts: without the M4 tests ("no ...") and older versions, whose dots would cover each other."""
    old = ("M3_eda", "M3_eda_v2", "M4_team", "S1_single")
    return sorted((c for c in everything(conditions) if c not in old and not c.startswith("M4_no")), key=lambda c: c == DECISION)


def label(condition):
    names = {"M3_eda": "M3 v1", "M3_eda_v2": "M3 v2", "M3_eda_v3": "M3 v3", "M4_team": "M4 v1", "S1_single": "S1 v1"}
    if condition in names:
        return names[condition]
    return condition.replace("_", " ") if condition.startswith("M4_no") else condition.split("_")[0]


def load_conditions(runs):
    """{condition: row}: the mean over the runs of all computers (results/conditions.csv), plus the computers and the model time."""
    with (config.ROOT / "results" / "conditions.csv").open(encoding="utf-8") as f:
        rows = {r["condition"]: r for r in csv.DictReader(f)}
    for c, row in rows.items():
        own = [r for r in runs.values() if r["condition"] == c]
        people = sorted({r["person"] for r in own}, key=[*COMPUTERS].index)
        row["runs"] = f"{len(own)} computer{'s' * (len(own) > 1)}"
        row["people"] = ", ".join(p.capitalize() for p in people)
        times = [float(r["llm_seconds"]) for r in own if r["person"] != SLOW and r["llm_seconds"]]
        row["llm_seconds"] = mean(times) if times else row["llm_seconds"]
    return rows


# cost measure: column in runs.csv -> (low, high, ticks, axis title, "few ...")
COSTS = {
    "tokens": (1500, 230000, {2000: "2k", 5000: "5k", 10000: "10k", 20000: "20k", 50000: "50k", 100000: "100k", 200000: "200k"},
               "tokens per seed", "few tokens"),
    "llm_seconds": (55, 1150, {60: "1 min", 120: "2 min", 300: "5 min", 600: "10 min", 900: "15 min"},
                    "model time per seed", "little time"),
}


def cost_chart(runs, key, bubbles=False):
    """One dot per system: one cost measure (x, logarithmic) against score (y). Top left is good."""
    low, high, ticks, title, few = COSTS[key]
    most = max(float(runs[c]["tokens"]) for c in main_versions(runs))
    size = lambda tokens: 36 * math.sqrt(tokens / most)        # the AREA of a bubble is proportional to the tokens
    x = lambda cost: 60 + math.log10(cost / low) / math.log10(high / low) * 860             # noqa: E731
    y = lambda score: 600 - score * 5.6                                                     # noqa: E731
    out = [f'<svg class="cost" data-cost="{"bubbles" if bubbles else key}" viewBox="0 0 960 660" role="img" aria-label="Score against {title}" '
           f'style="width:100%;font:15px system-ui,sans-serif{"" if bubbles else ";display:none"}">']
    for tick in range(0, 101, 20):
        out.append(f'<line x1="60" x2="940" y1="{y(tick)}" y2="{y(tick)}" stroke="#e6e8eb"/>'
                   f'<text x="50" y="{y(tick) + 5}" text-anchor="end" fill="#59636e">{tick}</text>')
    for tick, text in ticks.items():
        out.append(f'<line x1="{x(tick):.0f}" x2="{x(tick):.0f}" y1="{y(100)}" y2="{y(0)}" stroke="#f0f1f3"/>'
                   f'<text x="{x(tick):.0f}" y="624" text-anchor="middle" fill="#59636e">{text}</text>')
    out.append('<text x="10" y="24" fill="#59636e">score</text>'
               f'<text x="500" y="652" text-anchor="middle" fill="#59636e">{title} (logarithmic)</text>'
               f'<text x="70" y="24" fill="#1a7f37" font-weight="600">↖ better: high score, {few}</text>')
    if bubbles:                                                 # size key, bottom right
        out.append('<text x="690" y="500" fill="#59636e">bubble area = tokens per seed</text>')
        for i, tokens in enumerate((10000, 50000, 190000)):
            out.append(f'<circle cx="{715 + i * 80}" cy="540" r="{size(tokens):.1f}" fill="none" stroke="#59636e"/>'
                       f'<text x="{715 + i * 80}" y="592" text-anchor="middle" fill="#59636e">{tokens // 1000}k</text>')
    points = {}
    for c in main_versions(runs):                               # our system last: on top
        row = runs[c]
        points[c] = (x(float(row[key])), y(float(row["score"])), row)
    radius = {c: size(float(row["tokens"])) if bubbles else 13 if c == DECISION else 8 for c, (_, _, row) in points.items()}
    taken = [(px - radius[c], py - radius[c], px + radius[c], py + radius[c]) for c, (px, py, _) in points.items()]
    names = []
    for c in sorted(main_versions(runs), key=lambda c: c != DECISION):                                      # our system gets its place first
        px, py, row = points[c]
        width = len(label(c)) * 8.6
        gaps = [radius[c] + 5, radius[c] + 14, radius[c] + 26]
        places = [(px + gap, py + dy) for gap in gaps for dy in (5, -12, 22)]
        places += [(px - gap - width, py + dy) for gap in gaps for dy in (5, -12, 22)]
        places += [(px - width / 2, py + dy) for dy in (-radius[c] - 6, radius[c] + 16, -radius[c] - 22, radius[c] + 32)]
        free = lambda at: not any(at[0] < r and at[0] + width > left and at[1] - 12 < bottom and at[1] + 2 > top   # noqa: E731
                                  for left, top, r, bottom in taken)
        tx, ty = next((at for at in places if free(at)), places[0])
        taken.append((tx, ty - 12, tx + width, ty + 3))
        lines = [f"{c}", f"Score: {float(row['score']):.1f}", f"Runs: {row['people']} ({row['n']} seeds)",
                 f"Tokens per seed: {float(row['tokens']) / 1000:.1f}k",
                 f"Model time per seed: {float(row['llm_seconds']) / 60:.1f} min", f"Strict facts: {float(row['facts']):.0f} %"]
        tip = escape("\n".join(lines)).replace("\n", "&#10;")
        out.append(f'<g data-tip="{tip}" data-phase="{c[0]}" style="cursor:pointer"><circle cx="{px:.0f}" cy="{py:.0f}" '
                   f'r="{radius[c]:.1f}" fill="{colour_of(c)}" '
                   f'fill-opacity="{0.7 if bubbles else 1}" stroke="{"#1f2328" if c == DECISION else "#fff"}" '
                   f'stroke-width="2"/></g>')
        names.append(f'<g data-phase="{c[0]}"><text x="{tx:.0f}" y="{ty:.0f}" fill="#1f2328" stroke="#fff" stroke-width="3" '
                     f'paint-order="stroke"{" font-weight=" + chr(34) + "700" + chr(34) if c == DECISION else ""}>{label(c)}</text></g>')
    out += names
    return "".join(out) + "</svg>"


SWITCH = """<script>
document.querySelectorAll("input[name=cost]").forEach(i => i.addEventListener("change", () =>
  document.querySelector(`svg.cost[data-cost="${i.value}"]`).style.display = i.checked ? "" : "none"));
document.querySelectorAll("button[data-toggle]").forEach(b => b.addEventListener("click", () => {
  const off = b.style.opacity !== "0.35";
  b.style.opacity = off ? "0.35" : "1";
  document.querySelectorAll(`svg.cost g[data-phase="${b.dataset.toggle}"]`).forEach(g => g.style.display = off ? "none" : "");
}));
</script>"""


def cost_section(runs):
    """Bubble chart by default, the two plain charts on request; a click on a legend entry hides or shows its systems."""
    switch = "".join(f'<label style="margin-right:20px"><input type="checkbox" name="cost" value="{key}"{checked}> {text}</label>'
                     for key, text, checked in (("bubbles", "Time and tokens", " checked"), ("tokens", "Tokens", ""),
                                                ("llm_seconds", "Model time", "")))
    buttons = "".join(f'<button type="button" data-toggle="{letter}" style="font:14px system-ui,sans-serif;background:none;border:0;'
                      f'padding:0;margin-right:20px;cursor:pointer"><span style="display:inline-block;width:12px;height:12px;'
                      f'border-radius:6px;background:{colour};margin-right:6px"></span>{name}</button>'
                      for letter, (name, colour) in PHASES.items())
    return (f"<p><b>Show:</b> {switch}</p><p>{buttons}</p>" + cost_chart(runs, "llm_seconds", bubbles=True) + cost_chart(runs, "tokens")
            + cost_chart(runs, "llm_seconds") + SWITCH)


# the five inputs of the score: column in runs.csv, name, what it means (the weights come from src/metrics.py)
INPUTS = (
    ("facts", "facts, strict", "share of the checked results that are correct"),
    ("facts_partial", "facts, partial", "the same, but a result per year earns the share of correct years"),
    ("ran", "finished", "the code ran to the end"),
    ("depth", "funnel depth", "how many of 8 stages the run passed: answered, code found, code ran, results found, clean JSON, all keys, one fact right, all facts right"),
    ("report", "report quality", "rule-based checks of code, results, text and plot files; not an LLM judge"),
)


def score_box():
    rows = [(name, f"{SCORE_WEIGHTS[key]:.0%}", text) for key, name, text in INPUTS]
    return ("<h2>What is the score?</h2><p>One number from 0 to 100 per run, computed by code against the ground truth: a weighted "
            "sum of five inputs, per seed, then averaged. <b>Higher is better.</b> Cost (tokens, seconds) is not part of it. It does "
            "not check what a plot shows.</p>" + table(("Input", "Weight", "Meaning"), rows))


def judge_values(run_prefix, ratings, name):
    """Mean of one criterion over the rated runs of one system, or '-'."""
    values = [int(r[name]) for run, r in ratings.items() if run.startswith(run_prefix) and str(r.get(name, "")).isdigit()]
    return f"{mean(values):.1f}" if values else "-"


# the four fields of the matrix: letter -> (pastel fill, border); not the colours of the steps
QUADRANTS = {"A": ("#ede9fe", "#7c3aed"), "B": ("#fee2e2", "#dc2626"), "C": ("#e0f2fe", "#0369a1"), "D": ("#f3e8dd", "#8d6e63")}
QUADRANT_CSS = ("".join(f".q{q}{{background:{fill}}}th.head{q}{{background:{edge};color:#fff;text-align:center}}"
                        f"h2.q{q},h3.q{q}{{border-left:8px solid {edge};padding:4px 10px}}" for q, (fill, edge) in QUADRANTS.items())
                # white space between the fields instead of lines
                + "table.fields{border-collapse:separate;border-spacing:6px 0;width:100%}table.fields td,table.fields th{padding:6px 10px}"
                  "table.matrix{border-spacing:8px}table.fields th.head{border-radius:8px 8px 0 0;font-size:15px}")
FIELDS = {"A": "end to end · objective", "B": "end to end · subjective", "C": "per step · objective", "D": "per step · subjective"}


def quadrant_table(head, rows, fields):
    """Two header rows: the field (A-D, over all its columns) and the column name. fields: one letter or '' per column."""
    cell = lambda tag, row: "".join(f'<{tag} class="{"q" + q if q else ""}">{escape(str(v))}</{tag}>' for v, q in zip(row, fields))  # noqa: E731
    top = "".join(f'<th class="head head{q}" colspan="{len(list(group))}">{q} &nbsp;{FIELDS[q]}</th>' if q else "<th></th>"
                  for q, group in itertools.groupby(fields))
    return (f'<table class="fields"><tr>{top}</tr><tr>{cell("th", head)}</tr>'
            + "".join(f"<tr>{cell('td', r)}</tr>" for r in rows) + "</table>")


def matrix_sections(runs, judged, text):
    """The 2x2 matrix as the story: the four views side by side first, then the details of each."""
    results = config.ROOT / "results"
    claude, humans = scores_of(results / "claude_scores.csv"), human_scores()
    code = scores_of(results / "claude_code_scores.csv")
    local = local_scores()
    value = lambda c, key: f"{float(runs[c][key]):.0f}"                                          # noqa: E731
    agree = []
    for c in [*CRITERIA, *PLOTS]:
        cells = [pooled(humans, local, c) if c in CRITERIA else "cannot (text only)", pooled(humans, claude, c)]
        trusted = [name for name, cell in zip(("local judge", "Claude"), cells) if "/" in cell and usable(cell)]
        agree.append((c, *cells, compare(*humans.values(), c), ", ".join(trusted) or "nobody"))
    short = {"answers_question": "question addressed", "factual_consistency": "facts in text", "plot_exists": "has a plot",
             "plot_answers": "plots show both parts", "plot_correct": "plot values correct", "plot_form": "plot readable",
             "plot_extra": "plots beyond the question"}
    columns = []                                        # (criterion, ratings used, header); a fixed rule, nothing picked by hand
    for name, _, _, _, judges in agree:
        judge = "local" if "local judge" in judges else "Claude"
        columns.append((name, local if judge == "local" else claude, f"{short.get(name, name)} ({judge}{'*' if judges == 'nobody' else ''})"))

    def grade(c, ratings, name):
        if name in PLOTS and not PLOTS[name][1]:        # yes/no question: share of yes
            answers = [r[name] for run, r in ratings.items() if run.startswith(c + "/") and r.get(name)]
            return f"{sum(a == 'yes' for a in answers) / len(answers):.0%} yes" if answers else "-"
        return judge_values(c + "/", ratings, name)

    views = [(label(c), value(c, "score"), *(grade(c, ratings, name) for name, ratings, _ in columns), failed_executions(c),
              judge_values(c + "/", code, "report_from_data") if c not in HARNESS else "not rated") for c in SAMPLE]
    scored = [(name, ratings) for (name, ratings, _), (*_, judges) in zip(columns, agree)
              if judges != "nobody" and not (name in PLOTS and not PLOTS[name][1])]        # no yes/no questions
    judge_score = lambda c: f"{mean([float(v) for n, r in scored if (v := judge_values(c + '/', r, n)) != '-']):.1f}"    # noqa: E731
    overview = [(label(c), value(c, "score"), judge_score(c), failed_executions(c),
                 judge_values(c + "/", code, "report_from_data") if c not in HARNESS else "not rated") for c in SAMPLE]
    claude_rows = []
    for c in SAMPLE:
        plots = [len(list((config.EXPERIMENTS_DIR / run / "outputs").glob("*.png"))) for run in claude if run.startswith(c + "/")]
        claude_rows.append((label(c), f"{mean(plots):.1f}" if plots else "-",
                            *(judge_values(c + "/", claude, n) for n in [*CRITERIA, "plot_answers", "plot_correct", "plot_form"])))
    end = [(label(c), f"{value(c, 'score')} ± {value(c, 'score_sd_seeds')}", *(value(c, key) for key in ("facts", "ran")), runs[c]["people"]) for c in SAMPLE]
    step = [(label(c), value(c, "depth"), failed_executions(c)) for c in SAMPLE]
    code_rows = [(label(c), *(judge_values(c + "/", code, n) for n in CODE)) for c in SAMPLE if c not in HARNESS]
    # the same questions on the same reports: one cell = human / Claude / local judge
    dash = lambda ratings, run, name: ratings.get(run, {}).get(name) or "–"                          # noqa: E731
    rated = sorted(set().union(*humans.values()))
    same = [(f"{label(run.split('/')[0])} {run.split('/')[2]}",
             *(" / ".join([*(dash(r, run, n) for r in humans.values()), dash(claude, run, n)]
                          + ([dash(local, run, n)] if n in CRITERIA else []))
               for n in [*CRITERIA, *PLOTS])) for run in rated]
    return (
        "<h2>2x2 matrix: four views on the same systems</h2>"
        + "<table class='fields matrix'><tr><th></th><th>objective: computed by code</th><th>subjective: a judge reads it again</th></tr>"
        + "".join(f"<tr><th>{row}</th>" + "".join(
              f'<td class="q{q}" style="border:2px solid {QUADRANTS[q][1]};border-radius:8px;width:42%;vertical-align:top">'
              f'<b style="color:{QUADRANTS[q][1]};font-size:20px">{q}</b><br>{what}</td>' for q, what in cells) + "</tr>"
              for row, cells in (
                  ("end to end<br>(the result)", (("A", "success score, strict facts<br><small>all systems</small>"),
                      ("B", f"local judge and Claude on report text and plots<br><small>{len(claude)} reports, {len(rated)} of them "
                            "also rated by two people</small>"))),
                  ("per step<br>(the script)", (("C", "funnel depth, failed executions<br><small>all systems</small>"),
                      ("D", f"Claude as judge on the code<br><small>{len(code)} scripts: B4, R3, T2, P3, M2 with 5 seeds each; "
                            "M4 and S1 are left out</small>")))))
        + "</table>"
        + meaning("Do the four views tell the same story? A subjective view counts only as far as its judge agrees with humans.")
        + "<h3>The four views side by side</h3><p><b>How to read the numbers:</b> score 0-100, higher is better. Judge grades 1-5: "
          "<b>1 is bad, 5 is good</b>. Failed executions: failed / all script runs (share), lower is better. A script run is every single time the generated code "
          "is executed, counted over all seeds of all computers: one per seed without a loop, more where the system may try again or works step by step.</p>"
        + f"<p><b>What is the judge score?</b> One number from 1 to 5 for the report (5 is best): the average of the {len(scored)} "
          "questions on which a judge matches the human ratings (" + ", ".join(short.get(n, n) for n, _ in scored) + "), all with "
          "the same weight. It is separate from the success score in A, which is computed by code.</p>"
        + "<p><b>Different runs behind the columns:</b> A and C use the runs of all computers. The reports and scripts in B and D come from "
          "computer 1 only. M3 is not in this table: nobody has rated its reports yet.</p>"
        + quadrant_table(("System", "success score (0-100)", "judge score (1-5)", "failed executions", "report built from data (Claude, 1-5)"),
                         overview, ("", "A", "B", "C", "D"))
        + "<details><summary>Show all ten questions behind B</summary><p class='meta'>Per question the judge that matches the human "
          "ratings is used; * = neither judge matches well enough, Claude is shown. Scroll sideways.</p><div style='overflow-x:auto'>"
        + quadrant_table(("System", *(head for _, _, head in columns)), [(v[0], *v[2:-2]) for v in views], ("", *"B" * len(columns)))
        + "</div></details>"
        + "<h2 class='qA'>A &nbsp;End to end, objective</h2>" + table(("System", "score 0-100 (± standard deviation over the seeds of a run)", "facts %", "finished %", "runs by"), end)
        + "<h2 class='qB'>B &nbsp;End to end, subjective</h2><h3>Can we trust the judges?</h3><p>Two people rated the same 10 reports, without system names. "
          "A judge is usable for a criterion if at least 80 % of its ratings are within 1 point (yes/no: equal), over both raters "
          "together. The last but one column shows how often the two people agree with each other.</p>"
        + table(("Criterion", "local judge", "Claude", "Vanessa vs Jan", "usable"), agree) + text["agreement"]
        + "<h3>The same questions on the same 10 reports</h3><p>Everybody answered the same questions. Each cell: "
          "<b>Vanessa / Jan / Claude / local judge</b> (the local judge reads no plots). Grades 1-5, 5 is best; – means n/a.</p>"
        + '<div style="overflow-x:auto;white-space:nowrap">' + table(("report", *CRITERIA, *PLOTS), same) + "</div>"
        + "<h3>Local judge (qwen3-4b) on the report text, mean 1-5 (5 is best)</h3>" + table(("System", "reports", *CRITERIA), judged)
        + "<p class='meta'>Only seeds that printed a text are judged, so systems with crashes look better here than they are.</p>"
        + "<h3>Second rater: Claude on text and plots, mean 1-5 (5 is best)</h3><p>A fresh Claude instance (claude-sonnet-5-6, not a local "
          "model), same 30 reports with their plots, without system names and without any other rating.</p>"
        + table(("System", "plots per report", *CRITERIA, "plot_answers", "plot_correct", "plot_form"), claude_rows)
        + "<h2 class='qC'>C &nbsp;Per step, objective</h2>" + table(("System", "funnel depth %", "failed executions"), step)
        + "<h2 class='qD'>D &nbsp;Per step, subjective: the code (Claude), mean 1-5 (5 is best)</h2>"
        + f"<p>{len(code)} scripts: B4, R3, T2, P3 and M2 with 5 seeds each. M4 and S1 are left out, because their scripts contain "
          "code that we wrote.</p>" + table(("System", *CODE), code_rows)
        + meaning("report_from_data separates the systems. A local code judge was tried and is not usable: it gave almost only 5s."))


def summary():
    with (config.ROOT / "results" / "runs.csv").open(encoding="utf-8") as f:
        single = {r["run"]: r for r in csv.DictReader(f)}
    runs = load_conditions(single)
    number = lambda row, key: f"{float(row[key]):.0f}" if row.get(key) else "-"                          # noqa: E731
    objective, costs, judged, machines = [], [], [], []
    for condition in everything(runs):
        row = runs[condition]
        objective.append((label(condition), row["people"], number(row, "score"), *(number(row, key) for key, _, _ in INPUTS)))
        costs.append((label(condition), failed_executions(condition), number(row, "tokens"), number(row, "llm_seconds")))
        cells = []
        for person in COMPUTERS:
            found = []
            for r in single.values():
                if r["condition"] == condition and r["person"] == person:
                    seeds = int(r["n"]) - int(r["infra"])
                    found.append(f"{number(r, 'score')} ({number(r, 'facts')} %)" + (f", {seeds} of 5 seeds" if seeds < 5 else ""))
            cells.append("; ".join(found) or "–")
        machines.append((condition, *cells))
    for condition in SAMPLE:
        run = f"{condition}/{PERSON}_1"
        scores = [json.loads(p.read_text(encoding="utf-8"))["scores"]
                  for p in config.EXPERIMENTS_DIR.glob(f"{run}/s*/*/judge.json")]
        judged.append((condition, len(scores), *(f"{mean([s[c] for s in scores]):.1f}" for c in CRITERIA if scores)))
    text = story(runs)
    body = (
        "<h1>Evaluation (interim)</h1><p class='meta'>Objective measures and cost: every run of every computer "
        f"({len(single)} runs of {len(runs)} systems, 5 seeds per run unless noted). Judges and ratings: seven systems, computer 1 only. "
        "One local model.</p>"
        + score_box()
        + text["decision"]
        + path_chart(lambda c: float(runs[c]["score"]))
        + "<h2>Observed errors and how they are measured</h2>" + table(("Observed error", "Measure"), (
            ("The code crashes", "finished runs, failed script executions"),
            ("Wrong values without an error", "strict facts against the ground truth"),
            ("False sentences in the report", "judge: factual_consistency"),
            ("Partial years not mentioned", "judge: caveats"),
            ("Missing, wrong or unreadable plots", "not in the score; rated by hand and by Claude")))
        + text["errors"]
        + "<h2>Quality and cost</h2><p class='meta'>One dot per system, mean over the runs of all computers. Older versions and the M4 tests are only in the tables, their dots would cover M4. Colour: the step of the series; M4, our "
          "system, has a dark ring. In the bubble chart the area shows the tokens. Tick a box to show the other charts; click a legend entry to hide or show its systems. Hover over a dot for details. <br><b>Tokens</b>: all text the model reads and writes in one seed. <b>Model time</b>: how long the model was busy in one "
          "seed, all model calls added up; running the generated code is not included. It depends on the computer: "
          "the much slower computer 3 is left out of the model time (not of the score and the tokens)."
          " The cost axes are logarithmic.</p>" + cost_section(runs) + "<details><summary>Show all numbers</summary><h3>The score and its five inputs (0-100)</h3>" + table(
            ("System", "runs by", "score", *(f"{name} ({SCORE_WEIGHTS[key]:.0%})" for key, name, _ in INPUTS)), objective)
        + "<h3>Not part of the score</h3>" + table(("System", "failed executions", "tokens per seed", "LLM seconds"), costs)
        + "</details>"
        + text["cost"]
        + matrix_sections(runs, judged, text)
        + "<h2>All runs, computer by computer: score (facts)</h2><p>– means: not run on this computer.</p>" + table(("System", *COMPUTERS.values()), machines)
        + text["machines"]
        + text["fails"]
        + "<h2>Limits</h2><ul>"
          "<li>One dataset, one research question, 5 seeds per run.</li>"
          "<li>Not every system ran on every computer. Some differences between systems are therefore partly differences between computers.</li>"
          "<li>An unfinished run counts as much as a complete one in the mean of its system.</li>"
          "<li>The judges are checked on 10 reports and two raters only: preliminary.</li>"
          "<li>Which judge we trust per question, and so the judge score, was fixed after seeing the results.</li>"
          "<li>The weights of the success score are our choice and are not tested.</li>"
          "<li>The local judge is the same model that writes the reports, and it sees no plots.</li>"
          "<li>Claude is not a local model, and another Claude session helped to build the systems it rates.</li>"
          "<li>The ratings of the code are not checked against human ratings.</li>"
          "<li>The answers_question rubric does not say whether a wrong answer still counts as an answer.</li>"
          "<li>M4 and S1 have far more support from code than the earlier systems; the comparison measures the whole system.</li></ul>")
    out = config.ROOT / "results" / "evaluation.html"
    out.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Evaluation</title><style>{CSS}'
                   f"{STORY_CSS}{QUADRANT_CSS}</style></head><body>{body}{TIP}</body></html>", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    commands = {"rating": rating, "judge": judge, "claude-packet": claude_packet, "claude-merge": claude_merge, "claude-code-packet": claude_code_packet, "claude-code-merge": claude_code_merge, "summary": summary}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    commands[sys.argv[1]]()
