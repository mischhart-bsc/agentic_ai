"""Offline test for tools/run_missing.py: who has to run what (no Ollama, no Docker).

Run:  python tests/test_run_missing.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import run_missing as rm  # noqa: E402


def add(root, cond, run, status="complete", base=None):
    d = Path(root) / cond / run
    d.mkdir(parents=True)
    (d.parent / "condition.json").write_text("{}", encoding="utf-8")
    (d / "run.json").write_text(json.dumps({"status": status, "base_run": base, "started": "2026-12-01T10:00:00",
                                            "finished": "2026-12-01T11:00:00" if status == "complete" else None}), encoding="utf-8")


def of(person, root):
    return {r["cond"]: r for r in rm.plan(person, root)}


def test_plan():
    with tempfile.TemporaryDirectory() as root:
        add(root, "B4_strong", "jan_1")
        add(root, "B4_strong", "mischa_1")
        add(root, "R2_2b", "mischa_1", "running", "B4_strong/mischa_1")
        add(root, "R3_2c", "vanessa_1")
        add(root, "P1_plan_text", "jan_1")
        jan, mischa, vanessa = of("jan", root), of("mischa", root), of("vanessa", root)
        assert jan["B4_strong"]["state"] == "done" and vanessa["B4_strong"]["state"] == "todo"          # main: everybody
        assert "M4_no_critic" in jan and "M4_no_critic" not in vanessa and "P2_plan_json" not in jan     # small: the owner
        assert vanessa["P1_plan_text"]["state"] == "done"                                               # small: once is enough
        assert jan["R3_2c"]["cmd"][-3:] == ["--base", "B4_strong/jan_1", "--repeat"]                     # own baseline
        assert mischa["R2_2b"]["info"] == "continues mischa_1" and "B4_strong/mischa_1" in mischa["R2_2b"]["cmd"]
        assert vanessa["S1_single_v2"]["state"] == "wait" and jan["S1_single_v2"]["state"] == "todo"                                                  # not pushed yet
        assert "--change" in jan["M4_no_critic"]["cmd"] and rm.minutes("R3_2c", root) == "60 min"


def test_running_elsewhere():
    with tempfile.TemporaryDirectory() as root:
        add(root, "S1_single", "jan_1", "running")
        assert rm.active("jan", root) == []
        (Path(root) / "S1_single" / "jan_1" / "s101").mkdir()
        (Path(root) / "S1_single" / "jan_1" / "s101" / "trace.jsonl").write_text("{}")
        assert rm.active("jan", root) == ["S1_single/jan_1"] and rm.active("mischa", root) == []


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
