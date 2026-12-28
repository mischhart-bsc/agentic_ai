"""Step 3: the tools the model can call, their schemas (OpenAI function format) and how a call is executed.

    run_python      runs a complete script in the Docker sandbox (src/runner.py: no network, data read-only).
                    STATELESS: every call is a fresh container, nothing is kept between calls (the script must load
                    the CSV itself). The same runner and the same shims as Step 1/2, so only the hand-over changes.
    submit_results  ends the task with the results as a JSON object + the report text (instead of printing a
                    RESULTS_JSON line, the format that failed most often in the old series, logbook 21/22)
    check_results   the 2c fact check as a tool: per key only supported / refuted / missing, never the correct
                    value; limited to max_checks calls, because unlimited calls would turn it into an oracle
    distractors     plausible tools the task does not need (web search, e-mail, ...): for the "more tools ->
                    worse?" experiment; they answer that they are not available in the sandbox

Repeat hint (T6, ToolBox(repeat_hint=True)): when run_python fails with the same error as the run_python call before
(error_signature), a note is added to the tool answer: same error, the last change did not remove the cause. It is a
plain observation by the code, like the 2b run observations, never a solution.

Every call is checked before it is executed and gets one status, so tool reliability is measured, not hidden:
    ok, unknown_tool, bad_json (arguments are not a JSON object), missing_arg, wrong_type, over_limit

One call of run_python = one attempt folder <version>/calls/<nn>_run_python/ (code.py, outputs/), so the code of
every attempt stays readable. The last executed attempt becomes the version that is evaluated (copied to
<version>/code.py and <version>/outputs/).
"""
import json
import re
import shutil

from src.checker import check
from src.feedback import describe_plots, _shorten
from src.runner import run_code

STDOUT_CHARS = 3000         # what the model sees of stdout (head and tail), as in the 2b feedback
STDERR_LINES = 25           # the end of a traceback is what matters

KEYS_TEXT = ('"n_months" (int), "busiest_month" ("YYYY-MM"), "busiest_month_count" (int), '
             '"flares_per_year" ({year: count}), "n_strong" (int), "pct_strong_per_year" ({year: percent}), '
             '"strong_share_increasing" (true only if the yearly percentage of strong flares rises from each year '
             'to the next across the full calendar years 2022-2025)')


def _fn(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description, "parameters": {
        "type": "object", "properties": properties, "required": required}}}


CORE = {
    "run_python": _fn(
        "run_python",
        "Run a complete Python 3.11 script in a sandbox (pandas, numpy, matplotlib; no network). The CSV is at "
        "/data/stix_flarelist.csv, plots must be saved into /outputs/. Every call starts a fresh process: nothing "
        "is kept between calls. Returns the exit code, the printed output, the error (if any) and the saved plots.",
        {"code": {"type": "string", "description": "the complete Python script"}}, ["code"]),
    "submit_results": _fn(
        "submit_results",
        "Submit the final answer and end the task: the requested results as a JSON object and the report text.",
        {"results": {"type": "object", "description": "JSON object with the keys " + KEYS_TEXT},
         "report": {"type": "string", "description": "the findings as a short report (5-10 sentences)"}},
        ["results", "report"]),
    "check_results": _fn(
        "check_results",
        "Check results against an independent computation from the CSV. Says per key only 'supported', "
        "'refuted' or 'missing'; it never reveals the correct value. Can be called only a limited number of times.",
        {"results": {"type": "object", "description": "JSON object with the keys " + KEYS_TEXT}}, ["results"]),
}

# Plausible but useless for this task. Fixed order: --distractors N takes the first N.
DISTRACTORS = {
    "search_web": _fn("search_web", "Search the web and return the top results.",
                      {"query": {"type": "string"}}, ["query"]),
    "get_current_time": _fn("get_current_time", "Return the current date and time in a time zone.",
                            {"timezone": {"type": "string", "description": "e.g. Europe/Zurich"}}, ["timezone"]),
    "convert_units": _fn("convert_units", "Convert a value from one unit to another.",
                         {"value": {"type": "number"}, "from_unit": {"type": "string"}, "to_unit": {"type": "string"}},
                         ["value", "from_unit", "to_unit"]),
    "send_email": _fn("send_email", "Send an e-mail.",
                      {"to": {"type": "string"}, "subject": {"type": "string"}, "body": {"type": "string"}},
                      ["to", "subject", "body"]),
    "translate_text": _fn("translate_text", "Translate a text into another language.",
                          {"text": {"type": "string"}, "target_language": {"type": "string"}},
                          ["text", "target_language"]),
    "read_url": _fn("read_url", "Download a web page and return its text.", {"url": {"type": "string"}}, ["url"]),
    "create_calendar_event": _fn("create_calendar_event", "Create a calendar event.",
                                 {"title": {"type": "string"}, "date": {"type": "string"}}, ["title", "date"]),
    "get_stock_price": _fn("get_stock_price", "Return the latest price of a stock.",
                           {"symbol": {"type": "string"}}, ["symbol"]),
}
DISTRACTOR_ANSWER = "Not available: this sandbox has no network and no external services."

JSON_TYPES = {"string": str, "object": dict, "number": (int, float), "integer": int, "array": list, "boolean": bool}


def schemas(names, distractors=0):
    """The tool list sent to the model: the named core tools (in the given order), then the first n distractors."""
    unknown = [n for n in names if n not in CORE]
    if unknown:
        raise ValueError(f"Unknown tool(s): {', '.join(unknown)} (known: {', '.join(CORE)})")
    if not 0 <= distractors <= len(DISTRACTORS):
        raise ValueError(f"--distractors must be 0..{len(DISTRACTORS)}")
    return [CORE[n] for n in names] + list(DISTRACTORS.values())[:distractors]


def parse_call(call, tools):
    """(arguments, status, detail) of one tool call, checked against the schemas that were sent."""
    known = {t["function"]["name"]: t["function"]["parameters"] for t in tools}
    name = call.get("name") or ""
    if name not in known:
        return None, "unknown_tool", f"there is no tool named '{name}' (available: {', '.join(known)})"
    raw = call.get("arguments")
    try:
        args = json.loads(raw) if isinstance(raw, str) and raw.strip() else (raw if isinstance(raw, dict) else {})
    except json.JSONDecodeError as e:
        return None, "bad_json", f"the arguments are not valid JSON ({e.msg} at position {e.pos})"
    if not isinstance(args, dict):
        return None, "bad_json", "the arguments must be a JSON object"
    params = known[name]
    missing = [p for p in params.get("required", []) if p not in args]
    if missing:
        return args, "missing_arg", f"missing argument(s): {', '.join(missing)}"
    for p, spec in params["properties"].items():
        want = JSON_TYPES.get(spec.get("type"))
        if p in args and want and (not isinstance(args[p], want) or isinstance(args[p], bool) and want is not bool):
            return args, "wrong_type", f"argument '{p}' must be of type {spec['type']}"
    if name == "run_python" and not args["code"].strip():
        return args, "wrong_type", "argument 'code' is empty"
    return args, "ok", ""


class Attempt:
    """One run_python call: its own folder (code.py, outputs/); trace lines go to the version it belongs to."""

    def __init__(self, version, n):
        self.version = version
        self.dir = version.dir / "calls" / f"{n:02d}_run_python"
        (self.dir / "outputs").mkdir(parents=True)

    def log(self, kind, **fields):
        return self.version.log(kind, **fields)

    def save_code(self, code):
        path = self.dir / "code.py"
        path.write_text(code, encoding="utf-8")
        return path


def run_result_text(res, out_dir):
    """What the model sees after run_python (3b): exit code, printed output, traceback tail, plots."""
    stdout, stderr = (res.get("stdout") or "").strip(), (res.get("stderr") or "").strip()
    lines = [f"Exit code: {res['exit_code']}" + (" (the script finished)" if res["exit_code"] == 0 else " (the script failed)")]
    lines.append("Printed output (stdout):\n" + (f"```\n{_shorten(stdout, STDOUT_CHARS)}\n```" if stdout
                                                  else "(nothing was printed)"))
    if stderr:
        tail = "\n".join(stderr.splitlines()[-STDERR_LINES:])
        lines.append(f"Error output (stderr, last {STDERR_LINES} lines):\n```\n{tail}\n```")
    lines.append("Saved plots in /outputs/:\n" + describe_plots(out_dir))
    return "\n\n".join(lines)


def error_signature(stderr):
    """The error that ended a script, comparable between attempts: the last unindented line of stderr (the exception
    line, e.g. "KeyError: 'year'") with every number replaced by N, so "unterminated string literal (detected at line
    83)" and "... line 86" count as the same error. None if stderr has no such line."""
    lines = [l for l in (stderr or "").splitlines() if l.strip() and not l.startswith(" ")]
    return re.sub(r"\d+", "N", lines[-1].strip())[:200] if lines else None


SAME_ERROR_HINT = ("Note: this is the same error as in your previous run_python call{times}: {sig}. Your last change "
                   "did not remove its cause. Read the failing line in the traceback again and check the assumption "
                   "behind it (column names, data types, formats) before you change the code.")


def check_text(results):
    """check_results: supported / refuted / missing per key, never the value (the same rule as the 2c feedback)."""
    out = []
    for key, ok in check(results).items():
        if ok is None:
            continue
        out.append(f"- {key}: " + ("MISSING" if key not in results else "supported" if ok else "REFUTED"))
    return "Independent check of your results:\n" + "\n".join(out)


class ToolBox:
    """Executes the tool calls of one version (one seed of a Step-3 run) and keeps what is needed afterwards:
    the last executed script, the submitted results and every call with its status (for the metrics)."""

    def __init__(self, version, tools, shims=False, max_checks=1, repeat_hint=False, preload=""):
        self.preload = preload           # Step 5c: text that runs in the sandbox before the code (src/robust.py)
        self.version, self.tools, self.shims, self.max_checks = version, tools, shims, max_checks
        self.repeat_hint = repeat_hint   # T6: say so when run_python fails with the same error as the run before
        self.last_error, self.error_streak = None, 0
        self.calls = []             # {"turn", "name", "status", "exit_code"}
        self.last_run = None        # {"code", "res", "dir"} of the last executed run_python call
        self.submitted = None       # {"results", "report"}
        self.checks_used = 0
        self.n_runs = 0

    def execute(self, call, turn):
        """Check and execute one call. Returns the text that goes back to the model as the tool message."""
        args, status, detail = parse_call(call, self.tools)
        name, exit_code = call.get("name") or "", None
        if status == "ok" and name == "check_results" and self.checks_used >= self.max_checks:
            status, detail = "over_limit", f"check_results can be called at most {self.max_checks} time(s)"
        if status != "ok":
            answer = f"Tool call rejected ({status}): {detail}"
        elif name == "run_python":
            self.n_runs += 1
            attempt = Attempt(self.version, self.n_runs)
            res = run_code(attempt, args["code"], shims=self.shims, preload=self.preload)
            exit_code = res["exit_code"]
            self.last_run = {"code": args["code"], "res": res, "dir": attempt.dir}
            answer = run_result_text(res, attempt.dir / "outputs")
            sig = error_signature(res.get("stderr")) if exit_code != 0 else None
            self.error_streak = self.error_streak + 1 if sig and sig == self.last_error else (1 if sig else 0)
            self.last_error = sig
            if self.repeat_hint and self.error_streak >= 2:
                times = f" ({self.error_streak} runs in a row)" if self.error_streak > 2 else ""
                hint = SAME_ERROR_HINT.format(times=times, sig=sig)
                answer = f"{answer}\n\n{hint}"
                self.version.log("hint", stage=f"turn{turn}", streak=self.error_streak, signature=sig)
        elif name == "submit_results":
            self.submitted = {"results": args["results"], "report": args["report"]}
            answer = "Results received. The task is finished."
        elif name == "check_results":
            self.checks_used += 1
            answer = check_text(args["results"])
        else:
            answer = DISTRACTOR_ANSWER
        self.calls.append({"turn": turn, "name": name, "status": status, "exit_code": exit_code})
        self.version.log("tool", stage=f"turn{turn}", name=name, status=status, detail=detail,
                         arguments=call.get("arguments"), exit_code=exit_code, answer=answer)
        return answer

    def reject(self, name, status, detail, turn):
        """A call that never reached execute(): Ollama rejected it already (arguments not valid JSON)."""
        self.calls.append({"turn": turn, "name": name, "status": status, "exit_code": None})
        self.version.log("tool", stage=f"turn{turn}", name=name, status=status, detail=detail,
                         arguments=None, exit_code=None, answer=None)

    def finalize(self):
        """(code, res) of the version that is evaluated: the last executed script, copied into the version folder.
        Submitted results become outputs/results.json (the checker reads that file first) and the submitted report
        is put in front of stdout.txt, so the report metrics read it like a printed report."""
        v = self.version
        if self.last_run is None:
            code, res = None, None
        else:
            code, res = self.last_run["code"], dict(self.last_run["res"])
            v.save_code(code)
            for f in (self.last_run["dir"] / "outputs").iterdir():
                (shutil.copytree if f.is_dir() else shutil.copy2)(f, v.dir / "outputs" / f.name)
        if self.submitted is not None:
            (v.dir / "outputs" / "results.json").write_text(
                json.dumps(self.submitted["results"], ensure_ascii=False, default=str), encoding="utf-8")
            res = res or {"exit_code": None, "stdout": "", "stderr": "no run_python call (results submitted only)"}
            res["stdout"] = f"{self.submitted['report']}\n\n{res.get('stdout') or ''}"
        return code, res
