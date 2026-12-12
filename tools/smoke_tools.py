"""Setup check for Step 3: can the model call tools through Ollama at all? Run this before any T experiment.

The model gets the real run_python tool and a tiny task. It must answer with a NATIVE tool call (the tool_calls field
of the API), not with text that only looks like one. Then the call is executed in the sandbox and the result goes back
once, to see that the second turn works as well. Runs in a temporary folder: nothing is kept.

Run:  python tools/smoke_tools.py      expected: "native tool call: yes", exit 0, 33076, and a final answer
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # project folder: config.py, src/

import config  # noqa: E402
from src.experiment import Experiment  # noqa: E402
from src.llm import chat_tools  # noqa: E402
from src.tools import ToolBox, schemas  # noqa: E402
from src.trace import Case  # noqa: E402

PROMPT = (f"Use the tool run_python to run a Python script that loads /data/{config.DATA_FILE} with pandas and prints "
          "the number of rows. After you have seen the result, answer with one sentence that states the number.")

with tempfile.TemporaryDirectory() as tmp:
    exp = Experiment("S1_smoke_tools", "3b", {"smoke": PROMPT}, [1], person="smoke", root=tmp)
    print(f"model {config.MODEL}, digest {exp.manifest['model_digest'] or 'NOT FOUND (is Ollama running?)'}")
    tools = schemas(["run_python"])
    version = Case(exp, 1).version("3b")
    box = ToolBox(version, tools)
    messages = [{"role": "user", "content": PROMPT}]

    text, calls = chat_tools(version, messages, tools, label="turn1")
    print(f"native tool call: {'yes' if calls else 'NO'}")
    if not calls:
        print("The model answered with text instead:\n" + text[:1500])
        print("\n-> Tool calling does not work with this model/template. Check `ollama show --template "
              f"{config.MODEL}` (it must contain .Tools) and the Ollama version (ollama -v).")
        sys.exit(1)
    for c in calls:
        print(f"  call: {c['name']}({c['arguments'][:200]})")
    c = calls[0]
    c["id"] = c.get("id") or "call_1"
    answer = box.execute(c, 1)
    print("tool result:\n  " + answer.replace("\n", "\n  ")[:800])
    messages += [{"role": "assistant", "content": text or "",
                  "tool_calls": [{"id": c["id"], "type": "function",
                                  "function": {"name": c["name"], "arguments": c["arguments"]}}]},
                 {"role": "tool", "tool_call_id": c["id"], "content": answer}]
    text2, calls2 = chat_tools(version, messages, tools, label="turn2")
    print(f"second turn: {'another tool call' if calls2 else 'text'} -> {(text2 or json.dumps(calls2))[:300]}")
    ok = calls and box.last_run and box.last_run["res"]["exit_code"] == 0
    print("OK - tool calling works" if ok else "PROBLEM - see above")
    sys.exit(0 if ok else 1)
