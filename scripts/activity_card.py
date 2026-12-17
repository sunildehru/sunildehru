"""Draws assets/activity-{dark,light}.svg: a year of contributions as a terminal card
matching assets/terminal-*.svg. Uses the GraphQL API when GITHUB_TOKEN is set (CI),
otherwise the public contributions page (local preview)."""
import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

USER = os.environ.get("GH_USER", "sunildehru")
OUT = Path(__file__).resolve().parent.parent / "assets"

THEMES = {
    "dark": dict(bg="#0d1117", bar="#161b22", line="#30363d", title="#8b949e", prompt="#3fb950",
                 cmd="#c9d1d9", muted="#8b949e", strong="#e6edf3",
                 dots=("#f85149", "#d29922", "#3fb950"),
                 levels=("#161b22", "#0e4429", "#006d32", "#26a641", "#39d353")),
    "light": dict(bg="#ffffff", bar="#f6f8fa", line="#d0d7de", title="#57606a", prompt="#1a7f37",
                  cmd="#24292f", muted="#57606a", strong="#0d1117",
                  dots=("#ff5f57", "#febc2e", "#28c840"),
                  levels=("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39")),
}
LEVEL = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch():
    """Returns weeks: list of lists of (date, count, level 0-4)."""
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        q = ('query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{'
             'weeks{contributionDays{date contributionCount contributionLevel}}}}}}')
        req = urllib.request.Request("https://api.github.com/graphql",
                                     data=json.dumps({"query": q, "variables": {"u": USER}}).encode(),
                                     headers={"Authorization": f"bearer {token}", "User-Agent": "activity-card"})
        data = json.load(urllib.request.urlopen(req))
        weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
        return [[(d["date"], d["contributionCount"], LEVEL[d["contributionLevel"]])
                 for d in w["contributionDays"]] for w in weeks]
    html = urllib.request.urlopen(urllib.request.Request(
        f"https://github.com/users/{USER}/contributions", headers={"User-Agent": "activity-card"})).read().decode()
    levels = {}
    ids = {}
    for m in re.finditer(r'<td[^>]*data-date="([\d-]+)"[^>]*>', html):
        tag = m[0]
        lv = re.search(r'data-level="(\d)"', tag)
        idm = re.search(r'id="([^"]+)"', tag)
        levels[m[1]] = int(lv[1]) if lv else 0
        if idm:
            ids[idm[1]] = m[1]
    counts = {d: 0 for d in levels}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        c = re.match(r"(\d+) contribution", m[2])
        if m[1] in ids and c:
            counts[ids[m[1]]] = int(c[1])
    days = sorted(levels)
    weeks, cur = [], []
    for d in days:
        if dt.date.fromisoformat(d).weekday() == 6 and cur:  # Sunday starts a week
            weeks.append(cur)
            cur = []
        cur.append((d, counts[d], levels[d]))
    weeks.append(cur)
    return weeks


def stats(days):
    total = sum(c for _, c, _ in days)
    longest = run = 0
    for _, c, _ in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    current = 0
    rest = days[:-1] if days and days[-1][1] == 0 else days  # today not over yet
    for _, c, _ in reversed(rest):
        if not c:
            break
        current += 1
    return total, longest, current


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(weeks, t):
    days = [d for w in weeks for d in w]
    total, longest, current = stats(days)
    W, H, X0 = 860, 300, 32
    cell, gap = 12, 3
    step = cell + gap
    gx = X0 + (W - 2 * X0 - (len(weeks) * step - gap)) / 2
    gy = 118
    cw = 9.4  # monospace advance at 15px

    cmd = "cat activity.log"
    s_days = lambda n: f"{n} day" + ("" if n == 1 else "s")
    stat_parts = [(f"{total:,}", " contributions in the last year   "),
                  (s_days(longest), " longest streak   "),
                  (s_days(current), " current")]
    stat_len = sum(len(a) + len(b) for a, b in stat_parts)

    t_cmd, d_cmd = 0.4, 0.05 * len(cmd)
    t_grid = t_cmd + d_cmd + 0.25
    t_stat = t_grid + len(weeks) * 0.012 + 0.3
    t_cur = t_stat + 0.6

    css = (".t{font-family:'JetBrains Mono','SFMono-Regular','Cascadia Code',Consolas,'Liberation Mono',Menlo,monospace;font-size:15px;white-space:pre}"
           ".s{font-family:'JetBrains Mono','SFMono-Regular',Consolas,Menlo,monospace;font-size:11px}"
           f".title{{font-family:'JetBrains Mono','SFMono-Regular',Consolas,Menlo,monospace;font-size:12px;fill:{t['title']}}}"
           f".c0{{animation:type0 {d_cmd:.2f}s steps({len(cmd)}) {t_cmd}s both}}"
           f"@keyframes type0{{to{{transform:translateX({len(cmd) * cw:.0f}px)}}}}"
           ".col{opacity:0;animation:show .25s ease-out both}"
           f".st{{opacity:0;animation:show .4s ease-out {t_stat:.2f}s both}}"
           f".cur{{opacity:0;animation:show 0s {t_cur:.2f}s both}}"
           ".blink{animation:blink 1.1s steps(1) infinite}"
           "@keyframes show{to{opacity:1}}@keyframes blink{50%{opacity:0}}"
           "@media (prefers-reduced-motion: reduce){*{animation-duration:0s !important;animation-delay:0s !important}}")

    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
         f'aria-label="Contribution activity: {total:,} contributions in the last year, longest streak {s_days(longest)}, current streak {s_days(current)}.">',
         f"<style>{css}</style>",
         f'<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t["bg"]}" stroke="{t["line"]}"/>',
         f'<path d="M0.5 12.5a12 12 0 0 1 12-12h{W - 25}a12 12 0 0 1 12 12v24h-{W - 1}z" fill="{t["bar"]}"/>',
         f'<line x1="0.5" y1="36.5" x2="{W - .5}" y2="36.5" stroke="{t["line"]}"/>',
         "".join(f'<circle cx="{22 + 18 * i}" cy="18.5" r="5.5" fill="{c}"/>' for i, c in enumerate(t["dots"])),
         f'<text x="{W / 2}" y="22.5" text-anchor="middle" class="title">sunil@merith: ~/activity</text>',
         f"<text x='{X0}' y='78' class='t'><tspan fill='{t['prompt']}'>~ $</tspan> <tspan fill='{t['cmd']}'>{cmd}</tspan></text>",
         f"<rect class='c0' x='{X0 + 4 * cw - 1:.1f}' y='63' width='{len(cmd) * cw + 2:.0f}' height='25' fill='{t['bg']}'/>"]

    # month labels
    last_m, last_i = None, -9
    for i, w in enumerate(weeks):
        m = dt.date.fromisoformat(w[0][0]).strftime("%b")
        if m != last_m and i - last_i >= 3 and (i > 0 or dt.date.fromisoformat(w[0][0]).day <= 7):
            o.append(f"<text x='{gx + i * step:.1f}' y='{gy - 8}' class='s' fill='{t['muted']}'>{m}</text>")
            last_i = i
        last_m = m

    # grid, revealed column by column
    for i, w in enumerate(weeks):
        cells = []
        for d, c, lv in w:
            r = (dt.date.fromisoformat(d).weekday() + 1) % 7  # Sunday = row 0
            tip = f"{c} contribution{'' if c == 1 else 's'} on {d}"
            cells.append(f'<rect x="{gx + i * step:.1f}" y="{gy + r * step}" width="{cell}" height="{cell}" rx="2.5" '
                         f'fill="{t["levels"][lv]}"><title>{tip}</title></rect>')
        o.append(f'<g class="col" style="animation-delay:{t_grid + i * 0.012:.3f}s">{"".join(cells)}</g>')

    sy = gy + 7 * step + 30
    spans = "".join(f"<tspan fill='{t['strong']}' font-weight='600'>{esc(a)}</tspan><tspan fill='{t['muted']}'>{esc(b)}</tspan>"
                    for a, b in stat_parts)
    o.append(f"<text x='{X0}' y='{sy}' class='t st'>{spans}</text>")
    o.append(f"<text x='{X0}' y='{sy + 30}' class='t cur'><tspan fill='{t['prompt']}'>~ $</tspan> "
             f"<tspan class='blink' fill='{t['cmd']}'>▌</tspan></text>")
    o.append("</svg>")
    assert stat_len * cw < W - 2 * X0, "stats line too long"
    return "\n".join(o)


if __name__ == "__main__":
    weeks = fetch()
    if sum(len(w) for w in weeks) < 300:
        sys.exit("calendar looks incomplete; not overwriting")
    for name, theme in THEMES.items():
        (OUT / f"activity-{name}.svg").write_text(render(weeks, theme), encoding="utf-8")
    print("total, longest, current:", stats([d for w in weeks for d in w]))
