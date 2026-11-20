"""Render writeup.md + figs/*.png into one self-contained mock submission page (mock.html)."""

import base64
import html
import re
from pathlib import Path

HERE = Path(__file__).parent
FIGS = {1: "fig1_card", 2: "fig2_funnel", 3: "fig3_carry", 4: "fig4_compare", 5: "fig5_season", 6: "fig6_repeat"}


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*([^*]+)\*", r"<em>\1</em>", t)
    return t


def figure(n: int, caption: str) -> str:
    b64 = base64.b64encode((HERE / "figs" / f"{FIGS[n]}.png").read_bytes()).decode()
    return f'<figure><img alt="Figure {n}" src="data:image/png;base64,{b64}"><figcaption>{inline(caption)}</figcaption></figure>'


def render(md: str) -> str:
    out, para, lst, tbl = [], [], None, []

    def flush() -> None:
        nonlocal para, lst, tbl
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para = []
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None
        if tbl:
            rows = [[c.strip() for c in r.strip("|").split("|")] for r in tbl if not re.match(r"^\|[-\s|]+\|$", r)]
            head = "".join(f"<th>{inline(c)}</th>" for c in rows[0])
            body = "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>")
            tbl = []

    for line in md.splitlines():
        s = line.rstrip()
        m = re.match(r"^\*\*Figure (\d)\.\*\* (.*)$", s)
        if m:
            flush()
            out.append(figure(int(m.group(1)), m.group(2)))
        elif s.startswith("|"):
            if para or lst:
                flush()
            tbl.append(s)
        elif s.startswith("### "):
            flush()
            out.append(f'<p class="subtitle">{inline(s[4:])}</p>')
        elif s.startswith("## "):
            flush()
            out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("# "):
            flush()
            out.append(f"<h1>{inline(s[2:])}</h1>")
        elif s.startswith("> "):
            flush()
            out.append(f"<blockquote>{inline(s[2:])}</blockquote>")
        elif re.match(r"^- ", s):
            if para or tbl:
                flush()
            if not lst or lst[0] != "ul":
                flush()
                lst = ("ul", [])
            lst[1].append(s[2:])
        elif re.match(r"^\d+\. ", s):
            if para or tbl:
                flush()
            if not lst or lst[0] != "ol":
                flush()
                lst = ("ol", [])
            lst[1].append(re.sub(r"^\d+\. ", "", s))
        elif not s:
            flush()
        else:
            if lst or tbl:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


CSS = """
:root{--bg:#fff;--fg:#1f2328;--muted:#59636e;--rule:#d1d9e0;--accent:#20beff;--card:#f6f8fa}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--rule:#30363d;--card:#161b22}}
:root[data-theme="dark"]{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;--rule:#30363d;--card:#161b22}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
.bar{background:#20beff;color:#fff;padding:10px 16px;font-weight:600;font-size:14px}
main{max-width:860px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:34px;line-height:1.2;margin:8px 0 4px}.subtitle{color:var(--muted);font-size:19px;margin:0 0 8px}
h2{font-size:22px;margin:36px 0 8px;padding-top:8px;border-top:1px solid var(--rule)}
figure{margin:20px 0;background:#fff;border:1px solid var(--rule);border-radius:8px;padding:8px}
figure img{width:100%;height:auto;display:block}figcaption{color:#59636e;font-size:14px;padding:8px 4px 2px}
table{border-collapse:collapse;width:100%;margin:16px 0;font-size:14.5px;display:block;overflow-x:auto}
th,td{border:1px solid var(--rule);padding:6px 10px;text-align:left;vertical-align:top}th{background:var(--card)}
blockquote{margin:16px 0;padding:10px 16px;border-left:4px solid var(--accent);background:var(--card);font-style:italic}
code{font-size:13px;background:var(--card);padding:1px 4px;border-radius:4px}
.meta{color:var(--muted);font-size:13px}
"""

body = render((HERE / "writeup.md").read_text())
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Race Your Ghost mock</title><style>{CSS}</style></head><body>
<div class="bar">Kaggle · NFL Big Data Bowl 2027 · Writeup (MOCK-UP, not submitted)</div><main>{body}</main></body></html>"""
(HERE / "mock.html").write_text(page)
print("wrote", HERE / "mock.html", round(len(page) / 1e6, 2), "MB")
