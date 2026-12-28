"""Offline test for step5_team.py (M4): the model is scripted per role, the generated code really runs (locally).

Run:  python tests/test_step5_team.py
"""
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd  # noqa: E402

import config  # noqa: E402
import step5_robust as s5  # noqa: E402
import step5_team as m4  # noqa: E402
from src import robust, runner  # noqa: E402
from src.trace import Case  # noqa: E402
from test_step3 import make_exp  # noqa: E402
from test_step5_robust import block, local  # noqa: E402

CSV = "start_UTC,goes_estimated_mean_class,x,y,z\n" + "".join(
    f"{y}-0{m}-01T0{m}:00:00.5,{'M2' if (y, i) == (2024, 2) else c},{i},{i * i},{y - m}\n" for y in (2022, 2023, 2024, 2025)
    for i, (m, c) in enumerate(((1, "M1"), (2, "B3"), (2, "X1"), (3, "C2")), 1))
MEANING = {"start_UTC": "time", "goes_estimated_mean_class": "class", "x": "size", "y": "energy", "z": "distance"}
MONTH = block("s = df['start_UTC'].dt.strftime('%Y-%m').value_counts()\nresults['flares_per_month'] = s\nresults['n_months'] = len(s)\n"
              "results['busiest_month'] = s.sort_index().idxmax()\nresults['busiest_month_count'] = s.max()")
YEAR = block("y = df['start_UTC'].dt.year\ns = df['goes_estimated_mean_class'].str[0].isin(['M', 'X'])\n"
             "results['flares_per_year'] = y.value_counts()\nresults['n_strong'] = s.sum()\n"
             "results['pct_strong_per_year'] = s.groupby(y).mean() * 100")
TREND = block("p = results['pct_strong_per_year']\nresults['strong_share_increasing'] = p[2022] < p[2023]")
END = "plt.title('t')\nplt.xlabel('x')\nplt.ylabel('y')\nplt.savefig('/outputs/p.png')"
P_MONTH = block("plt.plot(monthly.index, monthly.values)\n" + END)
P_YEAR = block("p = results['pct_strong_per_year']\nplt.bar(list(p), list(p.values()))\n" + END)
CORE = [MONTH, YEAR, TREND, P_MONTH, P_YEAR]
FINE = '{"answers_question": true, "names_clear": true, "method_fits": true, "fix": ""}'
DONE = '{"months_described": true, "strong_answered": true, "limits_named": true, "wrong_sentence": ""}'
SUMMARY = "The busiest month was 2022-02 with 2 flares. There were 9 strong flares and their share did not rise. All years are incomplete."


def plot(name="median"):
    return block(f"report('{name}', df['z'].median())\nplt.plot([1, 2, 3])\n" + END)


RELATION = block("report('rank correlation', rank_correlation(df['x'], df['z']))\nplt.plot([1, 2, 3])\n" + END)


def idea(kind, *columns, title="T"):
    return {"question": f"Q {title}?", "title": title, "columns": list(columns), "goal": "Do it."}


def plan(*ideas):
    return json.dumps({"analyses": ideas})


FIRST = plan(idea("distribution", "z", title="A"), idea("relationship", "x", "z", title="B"),
             idea("comparison", "x", "goes_estimated_mean_class", title="C"))
SECOND = plan(idea("distribution", "x", title="D"), idea("relationship", "y", "z", title="E"))


def run(fixes=m4.PARTS, **said):
    """said: {role: [answers in order]}; a role without more answers gives its normal one. Returns result, prompts by role, folder texts."""
    normal = {"strategist": [FIRST, SECOND], "analyst": CORE, "critic": [], "reporter": []}
    left = {k: list(said.get(k, v)) for k, v in normal.items()}
    prompts = {k: [] for k in normal}

    def ask(self, role, text, **kw):
        self.turn += 1
        prompts[role].append(text)
        if left[role]:
            answer = left[role].pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        summary = "summary" in text.split("Answer")[0][:400]
        return {"analyst": RELATION if "rank_correlation(df[" in text.split("Rules:")[0] else plot(), "critic": DONE if summary else FINE, "reporter": SUMMARY if summary else "The value is clear.",
                "strategist": plan()}[role]

    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", Path(tmp)), \
            mock.patch.object(m4.Team, "ask", ask), mock.patch.object(runner.subprocess, "run", local):
        (Path(tmp) / config.DATA_FILE).write_text(CSV, encoding="utf-8")
        case = Case(make_exp(tmp, "M4", "5d", ["run_python"]), 101)
        result = m4.run_team(case, s5.profile(), MEANING, fixes)
        files = {p.name: p.read_text(encoding="utf-8") for p in (case.dir / "5d").iterdir() if p.suffix in (".html", ".txt", ".json")}
    return result, prompts, files


def test_whole_run():
    r, prompts, files = run()
    assert r["exit_code"] == 0 and r["failed_jobs"] == [] and r["funnel"]["keys_complete"] and r["n_plots"] == 7
    assert r["tool_use"]["ended_by"] == "approved" and "flares_per_month" not in files["stdout.txt"]
    assert "distance" in prompts["strategist"][0] and "median" in prompts["strategist"][1]          # meanings; findings
    assert "INCOMPLETE year, only 3 months" in prompts["reporter"][-1]
    assert all(f"<h2>{t}</h2>" in files["report.html"] for t in ("Flares per month", "A", "E"))
    assert "x (int)" in prompts["analyst"][0] and "| size" not in prompts["analyst"][0]             # only the columns of the job in detail


def test_strategist_ideas_are_checked():
    bad = plan(idea("", "goes_estimated_mean_class", title="text"), idea("", "z"), idea("", "z", title="again"))
    r, prompts, files = run(strategist=[bad, plan(idea("", "x", "z"), idea("", "x")), SECOND])
    assert '"text": it needs a goal and at least one numeric column' in prompts["strategist"][1]
    assert '"again": these quantities were already analysed together' in prompts["strategist"][1]
    assert "choose 2 analyses" in prompts["strategist"][1] and r["failed_jobs"] == []
    assert "histogram" in prompts["analyst"][5] and "rank_correlation" in prompts["analyst"][6]


def test_required_plot_is_drawn_if_the_analyst_fails():
    r, prompts, files = run(analyst=[*CORE[:3], *[block("report('m', len(df))")] * 4, P_YEAR])
    assert r["n_plots"] == 7 and any("line plot of the Series" in f for f in r["failed_jobs"])
    assert "drawn by code" in files["report.html"] and r["exit_code"] == 0


def test_critic_sends_an_analysis_back():
    no = '{"answers_question": false, "names_clear": true, "method_fits": true, "fix": "Print the maximum too."}'
    r, prompts, files = run(analyst=[*CORE, plot("old"), plot("new")], critic=[no])
    assert "Print the maximum too." in prompts["analyst"][6] and "old" in prompts["analyst"][6]
    assert "new" in files["work_output.txt"] and "old: 2" not in files["work_output.txt"] and r["n_plots"] == 7
    broken = [block("x = (")] * 4
    r, prompts, files = run(analyst=[*CORE, plot("old"), *broken], critic=[no])
    assert "old: 2" in files["work_output.txt"] and r["failed_jobs"] == [] and r["n_plots"] == 7       # first version stays


def test_summary_goes_back():
    no = '{"months_described": false, "strong_answered": true, "limits_named": true, "wrong_sentence": "This is not in the text at all."}'
    r, prompts, files = run(critic=[FINE] * 5 + [no], reporter=["Ok."] * 7 + ["There were 9 strong flares.", SUMMARY])
    last = prompts["reporter"][-1]
    assert "low and high phases" in last and "2022-02 is not named" in last and "not in the text at all" not in last
    assert r["tool_use"]["ended_by"] == "revised" and files["stdout.txt"].startswith("The busiest month")


def test_parts_can_be_switched_off_and_errors_keep_the_work():
    r, prompts, _ = run(fixes=("typed", "state", "reseed", "verify"))
    assert prompts["critic"] == [] and len(prompts["strategist"]) == 1 and r["n_plots"] == 5
    r, *_ = run(strategist=[TimeoutError("x")])
    assert r["exit_code"] == 0 and r["results_json_found"]


def test_checks():
    months = {"2024-01": 5, "2024-02": 7}
    base = {"flares_per_month": months, "n_months": 2, "busiest_month": "2024-02", "busiest_month_count": 7}
    keys = list(base)
    assert robust.result_problems(base, keys, 12) == []
    assert "adds up to 12" in robust.result_problems(base, keys, 13)[0]
    assert "does not fit" in robust.result_problems({**base, "busiest_month": "2024-01"}, keys, 12)[0]
    assert "months like" in robust.result_problems({**base, "flares_per_month": {"2024-1": 12}}, keys, 12)[0]
    text = m4.development({"2024-02": 7, "2024-01": 5})
    assert "First month 2024-01 (5)" in text and "from 2024-01 (5) to 2024-02 (7)" in text and "only 2 months" in text
    wrong = "plt.plot(['2021-10', '2021-11', '2021-2', '2021-3'], [1, 2, 3, 4])\n" + END
    r, prompts, _ = run(analyst=[*CORE[:3], block(wrong), P_MONTH, P_YEAR])
    assert "the time axis is not in the right order, for example 2021-10, 2021-11, 2021-2" in prompts["analyst"][4]


def test_only_computed_values_are_reported():
    code = "print('No bias by location.')\nreport('n', 1234)\nreport('m', len(df))\nprint(f'x {df.x.max()}')"
    kept, removed, reports = robust.only_computed(code)
    assert removed == 2 and reports and "bias" not in kept and "len(df)" in kept and "df.x.max()" in kept
    claim = block("size = df.groupby('goes_estimated_mean_class')['x'].mean()\nprint('Strong flares are larger.')\nprint('Mean: 99.5')\n"
                  "plt.plot([1, 2, 3])\n" + END)
    r, prompts, files = run(analyst=[*CORE, claim])
    out = files["work_output.txt"]
    assert "larger" not in out and "99.5" not in out and "size (5 entries):" in out and "largest: C2 (4), smallest: M1 (1)" in out
    raw = block("report('rows', df[['x', 'z']].head(9))\nreport('n', df['x'].count())\nplt.plot([1, 2, 3])\n" + END)
    r, _, files = run(analyst=[*CORE, raw])
    assert "n: 16" in files["work_output.txt"] and "rows, x" not in files["work_output.txt"]
    assert robust.typed_data("a = [5, 3, 9, 1, 2]") == [5, 3, 9, 1, 2] and robust.typed_data("b = [0, 1, 2, 3, 4, 5]") == []


def test_report_rates_differences_and_keeps_group_names():
    code = block("g = df.groupby('goes_estimated_mean_class')['x'].median().reset_index()\nreport('median x', g)\n"
                 "report('rank correlation', 0.05 * len(df) / len(df))\nreport('correlation b', 0.9 * len(df) / len(df))\n"
                 "plt.plot([1, 2, 3])\n" + END)
    _, _, files = run(analyst=[*CORE, code])
    out = files["work_output.txt"]
    assert "  C2: 4" in out and "the largest is 4 times the smallest: a large difference" in out
    assert "(no relationship)" in out and "(strong relationship)" in out
    assert "months before the busiest month" in m4.development({f"2024-{m:02d}": m % 7 for m in range(1, 13)})


def test_report_does_not_mislead():
    space = {"DATA": pd.DataFrame({"x": [1.0]})}
    exec("import numpy as np\nimport pandas as pd\n" + robust.REPORT, space)          # noqa: S102 - our own helper

    def out(value):
        text = io.StringIO()
        with contextlib.redirect_stdout(text):
            space["report"]("v", value)
        return text.getvalue()

    stats = out(pd.Series([1.0, 2, 3, 40]).describe())
    assert "50%: 2.5" in stats and "median" not in stats and "largest" not in stats and "times" not in stats
    many = out(pd.Series(range(1, 123)))
    assert "largest" in many and "median" not in many
    for low, words in ((0.68, "a small difference"), (0.78, "hardly any difference"), (0.45, "a moderate difference"), (0.1, "a large difference")):
        assert words in out(pd.Series({"strong": 0.79, "other": low})), low


def test_pearson_is_not_accepted_as_rank_correlation():
    pearson = block("report('spearman_correlation', np.corrcoef(df['x'], df['z'])[0, 1])\nplt.plot([1, 2, 3])\n" + END)
    r, prompts, _ = run(analyst=[*CORE, plot(), pearson])
    assert "the rank correlation is missing" in prompts["analyst"][7] and r["failed_jobs"] == []


def test_required_plots_show_the_results_in_order():
    by_size = block("m = pd.Series(results['flares_per_month']).sort_values(ascending=False)\nplt.plot(range(len(m)), m.values)\n" + END)
    r, prompts, _ = run(analyst=[*CORE[:3], by_size, P_MONTH, P_YEAR])
    assert "does not show the values in the order of time" in prompts["analyst"][4] and r["failed_jobs"] == []


def test_many_groups_and_empty_output():
    team = m4.Team.__new__(m4.Team)
    team.usable, team.meaning = ["c", "f", "x"], {"c": "strength", "f": "strength", "x": "size"}
    team.lines = {"c": "c | text | 0 | 40 different values, e.g. B1", "f": "f | float | 0 | 1 to 9", "x": "x | int | 0 | 1 to 9"}
    job, _ = team.shape(idea("", "c", "x"), set())
    assert job["columns"] == ["f", "x"] and job["kind"] == "relationship" and "f instead of c" in job["goal"]
    job, _ = team.shape({**idea("", "c", "x"), "question": "Are strong flares larger?"}, set())
    assert job["columns"] == ["c", "x"] and job["kind"] == "comparison" and "two groups" in job["goal"]
    assert team.shape(idea("", "x"), {frozenset(["size"])})[0] is None and team.shape(idea("", "x"), set())[0]["kind"] == "distribution"
    nothing = block("plt.plot([1, 2, 3])\n" + END)
    r, prompts, files = run(analyst=[*CORE, *[nothing] * 4])
    assert "Check failed" in files["report.html"] and len(prompts["critic"]) == 5         # 4 other analyses + summary


def test_handout_meanings():
    m = m4.meanings()
    assert len(m) == 23 and "normalise" not in " ".join(m.values()) and "cpd_filename" not in m      # not our notes


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
