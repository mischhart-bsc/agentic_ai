"""Step 5c: the finished report as one HTML file. The texts come from the reporter agent, the layout from this code
(a small model that also writes HTML would only add another way to fail). Plots are embedded, so the file can be sent."""
import base64
import re
from html import escape
from pathlib import Path

CSS = """
body{font:16px/1.6 -apple-system,"Segoe UI",Roboto,sans-serif;color:#1f2328;background:#fff;max-width:820px;margin:40px auto;padding:0 20px}
h1{font-size:30px;line-height:1.25;margin:0 0 4px}h2{font-size:21px;margin:40px 0 8px}
.meta,figcaption,footer{color:#59636e;font-size:14px}
table{border-collapse:collapse;margin:12px 0;font-variant-numeric:tabular-nums}
th,td{text-align:left;padding:6px 18px 6px 0;border-bottom:1px solid #d1d9e0}td.n,th.n{text-align:right}
figure{margin:16px 0}img{max-width:100%;border:1px solid #d1d9e0}
.warn{border-left:3px solid #bf8700;padding-left:12px;color:#7d4e00}
footer{margin-top:48px;border-top:1px solid #d1d9e0;padding-top:12px}
@media print{body{margin:0;max-width:none}figure,table{break-inside:avoid}}
"""


def _number(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, int) or isinstance(v, float) and v.is_integer():
        return f"{int(v):,}"
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def _table(head, rows):
    cells = lambda tag, row: "".join(f'<{tag}{" class=n" if i else ""}>{escape(str(c))}</{tag}>' for i, c in enumerate(row))  # noqa: E731
    return ("<table><tr>" + cells("th", head) + "</tr>" + "".join(f"<tr>{cells('td', r)}</tr>" for r in rows) + "</table>")


def result_tables(results):
    """input: results dict / output: one table of single values, one with a column per {year: value} result."""
    label = lambda k: re.sub(r"^n ", "number of ", k.replace("_", " ")).replace("pct", "%")      # noqa: E731
    single = [(label(k), _number(v)) for k, v in results.items() if not isinstance(v, dict)]
    groups = {k: {str(x): y for x, y in v.items()} for k, v in results.items() if isinstance(v, dict)}
    out = _table(("Result", "Value"), single) if single else ""
    if groups:
        years = sorted({y for v in groups.values() for y in v})
        out += _table(["Year", *map(label, groups)],
                      [[y, *(_number(v[y]) if y in v else "–" for v in groups.values())] for y in years])
    return out


def _figures(plots):
    out = []
    for p in map(Path, plots):
        if p.is_file():
            data = base64.b64encode(p.read_bytes()).decode()
            out.append(f'<figure><img alt="{escape(p.stem)}" src="data:image/png;base64,{data}"></figure>')
    return "".join(out)


def build(title, meta, overview, summary, results, sections, notes, footer):
    """overview: [(name, value)]; sections: [{"title", "text", "plots", "warning"}]; notes: [sentence]. Returns the HTML text."""
    part = lambda head, body: f"<h2>{escape(head)}</h2>{body}" if body else ""      # noqa: E731
    text = lambda t: "".join(f"<p>{escape(p.strip())}</p>" for p in (t or "").split("\n") if p.strip())     # noqa: E731
    body = [part("Summary", text(summary)), part("The data", _table(("Property", "Value"), overview)),
            part("Results", result_tables(results) if results else "")]
    body += [part(s["title"], (f'<p class="warn">Check failed: {escape(s["warning"])}</p>' if s.get("warning") else "") + text(s.get("text")) + (_table(*s["table"]) if s.get("table") else "") + _figures(s["plots"])) for s in sections]
    body.append(part("Limits of this report", "<ul>" + "".join(f"<li>{escape(n)}</li>" for n in notes) + "</ul>" if notes else ""))
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f"<title>{escape(title)}</title><style>{CSS}</style></head><body><h1>{escape(title)}</h1>"
            f'<div class="meta">{escape(meta)}</div>{"".join(body)}<footer>{escape(footer)}</footer></body></html>')
