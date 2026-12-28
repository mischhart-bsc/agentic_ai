"""Reports of several conditions next to each other, for reading and rating them yourself (the score does not see everything).

Run:  python tools/side_by_side.py B4_strong P3_steps M4_team --seed 101
      python tools/side_by_side.py B4_strong P3_steps M4_team --seed 101 --blind     (names hidden; the key is in a second file)
A condition without a run name takes your own run if there is one, else the first. Writes results/side_by_side_s<seed>.html.
"""
import argparse
import json
import random
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project folder: config.py, src/

import config  # noqa: E402
from src.checker import KEYS, extract_results  # noqa: E402
from src.evaluate import report_text  # noqa: E402
from src.experiment import runs_of  # noqa: E402
from src.report_html import CSS, _figures, result_tables  # noqa: E402


def pick_run(name):
    if "/" in name:
        return name
    runs = runs_of(name)
    if not runs:
        raise SystemExit(f"Condition '{name}' has no run")
    mine = [r for r in runs if r.split("_")[0] == config.RUNNERS.get(__import__("platform").node())]
    return f"{name}/{(mine or runs)[0]}"


def column(title, folder):
    """One report as HTML: text, results, all plots. Same layout for every condition."""
    read = lambda n: (folder / n).read_text(encoding="utf-8") if (folder / n).exists() else ""      # noqa: E731
    result, stdout = json.loads(read("result.json") or "{}"), read("stdout.txt")
    found = extract_results(stdout, folder / "outputs") or {}
    text = "".join(f"<p>{escape(p)}</p>" for p in report_text(stdout).split("\n") if p.strip())
    sections = folder / "report.html"                    # M3 / M4: the finished report, shown as it is
    if sections.exists():
        body = sections.read_text(encoding="utf-8").split('<div class="meta">', 1)[1].split("</div>", 1)[1].split("<footer>")[0]
    else:
        body = f"<h2>Report</h2>{text or '<p><i>no report text</i></p>'}"
        good = {k: v for k, v in found.items() if k in KEYS and isinstance(v, (dict, int, float, str))}
        body += f"<h2>Results</h2>{result_tables(good) or '<p><i>no results</i></p>'}<h2>Plots</h2>"
        body += _figures(sorted((folder / "outputs").glob("*.png"))) or "<p><i>no plots</i></p>"
    if result.get("exit_code") != 0:
        body = f'<p class="warn">The code did not finish: {escape(str(result.get("error_message") or "")[:200])}</p>' + body
    return f"<section><h1>{escape(title)}</h1>{body}</section>"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("conditions", nargs="+", help="e.g. B4_strong P3_steps M4_team, or with a run: M4_team/jan_1")
    ap.add_argument("--seed", type=int, default=101)
    ap.add_argument("--blind", action="store_true", help="random order, names hidden")
    args = ap.parse_args()
    cols = []
    for name in args.conditions:
        run = pick_run(name)
        done = sorted((config.EXPERIMENTS_DIR / run / f"s{args.seed}").glob("*/result.json"))
        if not done:
            raise SystemExit(f"{run} has no result for seed {args.seed}")
        cols.append((run, done[-1].parent))
    out = config.ROOT / "results" / f"side_by_side_s{args.seed}.html"
    if args.blind:
        random.shuffle(cols)
        out.with_suffix(".key.txt").write_text("\n".join(f"Report {chr(65 + i)} = {run}" for i, (run, _) in enumerate(cols)), encoding="utf-8")
    page = "".join(column(f"Report {chr(65 + i)}" if args.blind else run, folder) for i, (run, folder) in enumerate(cols))
    extra = "body{max-width:none;display:grid;grid-template-columns:repeat(%d,minmax(0,1fr));gap:36px}h1{font-size:22px}" % len(cols)
    out.write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Reports, seed {args.seed}</title>'
                   f"<style>{CSS}{extra}</style></head><body>{page}</body></html>", encoding="utf-8")
    print(out)
