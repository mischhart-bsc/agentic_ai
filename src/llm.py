"""Ollama-Call over the OpenAI-Client + Trace-Logging.

The call runs in a worker thread; the caller waits at most config.LLM_MAX_SECONDS in total. This is a real
wall-clock limit: it also fires when Ollama stalls and no token arrives at all (a check inside the stream
loop would only run when the next token comes).

    chat(...)        -> the answer text (Step 1, Step 2, judges)
    chat_tools(...)  -> (answer text, tool calls) for Step 3: the tool schemas are sent with the request and the
                        model may answer with function calls instead of (or next to) text
"""
import threading

from openai import OpenAI

import config
from src.trace import timer

# timeout = max. wait for one network step; the total limit is LLM_MAX_SECONDS below
client = OpenAI(base_url=config.OLLAMA_URL, api_key="ollama", timeout=300, max_retries=0)  # key is ignored


def _merge_tool_deltas(calls, deltas):
    """Streamed tool calls arrive in pieces (OpenAI format: index, id, function.name, function.arguments chunks).
    Ollama usually sends each call whole in one chunk; the merge works for both."""
    for d in deltas or []:
        idx = getattr(d, "index", None)
        idx = len(calls) if idx is None else idx
        call = calls.setdefault(idx, {"id": None, "name": "", "arguments": ""})
        call["id"] = getattr(d, "id", None) or call["id"]
        fn = getattr(d, "function", None)
        if fn is not None:
            call["name"] += getattr(fn, "name", None) or ""
            call["arguments"] += getattr(fn, "arguments", None) or ""


def _call(run, messages, label, max_tokens, model, temperature, tools, kw):
    model = model or config.MODEL
    temperature = config.TEMPERATURE if temperature is None else temperature
    t = timer()
    parts, calls = [], {}
    state = {"stream": None, "usage": None, "finish": None, "error": None}
    extra = {"tools": tools} if tools else {}
    if config.REASONING:
        extra["reasoning_effort"] = config.REASONING

    def consume():
        try:
            state["stream"] = client.chat.completions.create(
                model=model, messages=messages,
                temperature=temperature, max_tokens=max_tokens or config.MAX_TOKENS,
                stream=True, stream_options={"include_usage": True}, **extra, **kw)
            for chunk in state["stream"]:
                if chunk.usage:
                    state["usage"] = chunk.usage
                if chunk.choices:
                    delta = chunk.choices[0].delta
                    parts.append(getattr(delta, "content", None) or "")
                    _merge_tool_deltas(calls, getattr(delta, "tool_calls", None))
                    state["finish"] = chunk.choices[0].finish_reason or state["finish"]
        except Exception as e:          # noqa: BLE001 - also the error caused by closing the stream below
            state["error"] = e

    worker = threading.Thread(target=consume, daemon=True)
    worker.start()
    worker.join(timeout=config.LLM_MAX_SECONDS)
    if worker.is_alive():               # time is up: close the connection -> Ollama stops generating
        state["finish"] = "wall_timeout"
        if state["stream"] is not None:
            state["stream"].close()
        worker.join(timeout=2)            # do not wait for a thread that is still blocked

    text = "".join(parts)
    tool_calls = [calls[i] for i in sorted(calls)]
    usage = state["usage"]
    entry = dict(label=label, model=model, seed=kw.get("seed"), seconds=t(),
                 finish_reason=state["finish"],
                 prompt_tokens=usage.prompt_tokens if usage else None,
                 completion_tokens=usage.completion_tokens if usage else len(parts),
                 messages=messages, response=text)
    if tools:
        entry.update(tools=[x["function"]["name"] for x in tools], tool_calls=tool_calls)
    run.log("llm", **entry)
    if state["finish"] == "wall_timeout":
        raise TimeoutError(f"LLM call exceeded {config.LLM_MAX_SECONDS}s ({len(parts)} chunks received)")
    if state["error"] is not None:
        raise state["error"]
    return text, tool_calls


def chat(run, messages, label="llm_call", max_tokens=None, model=None, temperature=None, **kw):
    """run: a trace.Version (anything with .log). kw goes to the API, e.g. seed=101.
    model / temperature: only for calls that are not part of an experiment (the judges); default from config."""
    text, _ = _call(run, messages, label, max_tokens, model, temperature, None, kw)
    return text


def chat_tools(run, messages, tools, label="llm_call", max_tokens=None, **kw):
    """Like chat(), with tool schemas (OpenAI format). Returns (text, tool_calls); every tool call is
    {"id", "name", "arguments"} with arguments as the raw JSON string the model produced (parsed by src/tools.py,
    so a malformed call is measured, not hidden)."""
    return _call(run, messages, label, max_tokens, None, None, tools, kw)
