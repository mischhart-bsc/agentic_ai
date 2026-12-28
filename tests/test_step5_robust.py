"""Offline test for step5_robust.py: the model is scripted, the generated code really runs (locally instead of in docker).

Run:  python tests/test_step5_robust.py
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import step5_robust as s5  # noqa: E402
from src import robust, runner  # noqa: E402
from src.trace import Case  # noqa: E402
from test_step3 import REAL_RUN, make_exp  # noqa: E402

CSV = "start_UTC,goes_estimated_mean_class,x\n" + "".join(
    f"{y}-0{m}-01T0{m}:00:00.5,{c},1\n" for y in (2022, 2023, 2024, 2025) for m, c in ((1, "M1"), (2, "B3"), (2, "X1"), (3, "C2")))


def local(cmd, **kw):
    """docker run -> the same program with this Python; /code, /data and /outputs point to the mounted folders."""
    if cmd[0] != "docker":
        return REAL_RUN(cmd, **kw)
    mounts = {a.split(":")[-2 if a.endswith(":ro") else -1]: a.rsplit(":/", 1)[0] for a in cmd if ":/" in a}
    code = Path(mounts["/code"]) / "code.py"
    text = code.read_text(encoding="utf-8").replace("/data/", mounts["/data"] + "/").replace("/outputs/", mounts["/outputs"] + "/")
    program = cmd[-1].replace("runpy.run_path('/code/code.py', run_name='__main__')",
                              f"exec(compile({text!r}, '/code/code.py', 'exec'), {{'__name__': '__main__'}})")
    return REAL_RUN([sys.executable, "-c", program], env={**os.environ, "MPLBACKEND": "Agg"}, **kw)


def run(answers, fixes=robust.FIXES, eda=False):
    """answers: what the model says, in order. Returns (result, prompts, seeds, stdout.txt)."""
    prompts, seeds, left = [], [], iter(answers)

    def chat(ver, messages, label="", seed=None, **kw):
        prompts.append(messages[0]["content"])
        seeds.append(seed)
        answer = next(left)
        if isinstance(answer, Exception):
            raise answer
        ver.log("llm", label=label, seed=seed, prompt_tokens=1, completion_tokens=1, seconds=0.1, response=answer)
        return answer

    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", Path(tmp)), \
            mock.patch.object(s5, "chat", chat), mock.patch.object(runner.subprocess, "run", local):
        (Path(tmp) / config.DATA_FILE).write_text(CSV, encoding="utf-8")
        case = Case(make_exp(tmp, "M3", "5c", ["run_python"]), 101)
        result = s5.run_robust(case, s5.profile("typed" in fixes), fixes, eda)
        page = case.dir / "5c" / "report.html"            # missing if no job worked
        run.html = page.read_text(encoding="utf-8") if page.exists() else ""
        return result, prompts, seeds, (case.dir / "5c" / "stdout.txt").read_text(encoding="utf-8")


def block(code):
    return f"```python\n{code}\n```"


PLAN = json.dumps({"jobs": [
    {"goal": "months", "columns": ["start_UTC"], "results": ["n_months", "busiest_month", "busiest_month_count"]},
    {"goal": "years", "columns": ["start_UTC"], "results": ["flares_per_year", "n_strong", "pct_strong_per_year"]},
    {"goal": "plot a", "columns": [], "results": []}, {"goal": "plot b", "columns": [], "results": []}]})
MONTHS = block("m = df['start_UTC'].dt.strftime('%Y-%m').value_counts()\nresults['n_months'] = len(m)\n"
               "results['busiest_month'] = m.idxmax()\nresults['busiest_month_count'] = m.max()\nprint(m.head())")
YEARS = block("y = df['start_UTC'].dt.year\ns = df['goes_estimated_mean_class'].str[0].isin(['M', 'X'])\n"
              "results['flares_per_year'] = y.value_counts()\nresults['n_strong'] = s.sum()\n"
              "results['pct_strong_per_year'] = s.groupby(y).mean() * 100")
PLOT = block("plt.plot([1, 2])\nplt.title('t')\nplt.xlabel('x')\nplt.ylabel('y')\nplt.savefig('/outputs/p.png')")
PLOT2 = PLOT.replace("p.png", "q.png")
TREND = block("results['strong_share_increasing'] = False")
REPORT = "The team counted 12 months. Every year had 4 flares. There were 8 strong flares in total."
OK = '{"approved": true, "problems": []}'


def test_all_jobs_work():
    r, prompts, seeds, stdout = run([PLAN, MONTHS, YEARS, PLOT, PLOT2, TREND, REPORT, OK])
    assert r["exit_code"] == 0 and r["results_json_strict"] and r["funnel"]["keys_complete"] and r["failed_jobs"] == []
    assert stdout.startswith("The team counted") and '"n_strong": 8' in stdout and "@@" not in stdout
    assert "start_UTC | datetime64 |" in prompts[0] and len(set(seeds)) == len(seeds)
    assert "strong_share_increasing" in prompts[5]             # the planner forgot it: it got its own job


def test_crash_shows_the_variables_and_repeat_changes_the_prompt():
    bad = block("t = df.groupby(df['start_UTC'].dt.month).size().reset_index(name='n')\nprint(t['year'])")
    r, prompts, _, _ = run([PLAN, bad, bad, MONTHS, YEARS, PLOT, PLOT2, TREND, REPORT, OK])
    assert "KeyError: 'year'" in prompts[2] and "Failing line: print(t['year'])" in prompts[2]
    assert "t: DataFrame, 3 rows, columns: start_UTC (int32), n (int64)" in prompts[2]
    assert "different, simpler way" in prompts[3] and "Your last code was" not in prompts[3]
    assert r["exit_code"] == 0 and r["tool_use"]["runs_failed"] == 2


def test_a_job_that_never_works_does_not_end_the_run():
    r, _, _, stdout = run([PLAN, "no code", *[block("x = (")] * 3, YEARS, PLOT, PLOT2, TREND, REPORT, OK])
    assert r["exit_code"] == 0 and r["failed_jobs"] == ["left out: months"] and '"n_strong": 8' in stdout


def test_verifier_sends_back_and_earlier_results_are_protected():
    short = YEARS.replace("y.value_counts()", "y[y > 2022].value_counts()")
    touch = block("results['n_strong'] = 1\nresults['strong_share_increasing'] = False")
    r, prompts, _, stdout = run([PLAN, MONTHS, short, YEARS, PLOT, PLOT2, touch, TREND, REPORT, OK])
    assert "adds up to 12, but the data has 16 rows" in prompts[3]
    assert "changed results of earlier jobs: n_strong" in prompts[7] and '"n_strong": 8' in stdout


def test_same_plot_name_keeps_both_plots():
    r, *_ = run([PLAN, MONTHS, YEARS, PLOT, PLOT, TREND, REPORT, OK])
    assert r["n_plots"] == 2 and r["failed_jobs"] == []


def test_invented_numbers_leave_the_report():
    wrong = REPORT + " The peak reached 9999 flares."
    r, prompts, _, stdout = run([PLAN, MONTHS, YEARS, PLOT, PLOT2, TREND, wrong, wrong, OK])
    assert "9999" in prompts[7] and "9999" not in stdout and "8 strong" in stdout


def test_lost_connection_is_retried_and_no_answer_is_recorded():
    r, *_ = run([TimeoutError("x"), PLAN, MONTHS, YEARS, PLOT, PLOT2, TREND, REPORT, OK])
    assert r["llm_error"] is None and r["exit_code"] == 0
    r, *_ = run([PLAN, MONTHS, TimeoutError("x"), TimeoutError("x")])
    assert r["exit_code"] == 0 and r["results_json_found"]     # what was finished before still counts


def test_results_have_the_keys_the_prompt_shows():
    trend = block("p = results['pct_strong_per_year']\nresults['strong_share_increasing'] = p['2022'] < p['2023']")
    r, prompts, *_ = run([PLAN, MONTHS, YEARS, PLOT, PLOT2, trend, REPORT, OK])
    assert '"2022": 50.0' in prompts[5] and r["tool_use"]["runs_failed"] == 0


def test_result_goes_to_the_most_specific_job():
    plan = json.dumps({"jobs": [{"goal": "all", "results": ["n_months", "busiest_month", "flares_per_year"]},
                                {"goal": "years", "results": ["flares_per_year"]}]})
    _, prompts, *_ = run([plan, TimeoutError("x"), TimeoutError("x")])
    assert '- "n_months"' in prompts[1] and '- "flares_per_year"' not in prompts[1]


def test_late_check_failure_gets_two_more_tries_and_critic_can_be_off():
    short = YEARS.replace("y.value_counts()", "y[y > 2022].value_counts()")
    fixes = tuple(f for f in robust.FIXES if f != "critic")
    r, *_ = run([PLAN, MONTHS, "x", "x", "x", short, YEARS, PLOT, PLOT2, TREND, REPORT], fixes)
    assert r["failed_jobs"] == [] and r["tool_use"]["ended_by"] == "approved"


def test_eda_report():
    explore = json.dumps({"analyses": [{"kind": "distribution", "title": "Sizes <of> flares", "goal": "Plot x.", "columns": ["x"]}]})
    new = [PLOT.replace("p.png", f"e{i}.png").replace("plt.plot", f"v = int('{i}77')\nprint('median', v)\nplt.plot") for i in range(3)]
    texts = [f"The median is {i}77 in this data." for i in range(2)] + ["Wrong 555 here.", "The median is 277. Wrong 555 here."]
    r, prompts, _, stdout = run([PLAN, explore, MONTHS, YEARS, PLOT, PLOT2, TREND, new[0].replace("print('median', v)", "pass"), *new,
                                 REPORT, OK, *texts], eda=True)
    assert "no computed number was printed" in prompts[8]
    assert "The median is 277 in this data" not in run.html and "Wrong 555" not in run.html and "The median is 277." in run.html
    assert run.html.count("data:image/png") == 5 and "Sizes &lt;of&gt; flares" in run.html and "median" not in stdout
    assert r["exit_code"] == 0 and r["failed_jobs"] == []


def test_silent_plot_errors_and_typed_numbers():
    zero = PLOT.replace("[1, 2]", "[0, 0, 0, 0]")
    diagonal = PLOT.replace("plt.plot([1, 2])", "plt.scatter([1, 2, 3], [1, 2, 3])")
    lying = PLOT2.replace("plt.plot([1, 2])", "plt.barh(['a', 'b', 'c'], [1, 2, 3])")
    typed = MONTHS.replace("print(m.head())", "print('Total: 1423 in 2024')")
    r, prompts, *_ = run([PLAN, typed, YEARS, zero, diagonal, PLOT, lying, TREND, REPORT, OK])
    assert not any("1423" in p for p in prompts)
    assert "p.png: all plotted values are the same (0.0)" in prompts[4] and "x and y are the same values" in prompts[5]
    assert r["failed_jobs"] == [] and r["tool_use"]["runs"] == 7


def test_squeezed_bars_are_noticed():
    squeezed = PLOT.replace("plt.plot([1, 2])", "s = pd.Series([1, 2, 3], index=[2021, 2022, 2023])\ns.plot(kind='bar')\nplt.xticks(s.index)")
    fine = squeezed.replace("\nplt.xticks(s.index)", "")
    r, prompts, *_ = run([PLAN, MONTHS, YEARS, squeezed, fine, PLOT2, TREND, REPORT, OK])
    assert "of the x axis, so the plot looks empty" in prompts[4] and r["failed_jobs"] == [] and r["tool_use"]["runs"] == 6


def test_invented_numbers_never_reach_the_report():
    explore = json.dumps({"analyses": []})
    fake = PLOT.replace("plt.plot", "print('Mean of x: 1234.56')\nplt.plot")
    good = PLOT.replace("plt.plot", "print(df['x'].mean())\nplt.plot")
    r, prompts, _, _ = run([PLAN, explore, MONTHS, YEARS, PLOT, PLOT2, TREND, *[fake] * 6, good, good,
                            REPORT, OK, *["The mean is 1."] * 3], eda=True)
    assert "1234.56" not in run.html and "Check failed" in run.html
    assert not any("1234.56" in p for p in prompts[-3:])


def test_year_keys_and_percent_hint():
    both = block("p = results['pct_strong_per_year']\nresults['strong_share_increasing'] = p[2022] < p['2023'] or 2022 not in p")
    fraction = YEARS.replace(" * 100", "")
    r, prompts, *_ = run([PLAN, MONTHS, fraction, YEARS, PLOT, PLOT2, both, REPORT, OK])
    assert "must be in percent" in prompts[3] and r["tool_use"]["runs_failed"] == 0 and r["funnel"]["keys_complete"]


def test_helpers():
    code, typed = robust.drop_typed_prints('print("Min: 1")\nprint(f"Max: {x}")\nprint("2022:", y)\nprint("a\\nb: 5",\n  "c")\nz = 1')
    assert typed == ["1", "5"] and code.count("removed") == 2 and "Max" in code and "2022" in code and code.endswith("z = 1")
    assert s5.ungrounded("from 1.08e+03 to 2.72e+07", "1.08e+03 2.72e+07") == []
    assert "years as keys" in robust.result_problems({"flares_per_year": {"1": 5}}, ["flares_per_year"], 5)[0]
    assert robust.fix_indent("a = 1\n b = 2\nif a:\n    c = 3") == ("a = 1\nb = 2\nif a:\n    c = 3", 1)
    assert robust.fix_indent("if a:\n    b\n      c")[1] == 0
    assert robust.fix_indent("if a:\n    b = 1\n c = 2")[1] == 1
    assert robust.extract_code("text ```python\nx = 1\n") == "x = 1" and robust.extract_code("nothing") is None
    assert s5.ungrounded("1,724 flares, 5.2 %, 77.5", "1724 5.164") == [77.5]
    assert s5.ungrounded("from -4624.38", "-4624.3809") == []


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
