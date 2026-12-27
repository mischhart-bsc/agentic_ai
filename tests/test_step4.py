"""Offline test for step4_planning.py: model and docker are simulated, the experiment lives in a temp dir.

Run:  python tests/test_step4.py
"""
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import step3_tools as s3  # noqa: E402
import step4_planning as s4  # noqa: E402
from src import runner  # noqa: E402
from src.tools import schemas  # noqa: E402
from src.trace import Case  # noqa: E402
from test_step3 import GOOD, docker, make_exp, scripted  # noqa: E402


def fake_plan(run, messages, label="llm_call", **kw):
    run.log("llm", label=label, seed=kw.get("seed"), prompt_tokens=10, completion_tokens=20, seconds=1.0,
            finish_reason="stop", messages=messages, response="1. load 2. count")
    return "1. load 2. count"


def test_plan_goes_into_the_loop_and_counts_as_cost():
    fake, seen = scripted([("", [("run_python", {"code": GOOD})]), ("Done.", [])])
    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(s4, "chat", fake_plan), \
            mock.patch.object(s3, "chat_tools", fake), mock.patch.object(runner.subprocess, "run", docker):
        case = Case(make_exp(tmp, "P1", "4a", ["run_python"]), 101)
        result = s4.run_planned(case, "TASK", schemas(["run_python"]), shims=True)
        first = seen[0][0]["content"]
        assert first.startswith("TASK") and first.endswith("1. load 2. count")
        assert result["exit_code"] == 0
        assert result["tool_use"]["turns"] == 2                        # the plan is not a turn of the loop
        assert (case.dir / "4a" / "plan.md").exists()
        assert result["cost"]                                          # printed below, must include the plan call
        print(result["cost"])


if __name__ == "__main__":
    test_plan_goes_into_the_loop_and_counts_as_cost()
    print("ok")
