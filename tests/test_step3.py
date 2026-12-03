"""Offline test for step3_tools.py: the model's tool calls and docker are simulated, experiments live in a temp dir.

Run:  python tests/test_step3.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
import step3_tools as s3  # noqa: E402
from src import runner  # noqa: E402
from src.experiment import Experiment  # noqa: E402
from src.tools import schemas  # noqa: E402
from src.trace import Case  # noqa: E402

BAD = "import pandas as pd\ndf = pd.read_csv('/data/x.csv')\nprint(df['date'])\n"
GOOD = "print('fixed report. It works fine.')\nprint('RESULTS_JSON: {\"n_months\": 61}')\n"
REAL_RUN = subprocess.run


def docker(cmd, **kw):
    if cmd[0] != "docker":                                                   # git etc. run for real
        return REAL_RUN(cmd, **kw)
    mount = next(a for a in cmd if a.endswith(":/code:ro"))
    code = (Path(mount.rsplit(":/code", 1)[0]) / "code.py").read_text(encoding="utf-8")
    if "fixed" in code:
        return subprocess.CompletedProcess(cmd, 0, "fixed report. It works fine.\nRESULTS_JSON: {\"n_months\": 61}\n", "")
    return subprocess.CompletedProcess(cmd, 1, "", 'Traceback:\n  File "/code/code.py", line 3\nKeyError: \'date\'')


def scripted(turns):
    """A fake chat_tools that answers turn n with turns[n-1] = (text, [(name, arguments), ...]) and logs like llm.py."""
    seen = []

    def fake(run, messages, tools, label="llm_call", **kw):
        seen.append(messages)
        text, raw = turns[len(seen) - 1]
        calls = [{"id": None, "name": n, "arguments": a if isinstance(a, str) else json.dumps(a)} for n, a in raw]
        run.log("llm", label=label, seed=kw.get("seed"), prompt_tokens=100 * len(messages), completion_tokens=50,
                seconds=1.0, finish_reason="tool_calls" if calls else "stop", messages=messages, response=text,
                tools=[t["function"]["name"] for t in tools], tool_calls=calls)
        return text, calls
    return fake, seen


def make_exp(tmp, cond, level, tools, **kw):
    return Experiment(cond, level, {"generate": "P"}, [101], data_context="schema", runner_shims=True,
                      person="tester", root=tmp, tool_setup={"tools": tools}, compare_with="B4_strong", **kw)


def test_prompt_keeps_the_b4_task():
    """T1/T2 differ from B4 (step1_baseline_v2) only in how the code is handed over."""
    v2 = [l for l in s3.V2.splitlines() if l.strip()]
    for level in ("3a", "3b"):
        p = s3.build_prompt(level, ["run_python"], 6, 1)
        lines = [l for l in p.splitlines() if l.strip()]
        assert [l for l in v2 if l not in lines] == ["Answer with exactly one ```python code block and nothing else"], level
        assert "{" not in p.replace("{SCHEMA}", "").replace("{year:", "")     # every placeholder filled
    # The SCRIPT part is the same for every tool set; submit/check only appear in the tool instructions.
    # Failed attempts 2026-12-02: (1) print lines replaced -> invented numbers; (2) submit instruction among the script
    # requirements -> submit_results(...) called inside the script (NameError).
    t2 = s3.build_prompt("3b", ["run_python"], 6, 1)
    script_part = lambda p: p[:p.index("Run your script with the tool run_python")]      # noqa: E731
    for tools in (["run_python", "submit_results"], ["run_python", "check_results"],
                  ["run_python", "submit_results", "check_results"]):
        p = s3.build_prompt("3b", tools, 6, 1)
        assert script_part(p) == script_part(t2), tools
        assert "submit_results" not in script_part(p) and "check_results" not in script_part(p)
        assert "never call them from the code" in p or "never call it from the code" in p, tools
    p = s3.build_prompt("3b", ["run_python", "submit_results", "check_results"], 4, 2)
    assert "check_results and submit_results are tools" in p and "Copy both from the printed output" in p
    assert "submit_results is a tool that you call yourself" in s3.build_prompt("3b", ["run_python", "submit_results"], 6, 1)
    assert "at most 2 time(s)" in p and "at most 4 turns" in p
    assert "never call them" not in t2 and "submit_results" not in t2          # T2 itself is unchanged


def test_recorded_t1_t2_prompts_unchanged():
    """The fixes for T3-T5 must not change the prompts of the runs that are kept (T1, T2): same text = same hash,
    so a --repeat of T1/T2 is still the same condition."""
    for cond, level in (("T1_3a", "3a"), ("T2_3b", "3b")):
        f = config.EXPERIMENTS_DIR / cond / "prompts" / "generate.txt"
        if not f.exists():
            print(f"skipped: {cond} not run here")
            continue
        assert s3.build_prompt(level, ["run_python"], 6, 1) == f.read_text(encoding="utf-8"), cond


def test_loop_recovers():
    tools = schemas(["run_python"])
    fake, seen = scripted([("", [("run_python", {"code": BAD})]),
                           ("", [("run_python", '{"code": broken')]),               # bad JSON
                           ("", [("run_python", {"code": GOOD})]),
                           ("The script works.", [])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "chat_tools", side_effect=fake), \
            mock.patch.object(runner.subprocess, "run", side_effect=docker):
        exp = make_exp(tmp, "T2", "3b", ["run_python"])
        r = s3.run_tools(Case(exp, 101), "PROMPT", "3b", tools, shims=True, max_iter=6)
        d = exp.dir / "s101" / "3b"
        assert r["exit_code"] == 0 and r["version"] == "3b" and r["fact_score"] > 0
        assert (d / "code.py").read_text(encoding="utf-8") == GOOD                 # the last executed script
        assert sorted(p.name for p in (d / "calls").iterdir()) == ["01_run_python", "02_run_python"]
        t = r["tool_use"]
        assert t["turns"] == 4 and t["calls"] == 3 and t["valid"] == 2 and t["status"]["bad_json"] == 1
        assert t["runs_failed"] == 1 and t["recovered"] is True and t["turn_first_success"] == 3
        assert t["ended_by"] == "text_answer"
        # the model saw the traceback of turn 1 and the rejection of turn 2
        tool_msgs = [m for m in seen[2] if m["role"] == "tool"]
        assert "KeyError" in tool_msgs[0]["content"] and "bad_json" in tool_msgs[1]["content"]
        # broken arguments go back into the history as {} with an id
        asst = [m for m in seen[2] if m["role"] == "assistant"][1]
        assert asst["tool_calls"][0]["function"]["arguments"] == "{}" and asst["tool_calls"][0]["id"] == "call_2_0"
        assert r["cost"]["llm_calls"] == 4 and r["cost"]["exec_seconds"] >= 0
        assert json.loads((d / "conversation.json").read_text(encoding="utf-8"))[0]["content"] == "PROMPT"


def test_3a_no_feedback():
    tools = schemas(["run_python"])
    fake, seen = scripted([("", [("run_python", {"code": BAD})])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "chat_tools", side_effect=fake), \
            mock.patch.object(runner.subprocess, "run", side_effect=docker):
        exp = make_exp(tmp, "T1", "3a", ["run_python"])
        r = s3.run_tools(Case(exp, 101), "PROMPT", "3a", tools, max_iter=6)
        assert len(seen) == 1 and r["exit_code"] == 1 and r["error_category"] == "hallucinated_column"
        assert r["tool_use"]["ended_by"] == "single_turn" and r["tool_use"]["recovered"] is False


def test_no_tool_call():
    """The Step-1 habit: the model answers with a code block instead of calling the tool. Nothing is executed."""
    tools = schemas(["run_python"])
    fake, _ = scripted([("```python\nprint(1)\n```", [])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "chat_tools", side_effect=fake), \
            mock.patch.object(runner.subprocess, "run", side_effect=docker) as dock:
        exp = make_exp(tmp, "T1", "3a", ["run_python"])
        r = s3.run_tools(Case(exp, 101), "PROMPT", "3a", tools)
        assert not [c for c in dock.call_args_list if c.args[0][0] == "docker"], "nothing may be executed"
        assert not r["code_found"] and r["error_category"] == "no_code", r["error_category"]
        assert r["tool_use"]["ended_by"] == "no_tool_call" and r["tool_use"]["code_in_text"]


REJECTION = ('Error code: 500 - llama-server returned invalid tool call arguments for "run_python": '
             'unexpected end of JSON input')


def rejecting(turns):
    """Like scripted(), but a turn given as None raises the HTTP 500 with which Ollama rejects a broken tool call."""
    fake, seen = scripted([t or ("", []) for t in turns])

    def wrapped(run, messages, tools, label="llm_call", **kw):
        if turns[len(seen)] is None:
            seen.append(messages)
            run.log("llm", label=label, seed=kw.get("seed"), prompt_tokens=None, completion_tokens=0, seconds=1.0,
                    finish_reason=None, messages=messages, response="", tools=[], tool_calls=[])
            raise RuntimeError(REJECTION)
        return fake(run, messages, tools, label, **kw)
    return wrapped, seen


def test_rejected_tool_call_is_a_model_error():
    """T1_3a s101 (2026-12-02): Ollama rejected the call (arguments not valid JSON). That is an invalid tool call of
    the model, not an infrastructure failure: it must stay in the score."""
    from src.metrics import infra
    tools = schemas(["run_python"])
    assert s3.rejected_tool_call(RuntimeError(REJECTION))[0] == "run_python"
    assert s3.rejected_tool_call(TimeoutError("LLM call exceeded 600s")) is None
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(runner.subprocess, "run", side_effect=docker):
        # 3a: one turn, rejected -> no code ran, category invalid_tool_call, counted as bad_json
        fake, seen = rejecting([None])
        with mock.patch.object(s3, "chat_tools", side_effect=fake):
            exp = make_exp(tmp, "T1", "3a", ["run_python"])
            r = s3.run_tools(Case(exp, 101), "PROMPT", "3a", tools)
        assert r["llm_error"] is None and r["error_category"] == "invalid_tool_call" and not infra(r)
        t = r["tool_use"]
        assert t["calls"] == 1 and t["valid"] == 0 and t["status"] == {"bad_json": 1}
        assert t["ended_by"] == "invalid_tool_call" and t["by_tool"]["run_python"] == {"calls": 1, "valid": 0}

        # 3b: the rejection goes back as feedback, the model tries again and succeeds
        fake, seen = rejecting([None, ("", [("run_python", {"code": GOOD})]), ("done", [])])
        with mock.patch.object(s3, "chat_tools", side_effect=fake):
            exp = make_exp(tmp, "T2", "3b", ["run_python"])
            r = s3.run_tools(Case(exp, 102), "PROMPT", "3b", tools, max_iter=6)
        assert r["exit_code"] == 0 and r["error_category"] is None
        assert "were not valid JSON" in seen[1][-1]["content"] and seen[1][-1]["role"] == "user"
        t = r["tool_use"]
        assert t["calls"] == 2 and t["valid"] == 1 and t["ended_by"] == "text_answer" and t["turn_first_success"] == 2

        # a real infrastructure failure stays one
        with mock.patch.object(s3, "chat_tools", side_effect=TimeoutError("LLM call exceeded 600s")):
            r = s3.run_tools(Case(exp, 103), "PROMPT", "3b", tools, max_iter=6)
        assert r["error_category"] == "llm_timeout" and infra(r)


def test_repeat_hint():
    """T6: the note comes when run_python fails with the SAME error as the run before, and only with repeat_hint.
    The metric same_error_repeats is counted with and without the hint (so T2-T5 show how often the loop got stuck)."""
    tools = schemas(["run_python"])
    other = "import pandas\nprint(1/0)\n"          # another error: ZeroDivisionError -> no note
    turns = [("", [("run_python", {"code": BAD})]), ("", [("run_python", {"code": BAD})]),
             ("", [("run_python", {"code": BAD})]), ("", [("run_python", {"code": other})]),
             ("", [("run_python", {"code": GOOD})]), ("done", [])]

    def docker2(cmd, **kw):
        if cmd[0] == "docker":
            code = (Path(next(a for a in cmd if a.endswith(":/code:ro")).rsplit(":/code", 1)[0]) / "code.py").read_text()
            if "1/0" in code:
                return subprocess.CompletedProcess(cmd, 1, "", "Traceback:\n  File \"/code/code.py\", line 2\n"
                                                                "ZeroDivisionError: division by zero")
        return docker(cmd, **kw)

    for hint in (True, False):
        fake, seen = scripted(turns)
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "chat_tools", side_effect=fake), \
                mock.patch.object(runner.subprocess, "run", side_effect=docker2):
            exp = make_exp(tmp, "T6" if hint else "T2", "3b", ["run_python"])
            r = s3.run_tools(Case(exp, 101), "PROMPT", "3b", tools, max_iter=6, repeat_hint=hint)
        answers = [m["content"] for m in seen[-1] if m["role"] == "tool"]
        notes = ["same error as in your previous run_python call" in a for a in answers]
        t = r["tool_use"]
        assert t["same_error_repeats"] == 2 and t["longest_error_streak"] == 3 and r["exit_code"] == 0
        if hint:
            assert notes == [False, True, True, False, False], notes
            assert "(3 runs in a row)" in answers[2] and "KeyError: 'date'" in answers[1] and t["hints"] == 2
            assert "(3 runs in a row)" not in answers[1]
        else:
            assert not any(notes) and t["hints"] == 0


def test_submit_check_and_distractors():
    tools = schemas(["run_python", "submit_results", "check_results"], distractors=2)
    results = {"n_months": 61, "busiest_month": "2024-09"}
    fake, seen = scripted([("", [("run_python", {"code": GOOD}), ("search_web", {"query": "STIX"})]),
                           ("", [("check_results", {"results": results})]),
                           ("", [("check_results", {"results": results})]),            # over the limit
                           ("", [("submit_results", {"results": results, "report": "Flares peaked in 2024-09."})]),
                           ("never reached", [])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s3, "chat_tools", side_effect=fake), \
            mock.patch.object(runner.subprocess, "run", side_effect=docker):
        exp = make_exp(tmp, "T5", "3b", ["run_python", "submit_results", "check_results"])
        r = s3.run_tools(Case(exp, 101), "PROMPT", "3b", tools, max_iter=6, max_checks=1)
        d = exp.dir / "s101" / "3b"
        assert len(seen) == 4
        t = r["tool_use"]
        assert t["ended_by"] == "submit" and t["submitted"] and t["checks_used"] == 1 and t["distractor_calls"] == 1
        assert t["status"]["over_limit"] == 1 and t["multi_call_turns"] == 1
        assert t["grounded"] == 0.5          # 61 was printed by the script, "2024-09" never was
        assert json.loads((d / "outputs" / "results.json").read_text(encoding="utf-8")) == results
        assert (d / "stdout.txt").read_text(encoding="utf-8").startswith("Flares peaked in 2024-09.")
        assert r["results_json_found"] and r["checks"]["n_months"] is True
        msgs = [m["content"] for m in seen[3] if m["role"] == "tool"]
        assert "n_months: supported" in msgs[2] and "over_limit" in msgs[3]


def test_condition_fingerprint_includes_tools():
    with tempfile.TemporaryDirectory() as tmp:
        exp = make_exp(tmp, "T1", "3a", ["run_python"])
        exp.finish()
        cond = json.loads((Path(tmp) / "T1" / "condition.json").read_text(encoding="utf-8"))
        assert cond["tool_setup"] == {"tools": ["run_python"]} and cond["compare_with"] == "B4_strong"
        try:
            make_exp(tmp, "T1", "3a", ["run_python", "submit_results"], new_run=True)
            raise AssertionError("a different tool set under the same id must be refused")
        except ValueError as e:
            assert "tool_setup" in str(e)


def test_analyze_reads_tool_runs():
    """A B4 run and a T2 run of the same person: analyze.py finds the reference, the tool columns and section 1c."""
    import analyze
    import step1_baseline as s1
    from src.figures import build_all

    def gen(run, messages, label="llm_call", **kw):
        answer = f"```python\n{BAD}```"
        run.log("llm", label=label, seed=kw.get("seed"), prompt_tokens=100, completion_tokens=50, seconds=1.0,
                finish_reason="stop", messages=messages, response=answer)
        return answer

    fake, _ = scripted([("", [("run_python", {"code": BAD})]), ("", [("run_python", {"code": GOOD})]), ("ok", [])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "EXPERIMENTS_DIR", Path(tmp) / "exp"), \
            mock.patch.object(analyze, "RESULTS_DIR", Path(tmp) / "results"), \
            mock.patch.object(analyze, "LOG_FILE", Path(tmp) / "LOG.md"), \
            mock.patch.object(s1, "chat", side_effect=gen), mock.patch.object(s3, "chat_tools", side_effect=fake), \
            mock.patch.object(runner.subprocess, "run", side_effect=docker):
        (Path(tmp) / "exp").mkdir()
        b4 = Experiment("B4_strong", "baseline", {"generate": "P"}, [101], data_context="schema", runner_shims=True,
                        person="tester")
        s1.generate_v1(Case(b4, 101), "P")
        b4.finish()
        t2 = Experiment("T2_3b", "3b", {"generate": "P"}, [101], data_context="schema", runner_shims=True,
                        person="tester", tool_setup={"tools": ["run_python"], "distractors": 0, "max_iter": 6,
                                                     "max_checks": 0}, compare_with="B4_strong")
        s3.run_tools(Case(t2, 101), "P", "3b", schemas(["run_python"]), max_iter=6)
        t2.finish()

        manifests, rows = analyze.collect()
        tool_row = next(r for r in rows if r["experiment"] == "T2_3b/tester_1")
        assert tool_row["version"] == "3b" and tool_row["tool_recovered"] is True and tool_row["tool_runs"] == 2
        assert next(r for r in rows if r["experiment"] == "B4_strong/tester_1").get("tool_turns") is None
        assert analyze.reference_run("T2_3b/tester_1", manifests) == "B4_strong/tester_1"
        runs, conds, order = analyze.summaries(manifests, rows)
        assert runs["T2_3b/tester_1"]["reference"] == "B4_strong/tester_1"
        assert runs["T2_3b/tester_1"]["sum"]["delta"]["ran"] == 100.0          # B4 crashed, the loop recovered
        figs = build_all(Path(tmp) / "results" / "figures", conds, runs, order)
        assert any(p.name == "tool_use.png" for p in figs)
        log = analyze.write_performance_log(manifests, rows).read_text(encoding="utf-8")
        assert "## 1c. Tool use (Step 3)" in log and "| T2_3b/tester_1 | 3b | run_python | 2/2 |" in log
        assert "B4_strong/tester_1 (reference)" in log
        analyze.write_csv(rows)


if __name__ == "__main__":
    test_analyze_reads_tool_runs()
    test_prompt_keeps_the_b4_task()
    test_recorded_t1_t2_prompts_unchanged()
    test_loop_recovers()
    test_3a_no_feedback()
    test_no_tool_call()
    test_rejected_tool_call_is_a_model_error()
    test_repeat_hint()
    test_submit_check_and_distractors()
    test_condition_fingerprint_includes_tools()
    print("OK - step3 checks passed")
