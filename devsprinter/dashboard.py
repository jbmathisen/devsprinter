"""Dashboard: the sprint board as a self-contained web page (one HTML file, no dependencies).

Two modes from one renderer:
- Static (`python dashboard.py state.json --out site/index.html`, or `board.py --html …`):
  a read-only page for GitHub Pages or a local file. It reloads itself every minute.
- Interactive (`render(data, app={...})`, used by serve.py on localhost): adds "My work",
  a Start button on every free task that is ready, and Release on your own tasks.

The page shows each task's state, plan and milestone (25/50/75/100 %), the free tasks and a
timeline of the latest events. Everything from GitHub is HTML-escaped.
"""
import argparse
import html
import json
import sys
from pathlib import Path

from board import EVENT_TEXT, event_text

LABEL = {"active": "Active", "quiet": "Quiet", "assigned": "Assigned", "stale": "Stale", "done": "Done"}
ORDER = ["active", "quiet", "assigned", "stale", "done"]
CSS = """
:root{--bg:#f7f7f5;--card:#fff;--text:#1d1d1b;--muted:#6b6b66;--line:#e4e3de;
--active:#1f8a4c;--quiet:#b7791f;--assigned:#7a7a74;--stale:#c0392b;--done:#6b4fbb;--accent:#2563eb;
--btn:#1d1d1b;--btn-text:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#151514;--card:#1f1f1d;
--text:#ecebe6;--muted:#a3a29b;--line:#33332f;--active:#4cc27f;--quiet:#e0a43a;--assigned:#a3a29b;
--stale:#ef6b5b;--done:#a58cf0;--accent:#6ea0ff;--btn:#ecebe6;--btn-text:#151514}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);
font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1040px;margin:0 auto;padding:24px 16px 48px}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:8px 16px;margin-bottom:16px}
h1{font-size:22px;margin:0}h2{font-size:15px;margin:28px 0 10px;color:var(--muted);
text-transform:uppercase;letter-spacing:.05em}
.meta{color:var(--muted);font-size:13px}a{color:var(--accent)}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 8px}
.chip{background:var(--card);border:1px solid var(--line);border-radius:999px;padding:4px 12px;font-size:13px}
.chip b{font-variant-numeric:tabular-nums}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:1px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:12px}
.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--c);
border-radius:10px;padding:12px 14px;min-width:0}
.card .top{display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--muted)}
.card .title{font-weight:600;margin:4px 0 6px;overflow-wrap:anywhere}
.pct{font-weight:600;font-variant-numeric:tabular-nums}
.bar{position:relative;height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin:6px 0}
.bar i{display:block;height:100%;background:var(--c)}
.bar b{position:absolute;top:0;bottom:0;width:2px;background:var(--card)}
.now{font-size:13px;overflow-wrap:anywhere}.now span{color:var(--muted)}
ul{margin:0;padding:0;list-style:none}
.free li,.events li{background:var(--card);border:1px solid var(--line);border-radius:8px;
padding:8px 12px;margin-bottom:6px;overflow-wrap:anywhere}
.free li{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.free .t{flex:1;min-width:180px}
.tag{font-size:12px;color:var(--muted);border:1px solid var(--line);border-radius:999px;padding:1px 8px}
.events time{color:var(--muted);font-variant-numeric:tabular-nums;margin-right:8px;font-size:13px}
.empty{color:var(--muted);font-style:italic}
button{font:inherit;font-size:13px;font-weight:600;border-radius:8px;padding:6px 14px;cursor:pointer;
border:1px solid var(--btn);background:var(--btn);color:var(--btn-text)}
button.ghost{background:transparent;color:var(--text);border-color:var(--line)}
button:disabled{opacity:.5;cursor:default}
.card .actions{margin-top:10px}
#msg{display:none;background:var(--card);border:1px solid var(--line);border-left:4px solid var(--accent);
border-radius:10px;padding:12px 14px;margin:12px 0;white-space:pre-wrap;overflow-wrap:anywhere}
#msg.err{border-left-color:var(--stale)}#msg code{display:block;margin-top:8px;font-size:13px}
footer{margin-top:32px;color:var(--muted);font-size:12px}
"""
# Interactive mode only. No inline handlers: one listener, a nonce'd script, the token from the URL.
APP_JS = """
const T = new URLSearchParams(location.search).get('t') || '';
let busy = false;
function show(j){const m=document.getElementById('msg');m.className=j.ok?'':'err';m.textContent=j.message||'';
 if(j.command){const c=document.createElement('code');c.textContent=j.command;m.appendChild(c);}
 m.style.display='block';}
document.addEventListener('click', async (ev) => {
 const b = ev.target.closest('button[data-act]'); if(!b) return;
 busy = true; b.disabled = true; const label = b.textContent;
 b.textContent = b.dataset.act === 'start' ? 'Starting…' : 'Releasing…';
 let j; try { const r = await fetch('/api/' + b.dataset.act, {method:'POST',
   headers:{'Content-Type':'application/json','X-Devsprinter-Token':T},
   body: JSON.stringify({n: Number(b.dataset.n)})}); j = await r.json(); }
 catch (e) { j = {ok:false, message:'No answer from the local Devsprinter server. Is it still running?'}; }
 show(j); b.textContent = label;
 if (j.ok) { setTimeout(() => location.reload(), 2500); } else { b.disabled = false; busy = false; }
});
setInterval(() => { if (!busy && document.getElementById('msg').style.display !== 'block') location.reload(); }, 30000);
"""


def esc(x) -> str:
    return html.escape(str(x if x is not None else ""))


def bar(pct: int) -> str:
    marks = "".join(f'<b style="left:{m}%"></b>' for m in (25, 50, 75))
    return f'<div class="bar"><i style="width:{pct}%"></i>{marks}</div>'


def card(r: dict, repo: str, action: str = "") -> str:
    pct = r.get("pct")
    if pct is None:  # older state files
        pct = round(100 * r["done"] / r["total"]) if r.get("total") else 0
    link = f"https://github.com/{repo}/issues/{r['n']}"
    has_plan = bool(r.get("total"))
    plan = f'<div class="now"><span>Plan:</span> {esc(r["plan"])}' + \
        (f' · <span class="pct">{pct} %</span>' if has_plan else "") + "</div>"
    now = f'<div class="now"><span>Now:</span> {esc(r["now"])}</div>' if r.get("now") not in (None, "–") else ""
    return (f'<article class="card" style="--c:var(--{r["state"]})">'
            f'<div class="top"><span><span class="dot" style="background:var(--{r["state"]})"></span>'
            f'{LABEL[r["state"]]} · @{esc(r["who"])}</span><span>{esc(r["when"])}</span></div>'
            f'<div class="title"><a href="{esc(link)}">#{r["n"]}</a> {esc(r["title"])}</div>'
            f'{plan}{bar(pct) if has_plan else ""}{now}{action}</article>')


def is_ready(f: dict, ready_label: str) -> bool:
    if not ready_label:
        return True
    return ready_label.lower() in (lb.lower() for lb in f.get("labels") or [])


def free_item(f: dict, repo: str, app: dict | None) -> str:
    tags = "".join(f'<span class="tag">{esc(lb)}</span>' for lb in f.get("labels") or [])
    link = f'<a href="https://github.com/{esc(repo)}/issues/{f["n"]}">#{f["n"]}</a>'
    action = ""
    if app is not None:
        if is_ready(f, app.get("ready_label", "")):
            action = f'<button data-act="start" data-n="{f["n"]}">Start</button>'
        else:
            action = f'<span class="tag" title="Add the label {esc(app.get("ready_label"))} to make it startable">not ready</span>'
    return f'<li><span class="t">{link} {esc(f["title"])}</span>{tags}{action}</li>'


def render(data: dict, app: dict | None = None) -> str:
    """The page. `app` (interactive mode): {"me": login, "ready_label": str, "nonce": str}."""
    repo = data.get("repo") or ""
    rows = sorted(data.get("rows") or [], key=lambda r: (ORDER.index(r["state"]), r.get("secs") or 0))
    free = data.get("free") or []
    events = list(reversed(data.get("events") or []))[:50]
    counts = {k: sum(r["state"] == k for r in rows) for k in ORDER}
    chips = "".join(f'<span class="chip"><span class="dot" style="background:var(--{k})"></span>'
                    f'{LABEL[k]} <b>{counts[k]}</b></span>' for k in ORDER if counts[k])
    chips += f'<span class="chip">Free <b>{len(free)}</b></span>'
    me = (app or {}).get("me", "").lower()
    mine = [r for r in rows if app is not None and r["who"].lower() == me]
    team = [r for r in rows if r not in mine]
    release = '<div class="actions"><button class="ghost" data-act="release" data-n="{n}">Release</button></div>'
    mine_html = "".join(card(r, repo, release.format(n=r["n"])) for r in mine) or \
        '<p class="empty">You have no task. Pick one under Free and press Start.</p>'
    cards = "".join(card(r, repo) for r in team) or '<p class="empty">Nobody is working on anything right now.</p>'
    free_html = "".join(free_item(f, repo, app) for f in free) or '<li class="empty">Nothing.</li>'
    ev_html = "".join(f'<li><time datetime="{esc(e["ts"])}">{esc(e["ts"][5:16].replace("T", " "))}</time>'
                      f'{esc(event_text(e))}</li>' for e in events if e.get("type") in EVENT_TEXT) \
        or '<li class="empty">No events yet. They appear after the next change.</li>'
    gen = esc((data.get("generated") or "").replace("T", " ").replace("Z", " UTC"))
    if app is None:
        refresh, script, sections = '<meta http-equiv="refresh" content="60">', "", ""
        team_title, foot = "In progress", ("the page reloads itself every minute · "
                                           "take a task with <code>/devsprinter:claim N</code>")
    else:
        refresh = ""
        script = f'<script nonce="{esc(app.get("nonce", ""))}">{APP_JS}</script>'
        sections = f'<div id="msg" role="status"></div><h2>My work (@{esc(app.get("me"))})</h2><div class="grid">{mine_html}</div>'
        team_title = "Team"
        ready = app.get("ready_label")
        foot = ("local dashboard, only reachable from this computer · Start claims the issue, "
                "creates a worktree and opens Claude Code there"
                + (f" · only issues labelled <code>{esc(ready)}</code> can be started" if ready else ""))
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
{refresh}<title>Devsprinter · {esc(repo)}</title><style>{CSS}</style></head>
<body><main>
<header><h1>Devsprinter</h1><span class="meta"><a href="https://github.com/{esc(repo)}">{esc(repo)}</a>
· updated {gen}</span></header>
<div class="chips">{chips}</div>
{sections}
<h2>{team_title}</h2><div class="grid">{cards}</div>
<h2>Free</h2><ul class="free">{free_html}</ul>
<h2>Recent events</h2><ul class="events">{ev_html}</ul>
<footer>Devsprinter · quiet after 30 min, stale after 4 h · progress is shown at 25/50/75/100 % · {foot}</footer>
</main>{script}</body></html>
"""


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("state", help="the file from board.py --state-out")
    ap.add_argument("--out", default="site/index.html")
    args = ap.parse_args()
    data = json.loads(Path(args.state).read_text(encoding="utf-8"))
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    print(f"Dashboard: {out.resolve()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
