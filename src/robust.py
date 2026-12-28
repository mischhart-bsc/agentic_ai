"""Step 5c: what surrounds the generated code so that one mistake no longer ends a run (used by step5_robust.py).

Nothing here knows an answer or a column name of this dataset. Five separate parts, each can be switched off
(step5_robust.py --without ...), so its effect can be measured:

    typed    LOADER: text columns that hold ISO timestamps are found from their values and loaded as datetime64
    state    STATE_HOOK: after a crash the model sees which columns / dtypes its tables had at that moment
    reseed   a retry uses another seed (same seed + nearly the same prompt = nearly the same broken code)
    verify   result_problems(): are the requested keys there, of the asked type, consistent with each other?
             plot_problems(): does a plot show constant, empty or identical data?  drop_typed_prints(): typed-in numbers
    critic   a second model call reviews the report, one revision (step5_robust.py)

fix_indent() repairs one tokenizer artefact (a line that starts with a single stray space) and nothing else.
"""
import ast
import json
import re

from src.checker import numbers_in
from src.evaluate import JSON_SCHEMA, _json_type_ok

SCHEMA = {**JSON_SCHEMA, "flares_per_month": "dict"}        # flares_per_month: only asked for in Step 5d
FIXES = ("typed", "state", "reseed", "verify", "critic")
MARK = "@@RESULTS@@"
CELL = "@@CELL@@"                 # printed before every cell: what follows the last one is the output of the new cell

# ---------------------------------------------------------------- code that runs INSIDE the sandbox
LOADER = '''import json
import re

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def load_data(path, typed=True):
    """Load a CSV; text columns whose values are all ISO timestamps become datetime64."""
    data = pd.read_csv(path, low_memory=False)
    if typed:
        for col in data.columns:
            text = data[col].dropna()
            if len(text) and text.map(lambda v: isinstance(v, str)).all() \\
                    and text.str.match(r"\\d{4}-\\d{2}-\\d{2}[T ]\\d{2}:\\d{2}").all():
                data[col] = pd.to_datetime(data[col], format="ISO8601")
    return data


'''

RESULT_HELPER = '''class Years(dict):
    """{year: value}; results["x"][2024] and results["x"]["2024"] both work."""

    def __missing__(self, key):
        if isinstance(key, str):
            raise KeyError(key)
        return self[str(key)]

    def get(self, key, default=None):
        return dict.get(self, str(key), default)

    def __contains__(self, key):
        return dict.__contains__(self, str(key))


def _plain_result(o):
    return o.to_dict() if isinstance(o, (pd.Series, pd.DataFrame)) else o.tolist() if hasattr(o, "tolist") else str(o)


'''
# after every cell: plain JSON values, so results has the same (text) keys that the next prompt shows
CLEAN = "results = json.loads(json.dumps(results, default=_plain_result), object_hook=lambda d: Years(sorted(d.items())))\nresults = dict(results)"
EPILOGUE = f'''

print("{MARK}" + json.dumps(results))
'''

# Runs before the generated file (not part of code.py). stderr still ends with the normal traceback.
STATE_HOOK = '''
import sys as _sys


def _state(kind, value, tb):
    import traceback
    import pandas as pd
    scope, t = {}, tb
    while t is not None:
        if t.tb_frame.f_code.co_filename.startswith("/code/"):
            scope = {**scope, **t.tb_frame.f_locals}
        t = t.tb_next
    lines = []
    for name, v in scope.items():
        if name.startswith("_"):
            continue
        if isinstance(v, pd.DataFrame):
            cols = ", ".join(f"{c} ({d})" for c, d in list(v.dtypes.items())[-12:])
            more = f"last 12 of {v.shape[1]} columns: " if v.shape[1] > 12 else "columns: "
            lines.append(f"  {name}: DataFrame, {len(v)} rows, {more}{cols}")
        elif isinstance(v, pd.Series):
            lines.append(f"  {name}: Series of {v.dtype}, {len(v)} values, index {type(v.index).__name__} of {v.index.dtype}")
        elif isinstance(v, (int, float, str)):
            lines.append(f"  {name}: {type(v).__name__} = {str(v)[:60]!r}")
    if lines:
        print("Variables when the error happened:\\n" + "\\n".join(lines[-15:]), file=_sys.stderr)
    frames = [f for f in traceback.extract_tb(tb) if f.filename.startswith("/code/")]
    print("Traceback (most recent call last):\\n" + "".join(traceback.format_list(frames))
          + "".join(traceback.format_exception_only(kind, value)), file=_sys.stderr)


_sys.excepthook = _state
'''


# Also runs before the generated file: looks at the data of every saved figure (the model cannot see its plots).
PLOT_HOOK = '''
import sys as _sys2


def _plot_problems(fig, data):
    import re
    import numpy as np

    def values(v):
        v = np.asarray(v, dtype=float).ravel()
        return v[np.isfinite(v)]

    found = []
    for ax in fig.axes:
        labels = []
        if ax.get_label() == "<colorbar>" or ax.images or ax.tables:
            continue
        series, same = [], []
        for line in ax.lines:
            x = [str(v) for v in np.asarray(line.get_xdata(orig=True)).ravel()]
            labels.append(x)
        labels.append([t.get_text() for t in ax.get_xticklabels()] if ax.patches else [])
        drawn = [line.get_ydata() for line in ax.lines] + ([[p.get_height() for p in ax.patches if hasattr(p, "get_height")]]
                                                           if ax.patches else [])
        for y in drawn[:3]:
            try:
                if 3 <= len(y) <= 100:
                    data.append([round(float(v), 4) for v in y])
            except (TypeError, ValueError):
                pass
        for x in labels:
            when = [tuple(int(p) for p in re.split(r"[-T ]", v)[:3] if p.isdigit()) for v in x if re.match(r"\\d{4}-\\d{1,2}", v)]
            if len(when) >= 3 and any(b < a for a, b in zip(when, when[1:])):
                found.append("the time axis is not in the right order, for example " + ", ".join(x[:4]) + ": sort by date")
                break
        for line in ax.lines:
            if len(line.get_ydata()) >= 3:
                series.append([values(line.get_ydata())])
        bars = [p for p in ax.patches if hasattr(p, "get_height")]
        if len(bars) >= 3:                      # upright or lying bars: one of the two sides carries the data
            series.append([values([p.get_height() for p in bars]), values([p.get_width() for p in bars])])
        for c in ax.collections:
            xy = np.asarray(c.get_offsets(), dtype=float)
            if len(xy) >= 3:
                series.append([values(xy[:, 1]), values(xy[:, 0])])
                same.append(bool(np.allclose(xy[:, 0], xy[:, 1], equal_nan=True)))
        if not (ax.lines or ax.patches or ax.collections):
            found.append("a part of the figure shows no data")
        elif series and all(all(len(v) == 0 for v in s) for s in series):
            found.append("it shows no valid values")
        elif series and all(all(len(v) == 0 or v.min() == v.max() for v in s) for s in series):
            found.append(f"all plotted values are the same ({series[0][0][0] if len(series[0][0]) else 'none'}), "
                         "the data was probably lost before plotting")
        elif same and all(same) and not ax.lines:
            found.append("x and y are the same values")
        else:                                   # where the data lies on the x axis (0 = left edge, 1 = right edge)
            xs = [np.asarray(line.get_xydata(), dtype=float) for line in ax.lines if len(line.get_xydata()) >= 3]
            xs += [np.asarray(c.get_offsets(), dtype=float) for c in ax.collections if len(c.get_offsets()) >= 3]
            if len(bars) >= 3:
                xs.append(np.array([[p.get_x() + side * p.get_width(), p.get_y()] for p in bars for side in (0, 1)]))
            if xs:
                ax.get_xlim(), ax.get_ylim()    # matplotlib computes the limits only when they are asked for
                on_axis = (ax.transData + ax.transAxes.inverted()).transform(np.vstack(xs))[:, 0]
                on_axis = np.clip(on_axis[np.isfinite(on_axis)], 0, 1)
                share = on_axis.max() - on_axis.min() if len(on_axis) else 1
                if share < 0.1:
                    found.append(f"the data fills only {share:.1%} of the x axis, so the plot looks empty: the tick positions or axis "
                                 "limits do not fit the data (bars drawn by pandas are at the positions 0, 1, 2, ...)")
    return found


def _install():
    from matplotlib.figure import Figure
    save, used = Figure.savefig, {}

    def savefig(self, fname, *args, **kwargs):
        stem, dot, end = str(fname).rpartition(".")
        n = used[str(fname)] = used.get(str(fname), 0) + 1
        if dot and n > 1:                       # a later job used the same name: keep both plots
            fname = f"{stem}_{n}.{end}"
        try:
            data = []
            found = _plot_problems(self, data)
            print(f"@@DATA@@{str(fname).split('/')[-1]}|{data}", file=_sys2.stderr)
            for problem in found:
                print(f"@@PLOT@@{str(fname).split('/')[-1]}|{problem}", file=_sys2.stderr)
        except Exception:
            pass                                # the check must never break a plot
        return save(self, fname, *args, **kwargs)

    Figure.savefig = savefig


_install()
'''


def plot_problems(stderr, names):
    """What PLOT_HOOK found for the plots with these names, as sentences."""
    return [f"{name}: {text}" for name, text in dict.fromkeys(re.findall(r"^@@PLOT@@(.+?)\|(.+)$", stderr or "", re.M))
            if name in names]


def plotted_data(stderr, name):
    """input: stderr, plot name / output: list of the plotted series (y values)."""
    found = re.findall(rf"^@@DATA@@{re.escape(name)}\|(\[.*\])$", stderr or "", re.M)
    return json.loads(found[-1].replace("nan", "null")) if found else []


# Step 5d: the model hands over computed values, it does not write about them.
REPORT = '''def rank_correlation(x, y):
    """Spearman rank correlation of two numeric columns; rows with a missing value are left out."""
    both = pd.DataFrame({"x": np.asarray(x, dtype=float), "y": np.asarray(y, dtype=float)}).dropna()
    return float(both["x"].corr(both["y"], method="spearman"))


def report(name, value):
    """Reports a computed value: number, Series or DataFrame. Tables also get their largest and smallest entry."""
    def text(v):
        if isinstance(v, (bool, np.bool_)) or not isinstance(v, (int, float, np.number)):
            return str(v)
        return f"{v:,.0f}".replace(",", "") if abs(v) >= 1000 or float(v).is_integer() else f"{v:.4g}"

    if isinstance(value, dict):
        value = pd.Series(value)
    if isinstance(value, pd.DataFrame):
        labels = [c for c in value.columns if not pd.api.types.is_numeric_dtype(value[c]) or value[c].dtype == bool]
        if labels and isinstance(value.index, pd.RangeIndex) and value[labels[0]].is_unique:
            value = value.set_index(labels[0])  # the group names after reset_index()
        value = value.select_dtypes("number")
        if value.shape[1] > 6:
            print(f"{name}: table with {len(value)} rows and {value.shape[1]} columns, too large to report")
            return
        for col in value.columns:
            report(f"{name}, {col}" if value.shape[1] > 1 else name, value[col])
    elif isinstance(value, pd.Series):
        if not pd.api.types.is_numeric_dtype(value) or value.dropna().empty:
            return
        if value.name in DATA.columns and len(value) > 1 and value.index.isin(DATA.index).all() \\
                and (DATA.loc[value.index, value.name].to_numpy() == value.to_numpy()).mean() > 0.9:
            return                              # rows of the data as they are, nothing computed
        shown = value if len(value) <= 15 else value.head(0)
        print(f"{name} ({len(value)} entries):" + "".join(f"\\n  {text(i)}: {text(v)}" for i, v in shown.items()))
        if len({str(i).lower() for i in value.index} & {"count", "mean", "std", "min", "max", "median", "25%", "50%", "75%"}) >= 2:
            return                              # describe(): its entries are different measures, not groups to compare
        if len(value) > 2 and value.dtype != bool:
            print(f"  largest: {text(value.idxmax())} ({text(value.max())}), smallest: {text(value.idxmin())} ({text(value.min())})")
        if 2 <= len(value) <= 8 and value.min() > 0:
            ratio = value.max() / value.min()
            print(f"  the largest is {ratio:.3g} times the smallest: "
                  + ("hardly any difference" if ratio < 1.05 else "a small difference" if ratio < 1.5 else "a moderate difference" if ratio < 2 else "a large difference"))
    elif isinstance(value, (int, float, np.number, np.bool_)):
        size = abs(value)
        meaning = "" if "corr" not in name.lower() or not size <= 1 else (
            " (no relationship)" if size < 0.1 else " (weak relationship)" if size < 0.3 else
            " (moderate relationship)" if size < 0.6 else " (strong relationship)")
        print(f"{name}: {text(value)}{meaning}")


def _show_new(space, old):
    """Nothing was reported: shows the small tables and numbers this cell has computed."""
    new = [(k, v) for k, v in space.items() if not k.startswith("_") and k not in ("df", "results") and old.get(k) != id(v)]
    tables = [(k, v) for k, v in new if isinstance(v, (pd.Series, pd.DataFrame)) and 1 < len(v) <= 30]
    numbers = [(k, v) for k, v in new if isinstance(v, (int, float, np.number)) and not isinstance(v, bool)]
    for k, v in tables[-3:] + numbers[-6:]:
        report(k.replace("_", " "), v)


'''
SHOW_START = "_old = {k: id(v) for k, v in globals().items()}\n"
SHOW_NEW = "\n_show_new(dict(globals()), _old)"


def only_computed(code):
    """Removes print() / report() without a computed value: a sentence or a number the model wrote before the code ran.
    input: code / output: (code, removed statements, is anything reported?)"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code, 0, True
    lines, removed, reports = code.splitlines(), 0, False
    for st in ast.walk(tree):
        if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and getattr(st.value.func, "id", "") in ("print", "report")):
            continue
        call = st.value
        args = call.args[1:] + [k.value for k in call.keywords] if call.func.id == "report" else call.args
        if any(isinstance(n, (ast.Name, ast.Call, ast.Attribute, ast.Subscript)) for a in args for n in ast.walk(a)):
            reports = True
            continue
        before, after = lines[st.lineno - 1][:st.col_offset], lines[st.end_lineno - 1].encode()[st.end_col_offset:].decode()
        if not before.strip() and not after.strip():
            lines[st.lineno - 1:st.end_lineno] = [before + "pass  # removed: nothing computed in it"] + [""] * (st.end_lineno - st.lineno)
            removed += 1
    return "\n".join(lines), removed, reports


def typed_data(code):
    """Lists or dicts with 5+ numbers written by hand that are not a simple rising scale. input: code / output: first numbers or []"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return []
    for node in ast.walk(tree):
        if isinstance(node, (ast.List, ast.Tuple, ast.Dict)):
            parts = node.values if isinstance(node, ast.Dict) else node.elts
            v = [p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, (int, float)) and not isinstance(p.value, bool)]
            if len(v) >= 5 and v != sorted(v):
                return v[:6]
    return []


def drop_typed_prints(code, known=""):
    """Removes every print() whose text contains a typed-in number: the model claims it instead of computing it.
    known: text whose numbers are allowed (column names, the job).   output: (code, the removed numbers)"""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return code, []
    allowed, found, lines = set(re.findall(r"\d+(?:\.\d+)?", known)), [], code.splitlines()
    for st in ast.walk(tree):
        if not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Call) and getattr(st.value.func, "id", "") == "print"):
            continue
        typed = [f"{n:g}" for a in st.value.args for node in ast.walk(a)
                 if isinstance(node, ast.Constant) and isinstance(node.value, str)
                 for n in numbers_in(node.value) if f"{n:g}" not in allowed]
        if all(isinstance(a, ast.Constant) for a in st.value.args):        # "Min: 1" - no variable, so not computed
            typed += [m for a in st.value.args for m in re.findall(r"[:=]\s*([-+]?\d[\d.,]*(?:e[-+]?\d+)?)", str(a.value))]
        before, after = lines[st.lineno - 1][:st.col_offset], lines[st.end_lineno - 1].encode()[st.end_col_offset:].decode()
        if typed and not before.strip() and (not after.strip() or after.strip().startswith("#")):
            found += typed
            lines[st.lineno - 1:st.end_lineno] = [before + "pass  # removed: print with typed-in numbers"] \
                + [""] * (st.end_lineno - st.lineno)
    return "\n".join(lines), list(dict.fromkeys(found))


# ---------------------------------------------------------------- model answer -> code
def fix_indent(code):
    """input: code / output: (code, number of lines from which one stray leading space was removed)."""
    lines, n = code.splitlines(), 0
    for _ in range(len(lines)):
        try:
            ast.parse("\n".join(lines))
            break
        except IndentationError as e:
            i = (e.lineno or 0) - 1
            if not re.search("unexpected indent|unindent does not match", e.msg) or not 0 <= i < len(lines) or not re.match(r" (?! )", lines[i]):
                break
            lines[i], n = lines[i][1:], n + 1
        except (SyntaxError, ValueError):
            break
    return "\n".join(lines), n


def extract_code(answer):
    """input: model answer / output: text of the longest ```python block, or None (also for a block cut off at the end)."""
    blocks = re.findall(r"```(?:python|py)?[ \t]*\n(.*?)(?:```|\Z)", answer or "", re.S)
    return max(blocks, key=len).strip("\n") if blocks and max(blocks, key=len).strip() else None


def assemble(cells, path, typed=True, helper=""):
    """The complete script: loader + accepted cells + results line. Every cell gets a fresh copy of the data,
    so what one cell does to df cannot break the next one."""
    parts = [LOADER + RESULT_HELPER + helper + f'DATA = load_data("{path}", typed={typed})\nresults = {{}}\n']
    for title, code in cells:
        title = " ".join(title.split())[:100]
        parts.append(f"# ---- {title}\nprint('{CELL}')\ndf = DATA.copy()\nplt.close('all')\n{code}\n{CLEAN}\n")
    return "\n\n".join(parts) + EPILOGUE


# ---------------------------------------------------------------- what the run returned
def split_output(stdout):
    """input: stdout / output: (what the last cell printed, results dict)."""
    head, mark, tail = (stdout or "").rpartition(MARK)
    if not mark:
        return (stdout or "").rpartition(CELL)[2].strip(), {}
    try:
        data = json.loads(tail.strip().splitlines()[0])
    except (json.JSONDecodeError, IndexError):
        data = {}
    return head.rpartition(CELL)[2].strip(), data if isinstance(data, dict) else {}


def error_text(stderr, code):
    """The failed run in few words: exception, the failing line of the model's code, the variables at that moment."""
    stderr = (stderr or "").strip()
    plain = [l for l in stderr.splitlines() if l.strip() and not l.startswith(" ")]
    out = ["Error: " + (plain[-1][:400] if plain else stderr[:400])]
    numbers = re.findall(r'File "/code/[^"]+", line (\d+)', stderr)
    lines = code.splitlines()
    if numbers and 0 < int(numbers[-1]) <= len(lines):
        out.append("Failing line: " + lines[int(numbers[-1]) - 1].strip()[:300])
    state = re.search(r"Variables when the error happened:\n(?:  .*\n?)+", stderr)
    if state:
        head, *rows = state.group(0).strip().splitlines()
        used = [r for r in rows if len(out) > 1 and re.search(rf"\b{re.escape(r.split(':')[0].strip())}\b", out[1])]
        out.append("\n".join([head, *(used or rows)]))
    return "\n".join(out)


def _years(d):
    return {str(k)[:4]: float(v) for k, v in d.items()}


def result_problems(results, keys, n_rows):
    """Problems of the requested keys, as sentences ([] = fine). Uses the format asked for in the task and
    arithmetic between the model's own values; never the ground truth."""
    bad = []
    for k in keys:
        if k not in results:
            bad.append(f'results["{k}"] was not set')
        elif not _json_type_ok(results[k], SCHEMA[k]):
            bad.append(f'results["{k}"] has the wrong format, expected {SCHEMA[k]}, got {str(results[k])[:80]}')
        elif SCHEMA[k] == "dict" and not all(re.fullmatch(r"\d{4}-\d{2}" if k == "flares_per_month" else r"\d{4}", str(y))
                                             for y in results[k]):
            bad.append(f'results["{k}"] needs {"months like 2021-02" if k == "flares_per_month" else "years"} as keys, got {list(results[k])[:6]}')
    if bad:
        return bad
    ok = {k: results[k] for k in results if k in SCHEMA and _json_type_ok(results[k], SCHEMA[k])}
    try:
        counts, pct = _years(ok.get("flares_per_year", {})), _years(ok.get("pct_strong_per_year", {}))
    except (TypeError, ValueError):
        return ["the values of a {year: value} result must be numbers"]
    has = lambda *names: any(n in keys for n in names)      # noqa: E731 - only report what this job can fix
    if counts and has("flares_per_year") and sum(counts.values()) != n_rows:
        bad.append(f"flares_per_year adds up to {sum(counts.values()):.0f}, but the data has {n_rows} rows: "
                   "some rows were lost or counted twice, for example by a filter")
    if counts and pct and has("flares_per_year", "pct_strong_per_year") and set(counts) != set(pct):
        bad.append(f"flares_per_year has the years {sorted(counts)}, pct_strong_per_year {sorted(pct)}: "
                   "both need every year of the data, also incomplete years")
    elif counts and pct and "n_strong" in ok and has("n_strong", "pct_strong_per_year"):
        implied = sum(counts[y] * pct[y] / 100 for y in counts)
        if abs(implied - ok["n_strong"]) > 0.02 * max(ok["n_strong"], 1) + 1:
            bad.append(f"pct_strong_per_year and flares_per_year imply about {implied:.0f} strong flares, "
                       f"but n_strong is {ok['n_strong']}"
                       + (": pct_strong_per_year must be in percent (0-100), not a fraction (0-1)" if implied < 0.02 * ok["n_strong"] else ""))
    series = ok.get("flares_per_month")
    if series and any(k in keys for k in ("flares_per_month", "n_months", "busiest_month", "busiest_month_count", "flares_per_year")):
        total, top = sum(series.values()), max(series, key=series.get)
        if total != n_rows:
            bad.append(f"flares_per_month adds up to {total:.0f}, but the data has {n_rows} rows: some rows were lost or counted twice")
        elif ok.get("n_months", len(series)) != len(series):
            bad.append(f"n_months is {ok['n_months']}, but flares_per_month has {len(series)} months")
        elif ok.get("busiest_month_count", series[top]) != series[top] or series.get(ok.get("busiest_month", top)) != series[top]:
            bad.append("busiest_month or busiest_month_count does not fit flares_per_month")
        elif counts and any(sum(v for m, v in series.items() if m[:4] == y) != c for y, c in counts.items()):
            bad.append("flares_per_year does not fit the sums of flares_per_month")
    if counts and has("busiest_month", "busiest_month_count") and {"busiest_month", "busiest_month_count"} <= set(ok):
        year = ok["busiest_month"][:4]
        if ok["busiest_month_count"] > counts.get(year, 0):
            bad.append(f"busiest_month_count is larger than all flares of {year}")
    return bad
