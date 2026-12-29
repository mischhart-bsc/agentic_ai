"""Offline test for step5_multiagent.py: model and docker are simulated, the experiment lives in a temp dir.

Run:  python tests/test_step5.py
"""
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import step5_multiagent as s5  # noqa: E402
from src import runner  # noqa: E402
from src.tools import schemas  # noqa: E402
from src.trace import Case  # noqa: E402
from test_step3 import GOOD, docker, make_exp, scripted  # noqa: E402


def run(codes, verdict):
    """codes: what the workers send, in order. The fake docker only lets a script with "fixed" in it succeed."""
    fake, seen = scripted([("", [("run_python", {"code": c})]) for c in codes])
    critic = lambda run, messages, label="llm_call", **kw: verdict      # noqa: E731
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s5, "chat", critic), \
            mock.patch.object(s5, "chat_tools", fake), mock.patch.object(runner.subprocess, "run", docker):
        case = Case(make_exp(tmp, "M1", "5a", ["run_python"]), 101)
        return s5.run_linear(case, "TASK", "SCHEMA", schemas(["run_python"]), shims=True), seen


def test_hand_off_and_one_revision():
    result, seen = run([GOOD, "print('a1')", "print('a2')"], '{"approved": false, "problems": ["year missing"]}')
    assert "data preparer" in seen[0][0]["content"] and "You are the analyst" in seen[1][0]["content"]
    assert "year missing" in seen[2][0]["content"] and "print('a1')" in seen[2][0]["content"]
    assert result["exit_code"] == 0 and result["tool_use"]["ended_by"] == "revised"
    assert "TASK" not in seen[0][0]["content"] and "SCHEMA" in seen[0][0]["content"]   # the preparer gets no full task
    assert s5.PREPARED in seen[1][0]["content"]


def test_failed_revision_keeps_the_earlier_version():
    result, seen = run(["p1", "p2", "p3", GOOD, "x", "y", "z"], '{"approved": false, "problems": ["p"]}')
    assert s5.NOT_PREPARED in seen[3][0]["content"]
    assert result["tool_use"]["ended_by"] == "revision_failed" and result["exit_code"] == 0


def test_approved_and_unreadable_critique():
    for verdict in ('{"approved": true, "problems": []}', "looks fine"):
        result, seen = run([GOOD, "print('a1')"], verdict)
        assert len(seen) == 2 and result["tool_use"]["ended_by"] == "approved"


def test_manager_decides_and_failed_job_keeps_the_good_script():
    asked = []

    def chat(run, messages, label="llm_call", **kw):
        asked.append(messages[0]["content"])
        return next(answers)

    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s5, "chat", chat), \
            mock.patch.object(runner.subprocess, "run", docker):
        case = Case(make_exp(tmp, "M2", "5b", ["run_python"]), 101)
        answers = iter(['{"next": "analyst", "job": "count"}', '{"next": "preparer", "job": "load"}', "nonsense",
                        '{"next": "critic", "job": "check"}', '{"approved": false, "problems": ["no plot"]}',
                        '{"next": "finish", "job": ""}'])
        fake, seen = scripted([("", [("run_python", {"code": c})]) for c in (GOOD, "a", "b", "c")])
        with mock.patch.object(s5, "chat_tools", fake):
            # the fake docker only runs scripts with "fixed": the preparer's code is appended to GOOD, so it runs too
            result = s5.run_managed(case, "TASK", "SCHEMA", schemas(["run_python"]), shims=True)
    assert "Your job now, given by the manager: count" in seen[0][0]["content"]
    assert "could not be read" in asked[3] and "no plot" in asked[-1]
    assert result["exit_code"] == 0 and result["tool_use"]["ended_by"] == "finish"


if __name__ == "__main__":
    test_manager_decides_and_failed_job_keeps_the_good_script()
    test_hand_off_and_one_revision()
    test_failed_revision_keeps_the_earlier_version()
    test_approved_and_unreadable_critique()
    print("ok")
