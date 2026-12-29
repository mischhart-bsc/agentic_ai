"""Offline test for step5_single.py (S1): the model is scripted, the generated code really runs (locally).

Run:  python tests/test_step5_single.py
"""
import re
import sys
import tempfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import config  # noqa: E402
import step5_robust as s5  # noqa: E402
import step5_single as s1  # noqa: E402
import step5_team as m4  # noqa: E402
from src import runner  # noqa: E402
from src.trace import Case  # noqa: E402
from test_step3 import make_exp  # noqa: E402
from test_step5_robust import local  # noqa: E402
from test_step5_team import CORE, CSV, DONE, FINE, FIRST, MEANING, RELATION, SECOND, SUMMARY, plot  # noqa: E402

ROLES = r"\b(team|strategist|analyst|critic|reporter)\b"


def run(limit=s1.MAX_CHARS):
    """Returns (result, all message lists, trace text)."""
    seen, ideas, core = [], iter([FIRST, SECOND]), iter(CORE)
    refuse = iter(['{"answers_question": false, "names_clear": true, "method_fits": true, "fix": "Add the maximum."}'])

    def chat(ver, messages, label="", seed=None, **kw):
        seen.append(messages)
        text = messages[-1]["content"]
        text = text[text.index("Step: "):]
        ver.log("llm", label=label, seed=seed, prompt_tokens=1, completion_tokens=1, seconds=0.1, response="")
        if text.startswith("Step: decide"):
            return next(ideas)
        if text.startswith("Step: write short Python"):
            return next(core, None) or (RELATION if "rank_correlation(df[" in text.split("Rules:")[0] else plot())
        if text.startswith("Step: check ONE"):
            return next(refuse, FINE)
        return DONE if text.startswith("Step: check the") else SUMMARY if text.startswith("Step: write the") else "The value is clear."

    with tempfile.TemporaryDirectory() as tmp, mock.patch.object(config, "DATA_DIR", Path(tmp)), \
            mock.patch.object(s5, "chat", chat), mock.patch.object(s1, "MAX_CHARS", limit), \
            mock.patch.object(runner.subprocess, "run", local):
        (Path(tmp) / config.DATA_FILE).write_text(CSV, encoding="utf-8")
        case = Case(make_exp(tmp, "S1", "5s", ["run_python"]), 101)
        result = m4.run_team(case, s5.profile(), MEANING, make=s1.Agent)
        return result, seen, case.trace_file.read_text(encoding="utf-8")


def test_same_instructions_without_roles():
    for name in m4.PROMPTS:
        team, single = m4.read_prompt(name), s1.read_prompt(name)
        assert not re.search(ROLES, single), name
        same = set(team.splitlines()) & set(single.splitlines())
        assert len(set(team.splitlines()) - same) <= 3, name                 # only the lines with a role differ


def test_run_with_memory():
    r, seen, trace = run()
    assert r["exit_code"] == 0 and r["failed_jobs"] == [] and r["funnel"]["keys_complete"] and r["n_plots"] == 7
    leaks = {l for ms in seen for m in ms[1:] for l in m["content"].splitlines() if re.search(ROLES, l)}
    assert not leaks, leaks
    assert len(seen[0]) == 2 and len(seen[-1]) > 20 and seen[-1][0]["role"] == "system" and '"to": "check"' in trace
    everything = "\n".join(m["content"] for m in seen[-1])
    assert "Reported values:" in everything and "Your own check says: Add the maximum." in "\n".join(m[-1]["content"] for m in seen)


def test_memory_is_limited():
    size = lambda ms: sum(len(m["content"]) for m in ms)
    seen = run()[1]
    longest = max(size([ms[0], ms[-1]]) for ms in seen)                  # needed even without memory
    limit = (longest + max(map(size, seen))) // 2
    r, seen, trace = run(limit)
    assert r["exit_code"] == 0 and max(map(size, seen)) <= limit
    assert re.search(r'"dropped": [1-9]', trace) and all(ms[0]["role"] == "system" for ms in seen)


if __name__ == "__main__":
    for name, test in list(globals().items()):
        if name.startswith("test_"):
            test()
            print("ok", name)
