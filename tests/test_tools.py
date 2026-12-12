"""Offline test for src/tools.py, src/tool_metrics.py and the tool-call part of src/llm.py (no Ollama, no Docker).

Run:  python tests/test_tools.py
"""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import llm  # noqa: E402
from src.checker import GT  # noqa: E402
from src.tool_metrics import tool_metrics  # noqa: E402
from src.tools import DISTRACTORS, check_text, parse_call, schemas  # noqa: E402


def call(name, args):
    return {"id": "c1", "name": name, "arguments": args if isinstance(args, str) else json.dumps(args)}


def test_schemas():
    assert [t["function"]["name"] for t in schemas(["run_python"])] == ["run_python"]
    t = schemas(["run_python", "submit_results"], distractors=3)
    assert len(t) == 5 and t[2]["function"]["name"] == list(DISTRACTORS)[0]
    for bad in (lambda: schemas(["rm_rf"]), lambda: schemas(["run_python"], distractors=99)):
        try:
            bad()
            raise AssertionError("expected ValueError")
        except ValueError:
            pass


def test_parse_call():
    tools = schemas(["run_python", "submit_results"], distractors=3)
    assert parse_call(call("run_python", {"code": "print(1)"}), tools)[1] == "ok"
    assert parse_call(call("run_code", {"code": "x"}), tools)[1] == "unknown_tool"
    assert parse_call(call("run_python", '{"code": "print(1)"'), tools)[1] == "bad_json"
    assert parse_call(call("run_python", '"print(1)"'), tools)[1] == "bad_json"         # JSON, but not an object
    assert parse_call(call("run_python", {"script": "x"}), tools)[1] == "missing_arg"
    assert parse_call(call("run_python", {"code": 42}), tools)[1] == "wrong_type"
    assert parse_call(call("run_python", {"code": "  "}), tools)[1] == "wrong_type"
    assert parse_call(call("submit_results", {"results": "{}", "report": "r"}), tools)[1] == "wrong_type"
    assert parse_call(call("submit_results", {"results": {}, "report": "r"}), tools)[1] == "ok"
    assert parse_call(call("convert_units", {"value": True, "from_unit": "a", "to_unit": "b"}), tools)[1] == "wrong_type"
    assert parse_call(call("convert_units", {"value": 3, "from_unit": "a", "to_unit": "b"}), tools)[1] == "ok"
    # a tool that exists but was not sent counts as unknown
    assert parse_call(call("check_results", {"results": {}}), tools)[1] == "unknown_tool"


def test_check_text_never_reveals_values():
    wrong = {"n_months": 60, "busiest_month": "2024-08", "n_strong": 5}
    text = check_text(wrong)
    assert "n_months: REFUTED" in text and "busiest_month: REFUTED" in text and "flares_per_year: MISSING" in text
    for v in ("61", "2024-09", "1637", "1,637"):
        assert v not in text, v
    right = {"n_months": GT["n_months"]}
    assert "n_months: supported" in check_text(right)


def test_tool_metrics():
    def e(kind, **f):
        return {"version": "3b", "kind": kind, **f}
    entries = [e("version_start"),
               e("llm", stage="turn1", tool_calls=[{"name": "run_python"}], response=""),
               e("tool", stage="turn1", name="run_python", status="ok", exit_code=1),
               e("tool", stage="turn1", name="search_web", status="ok", exit_code=None),
               e("llm", stage="turn2", tool_calls=[{"name": "run_python"}], response=""),
               e("tool", stage="turn2", name="run_python", status="bad_json", exit_code=None),
               e("llm", stage="turn3", tool_calls=[{"name": "run_python"}], response=""),
               e("tool", stage="turn3", name="run_python", status="ok", exit_code=0),
               e("llm", stage="turn4", tool_calls=[], response="Done."),
               e("tool_loop_end", ended_by="text_answer")]
    m = tool_metrics(entries, "3b")
    assert m["turns"] == 4 and m["calls"] == 4 and m["valid"] == 3
    assert m["by_tool"]["run_python"] == {"calls": 3, "valid": 2}
    assert m["status"] == {"ok": 3, "bad_json": 1}
    assert m["runs"] == 2 and m["runs_failed"] == 1 and m["recovered"] is True
    assert m["turn_first_success"] == 3 and m["multi_call_turns"] == 1 and m["distractor_calls"] == 1
    assert m["ended_by"] == "text_answer" and not m["code_in_text"] and not m["submitted"]

    # failed and never recovered; an older interrupted attempt of the same version is ignored
    entries2 = entries[:3] + [e("version_start"),
                              e("llm", stage="turn1", tool_calls=[{"name": "run_python"}], response=""),
                              e("tool", stage="turn1", name="run_python", status="ok", exit_code=1),
                              e("llm", stage="turn2", tool_calls=[], response="```python\nprint(1)\n```"),
                              e("tool_loop_end", ended_by="text_answer")]
    m = tool_metrics(entries2, "3b")
    assert m["runs"] == 1 and m["recovered"] is False and m["turn_first_success"] is None and m["code_in_text"]

    # no failure -> nothing to recover from
    m = tool_metrics([e("llm", stage="turn1", tool_calls=[{"name": "run_python"}], response=""),
                      e("tool", stage="turn1", name="run_python", status="ok", exit_code=0)], "3b")
    assert m["recovered"] is None and m["turn_first_success"] == 1


def test_error_signature_and_streaks():
    from src.tools import error_signature
    tb = 'Traceback (most recent call last):\n  File "/code/code.py", line 26, in <module>\n    x = df["year"]\nKeyError: \'year\''
    assert error_signature(tb) == "KeyError: 'year'"
    # the same SyntaxError at another line is the same error
    a = error_signature("  File \"/code/code.py\", line 83\nSyntaxError: unterminated string literal (detected at line 83)")
    b = error_signature("  File \"/code/code.py\", line 86\nSyntaxError: unterminated string literal (detected at line 86)")
    assert a == b == "SyntaxError: unterminated string literal (detected at line N)"
    assert error_signature("") is None and error_signature(None) is None

    def ex(code, err=""):
        return {"version": "3b", "kind": "exec", "exit_code": code, "stderr": err}
    k, v = "KeyError: 'year'", "ValueError: bad"
    m = tool_metrics([ex(1, k), ex(1, k), ex(1, k), ex(0), ex(1, k), ex(1, v), ex(1, k)], "3b")
    assert m["same_error_repeats"] == 2 and m["longest_error_streak"] == 3 and m["hints"] == 0
    m = tool_metrics([ex(0), ex(0)], "3b")
    assert m["same_error_repeats"] == 0 and m["longest_error_streak"] == 0


def test_grounded_share():
    from src.tool_metrics import grounded_share
    out = ("Busiest month 2024-09 with 1,724 flares.\n"
           "RESULTS_JSON: {\"n_months\": 61, \"flares_per_year\": {\"2021\": 694, \"2022\": 4787}, "
           "\"pct_strong_per_year\": {\"2021\": 4.18}, \"strong_share_increasing\": false}")
    seen = {"n_months": 61, "busiest_month": "2024-09", "busiest_month_count": 1724,
            "flares_per_year": {"2021": 694, "2022": 4787}, "pct_strong_per_year": {"2021": 4.178674},
            "strong_share_increasing": False}
    assert grounded_share(seen, [out]) == 1.0                  # 1,724 and 4.18 (rounded) count as seen
    # T3 s102 of the first attempt: invented values, nothing printed
    invented = {"n_months": 60, "busiest_month": "2021-03", "busiest_month_count": 27,
                "flares_per_year": {"2021": 145, "2022": 198}, "pct_strong_per_year": {"2021": 88.3}}
    assert grounded_share(invented, [""]) == 0.0
    assert grounded_share(invented, [out]) == 0.0              # 2021, 2022 are keys, not values: no free hits
    assert grounded_share({"n_months": 61, "n_strong": 1637}, [out]) == 0.5
    assert grounded_share({}, [out]) is None and grounded_share({"x": True}, [out]) is None


class FakeRun:
    def __init__(self):
        self.entries = []

    def log(self, kind, **fields):
        self.entries.append({"kind": kind, **fields})


def _chunk(content=None, tool_calls=None, finish=None):
    return SimpleNamespace(usage=None, choices=[SimpleNamespace(
        delta=SimpleNamespace(content=content, tool_calls=tool_calls), finish_reason=finish)])


def _tc(index, id=None, name=None, args=None):
    return SimpleNamespace(index=index, id=id, function=SimpleNamespace(name=name, arguments=args))


def test_chat_tools_merges_streamed_calls():
    stream = [_chunk(content=""),
              _chunk(tool_calls=[_tc(0, "call_a", "run_python", '{"code": "pri')]),
              _chunk(tool_calls=[_tc(0, None, None, 'nt(1)"}')]),
              _chunk(tool_calls=[_tc(1, "call_b", "search_web", '{"query": "x"}')], finish="tool_calls"),
              SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5), choices=[])]
    run = FakeRun()
    tools = schemas(["run_python"], distractors=1)
    with mock.patch.object(llm.client.chat.completions, "create", return_value=iter(stream)) as create:
        text, calls = llm.chat_tools(run, [{"role": "user", "content": "hi"}], tools, label="turn1", seed=101)
    assert create.call_args.kwargs["tools"] == tools
    assert text == ""
    assert calls == [{"id": "call_a", "name": "run_python", "arguments": '{"code": "print(1)"}'},
                     {"id": "call_b", "name": "search_web", "arguments": '{"query": "x"}'}]
    e = run.entries[0]
    assert e["kind"] == "llm" and e["tools"] == ["run_python", "search_web"] and e["tool_calls"] == calls
    assert e["finish_reason"] == "tool_calls" and e["prompt_tokens"] == 10

    # chat() without tools sends no tools and logs no tool fields (Step 1/2 unchanged)
    run = FakeRun()
    with mock.patch.object(llm.client.chat.completions, "create",
                           return_value=iter([_chunk(content="ok", finish="stop")])) as create:
        assert llm.chat(run, [{"role": "user", "content": "hi"}]) == "ok"
    assert "tools" not in create.call_args.kwargs and "tool_calls" not in run.entries[0]


if __name__ == "__main__":
    test_schemas()
    test_parse_call()
    test_check_text_never_reveals_values()
    test_tool_metrics()
    test_grounded_share()
    test_error_signature_and_streaks()
    test_chat_tools_merges_streamed_calls()
    print("OK - tool checks passed")
