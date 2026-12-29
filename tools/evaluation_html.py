"""HTML pages for the evaluation. Fixed code; only "judge" calls a model.

Run:  python tools/evaluation_html.py rating        10 reports without names, to rate them yourself
      python tools/evaluation_html.py judge         the LLM judge on all reports of the seven systems (needs Ollama)
      python tools/evaluation_html.py summary       the overview: results/evaluation.html (from results/, judge.json and ratings)
"rating" writes results/rating.html and results/rating_key.txt (which letter is which run: open it only after rating).
The page offers the ratings as human_scores.csv, in the format `python analyze.py --agreement` reads.
"""
import csv
import json
import random
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project folder: config.py, src/

import config  # noqa: E402
from src.evaluate import report_quality_for_dir  # noqa: E402
from src.judge import CRITERIA, RUBRIC, agreement, judge_report, reference_facts  # noqa: E402
from src.report_html import CSS, _figures  # noqa: E402

PERSON = "vanessa"              # all reports from one machine
SAMPLE = {"B4_strong": 2, "R3_2c": 1, "T2_3b": 1, "P3_steps": 2, "M2_manager": 2, "M4_team_v2": 1, "S1_single_v2": 1}
PICK_SEED = 7                   # fixed: the same 10 reports and the same order for everybody who rates

EXTRA = """
article{border-top:2px solid #d1d9e0;margin-top:40px}
.text{white-space:pre-wrap;background:#f6f8fa;padding:14px 16px;max-height:420px;overflow:auto}
fieldset{border:0;border-bottom:1px solid #d1d9e0;padding:10px 0;margin:0}
label{display:inline-block;margin-right:14px}textarea,input[type=text]{width:100%;font:inherit;box-sizing:border-box}
.levels{color:#59636e;font-size:14px}pre{white-space:pre-wrap;font-size:13px}
button{font:inherit;padding:8px 18px;margin:28px 0}
"""

SCRIPT = """
const store = "rating-v1";
const fields = () => [...document.querySelectorAll("input:not(.na),textarea")];
const na = () => [...document.querySelectorAll("input.na")];
const save = () => {
  localStorage.setItem(store, JSON.stringify(fields().map(f => f.type === "radio" ? f.checked : f.value)));
  localStorage.setItem(store + "-na", JSON.stringify(na().filter(f => f.checked).map(f => f.name)));
};
const old = JSON.parse(localStorage.getItem(store) || "null");
if (old) fields().forEach((f, i) => { if (f.type === "radio") f.checked = old[i]; else f.value = old[i] || ""; });
(JSON.parse(localStorage.getItem(store + "-na") || "[]")).forEach((v, i) => {
  const name = typeof v === "string" ? v : v && `r${i}-factual_consistency`;
  na().forEach(f => { if (f.name === name) f.checked = true; });
});
document.addEventListener("input", save);
const quote = v => '"' + String(v).replaceAll('"', '""') + '"';
document.getElementById("download").onclick = () => {
  const rater = document.getElementById("rater").value.trim(), missing = [];
  const rows = [["run_id", "rater", ...CRITERIA, "comment"].join(",")];
  RUNS.forEach((run, i) => {
    const scores = CRITERIA.map(c => (document.querySelector(`input[name="r${i}-${c}"]:checked`) || {}).value || "");
    if (scores.includes("")) missing.push(String.fromCharCode(65 + i));
    rows.push([run, rater, ...scores.map(s => s === "n/a" ? "" : s), document.getElementById("comment" + i).value].map(quote).join(","));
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


def rating():
    sample = reports()
    cards = "".join(
        f'<article><h2>Report {chr(65 + i)}</h2><div class="text">{escape(text.strip())}</div>'
        f'{"".join(question(i, c) for c in CRITERIA)}<p>Comment (optional)</p><textarea id="comment{i}" rows="2"></textarea></article>'
        for i, (_, text) in enumerate(sample))
    data = f"const RUNS = {json.dumps([run for run, _ in sample])}, CRITERIA = {json.dumps(CRITERIA)};"
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Evaluate Reports</title><style>{CSS}{EXTRA}</style></head>'
            f'<body><h1>Evaluate Reports</h1><p class="meta">{len(sample)} randomly selected reports. We are judging based on the text also the '
            f'model judge sees (without plots). Please check, if the saving button works before filling the entire report. When filled fully, '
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


# Ratings that are equal to grades Claude had suggested to the rater before: not an independent human judgement.
SUGGESTED = {"vanessa": {"M2_manager/vanessa_1/s103/5b", "B4_strong/vanessa_1/s101/v1", "B4_strong/vanessa_1/s103/v1"}}
LIMIT = 0.8                     # usable: at least this share of the ratings within 1 point


def table(head, rows):
    cell = lambda tag, row: "".join(f"<{tag}>{escape(str(v))}</{tag}>" for v in row)      # noqa: E731
    return f"<table><tr>{cell('th', head)}</tr>" + "".join(f"<tr>{cell('td', r)}</tr>" for r in rows) + "</table>"


def mean(values):
    return sum(values) / len(values)


def failed_executions(condition):
    """'failed/all' script executions of one system, from the traces."""
    events = [json.loads(line) for f in config.EXPERIMENTS_DIR.glob(f"{condition}/{PERSON}_1/s*/trace.jsonl")
              for line in f.read_text(encoding="utf-8").splitlines()]
    runs = [e for e in events if e["kind"] == "exec"]
    return f"{sum(e['exit_code'] != 0 for e in runs)}/{len(runs)}"


def agreement_tables():
    """One table per rater file results/human_scores*.csv: all reports, and without the suggested ones."""
    html = ""
    for path in sorted((config.ROOT / "results").glob("human_scores*.csv")):
        rows = list(csv.DictReader(path.open(encoding="utf-8")))
        rater = path.stem.removeprefix("human_scores_")
        own = [r for r in rows if r["run_id"] not in SUGGESTED.get(rater, set())]
        cut = config.ROOT / "results" / ".independent.csv"
        with cut.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, rows[0].keys())
            writer.writeheader()
            writer.writerows(own)
        every, independent = agreement(path, config.EXPERIMENTS_DIR), agreement(cut, config.EXPERIMENTS_DIR)
        cut.unlink()
        show = lambda a: f"{round(a['within_1'] * a['n'])}/{a['n']}"      # noqa: E731
        lines = [(c, show(every[c]), show(independent[c]), independent[c]["mae"], independent[c]["bias_judge_minus_human"],
                  "yes" if independent[c]["within_1"] >= LIMIT else "no") for c in CRITERIA if c in independent]
        html += (f"<h3>Rater: {escape(rater)}</h3>" + table(("Criterion", "within 1 point, all", "within 1 point, independent",
                 "mean abs. error", "judge minus human", "usable"), lines))
        if len(own) < len(rows):
            html += (f'<p class="warn">{len(rows) - len(own)} of {len(rows)} ratings are equal to grades that Claude had suggested to the '
                     f"rater. The column 'independent' and the last three columns leave them out.</p>")
    return html or "<p><i>no ratings yet</i></p>"


def summary():
    runs = {r["run"]: r for r in csv.DictReader((config.ROOT / "results" / "runs.csv").open(encoding="utf-8"))}
    number = lambda run, key: f"{float(runs[run][key]):.0f}" if runs.get(run, {}).get(key) else "-"      # noqa: E731
    objective, judged = [], []
    for condition in SAMPLE:
        run = f"{condition}/{PERSON}_1"
        objective.append((condition, number(run, "score"), number(run, "facts"), number(run, "ran"), number(run, "depth"),
                          failed_executions(condition), number(run, "tokens"), number(run, "llm_seconds")))
        scores = [json.loads(p.read_text(encoding="utf-8"))["scores"]
                  for p in config.EXPERIMENTS_DIR.glob(f"{run}/s*/*/judge.json")]
        judged.append((condition, len(scores), *(f"{mean([s[c] for s in scores]):.1f}" for c in CRITERIA if scores)))
    machines = [(c, *(f"{number(f'{c}/{p}_1', 'score')} ({number(f'{c}/{p}_1', 'facts')} %)" for p in ("vanessa", "jan")))
                for c in ("P3_steps", "M2_manager", "M4_team_v2", "S1_single_v2", "M4_no_typed")]
    figure = config.ROOT / "results" / "figures" / "cost_vs_score.png"
    body = (
        "<h1>Evaluation (interim)</h1><p class='meta'>Seven systems, one per step of the series. Runs of vanessa, 5 seeds each, one local "
        "model. Ratings of the other group members are still missing.</p>"
        "<h2>Observed errors and how they are measured</h2>" + table(("Observed error", "Measure"), (
            ("The code crashes", "finished runs, failed script executions"),
            ("Wrong values without an error", "strict facts against the ground truth"),
            ("False sentences in the report", "judge: factual_consistency"),
            ("Partial years not mentioned", "judge: caveats"),
            ("Wrong plots", "not measured; read by hand")))
        + "<h2>2x2 matrix</h2>" + table(("", "objective", "subjective"), (
            ("end to end", "success score, strict facts", "LLM judge on the report text"),
            ("per step", "funnel depth, failed executions", "LLM judge on the code (built, not run yet)")))
        + "<h2>Objective measures and cost</h2>" + table(
            ("System", "score 0-100", "facts %", "finished %", "funnel %", "failed executions", "tokens per seed", "LLM seconds"), objective)
        + (_figures([figure]) if figure.exists() else "")
        + "<h2>Judge on the report text (mean, 1-5)</h2>" + table(("System", "reports", *CRITERIA), judged)
        + "<p class='meta'>Only seeds that printed a text are judged, so systems with crashes look better here than they are.</p>"
        + "<h2>Is the judge usable? Agreement with human ratings</h2><p>Usable: at least 80 % of the ratings within 1 point, per criterion. "
          "10 reports, rated without system names.</p>" + agreement_tables()
        + "<h2>Same condition on two machines: score (facts)</h2>" + table(("Condition", "vanessa", "jan"), machines)
        + "<h2>Limits</h2><ul><li>Few comparisons per criterion; the result is preliminary.</li>"
          "<li>The judge is the same model that writes the reports.</li><li>The judge sees the text only, no plots.</li>"
          "<li>The answers_question rubric does not say whether a wrong answer still counts as an answer.</li>"
          "<li>M3, M4 and S1 have far more support from code than the earlier systems; the comparison measures the whole system.</li></ul>")
    out = config.ROOT / "results" / "evaluation.html"
    out.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Evaluation</title><style>{CSS}'
                   f"table{{font-size:14px}}</style></head><body>{body}</body></html>", encoding="utf-8")
    print(out)


if __name__ == "__main__":
    commands = {"rating": rating, "judge": judge, "summary": summary}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    commands[sys.argv[1]]()
