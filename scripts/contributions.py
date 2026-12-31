"""Draws two live graphics: the last year of contributions, and the languages
used across public repositories.

Needs GITHUB_TOKEN (the workflow supplies it). With --empty it draws the
waiting screen that ships with the repo until the first run.
"""
import json
import math
import os
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from kit import *

USER = "sraj041100"
ASSETS = Path(__file__).parent.parent / "assets"
QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{contributionCount}}}}
repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){nodes{name languages(first:20){nodes{name}}}}}}"""
SKIP = {"ASP.NET", "Batchfile", "Shell", "PowerShell", "Dockerfile"}


def fetch():
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
                                 {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "User-Agent": USER})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    if data.get("errors"):
        sys.exit(str(data["errors"]))
    user = data["data"]["user"]
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in cal["weeks"]]
    # count repositories, not bytes: bundled libraries would swamp a byte count
    langs = Counter({"TSQL": "SQL"}.get(l["name"], l["name"]) for repo in user["repositories"]["nodes"] if repo["name"].lower() != USER
                    for l in repo["languages"]["nodes"] if l["name"] not in SKIP)
    return weeks, cal["totalContributions"], langs.most_common(6)


def draw(weeks, total):
    """weeks = contributions per week, oldest first"""
    w, h, base, x0, step, bar, r = 840, 300, 262, 31, 14.8, 9, 11
    weeks = weeks[-53:]
    top = max(max(weeks), 1)
    tall = [6 + 132 * math.sqrt(v / top) for v in weeks]
    xs = [x0 + i * step for i in range(len(weeks))]
    # the ball lands on every third week, or a busier neighbour
    stops, i = [], 1
    while i < len(weeks) - 1:
        best = max((i - 1, i, i + 1), key=lambda k: (tall[k], -abs(k - i)))
        if not stops or best > stops[-1]:
            stops.append(best)
        i += 3
    t, hits = .5, []
    for a, k in enumerate(stops):
        hits.append((t, k))
        if a + 1 < len(stops):
            t += .34 + abs(tall[stops[a + 1]] - tall[k]) / 900
    dur = t + 1.5

    def dip(s):
        return 0 if s < 0 else math.sin(min(s / .07, 1) * math.pi / 2) * math.exp(-7 * max(s - .07, 0)) * math.cos(17 * max(s - .07, 0))

    def ball(s):
        if s < hits[0][0]:
            u, k = s / hits[0][0], hits[0][1]
            return -30 + (xs[k] + 30) * u, 90 + (base - tall[k] - r - 90) * u * u
        for (ta, a), (tb, b) in zip(hits, hits[1:]):
            if s < tb:
                u = (s - ta) / (tb - ta)
                ya, yb = base - tall[a] - r, base - tall[b] - r
                lift = 24 + abs(ya - yb) * .55
                return xs[a] + (xs[b] - xs[a]) * u, ya + (yb - ya) * u - 4 * lift * u * (1 - u)
        u, k = min((s - hits[-1][0]) / .6, 1), hits[-1][1]
        return xs[k] + (w + 40 - xs[k]) * u, base - tall[k] - r - 150 * u * (1 - u)

    css, b = [], []
    b.append(text("The last 12 months", 24, 50, 30, INK, "b"))
    b.append(text(f"{total:,} contributions" if total is not None else "Counting contributions", w - 24, 50, 22, INK, "m", "end"))
    when = {k: s for s, k in hits}
    for i, (x, v) in enumerate(zip(xs, tall)):
        body = f'<rect x="{n(x - bar / 2)}" y="{n(base - v)}" width="{bar}" height="{n(v + 12)}" rx="{bar / 2}" fill="{INK}"/>'
        if i in when:
            s0, deep = when[i], min(14, v * .35 + 2)
            css.append(bake(f"b{i}", dur, lambda s: (deep * dip(s - s0),), lambda q: f"transform:translateY({n(q)}px)"))
            css.append(bake(f"c{i}", dur, lambda s: (100 * min(max((s - s0) / .06, 0), 1) * min(max((s0 + 1.1 - s) / .35, 0), 1),), lambda q: f"opacity:{n(q / 100, 2)}", tol=2))
            body = f'<g class="b{i}">{body}<g class="c{i}" opacity="0">{body.replace(INK, RED)}</g></g>'
        b.append(body)
    b.append(f'<rect x="20" y="{base}" width="{w - 40}" height="28" fill="{PAPER}"/><path d="M24 {base}h{w - 48}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>')
    css.append(bake("ball", dur, ball, lambda x, y: move(x, y)))
    b.append(f'<g class="ball" transform="translate({w - 40} 100)"><circle r="{r}" fill="{RED}"/></g>')
    label = f"{total} contributions in the last 12 months" if total is not None else "Contributions, waiting for the first count"
    return svg(w, h, "".join(b), "".join(css), label, "One bar per week. A red ball bounces along the bars, and each one springs under it.")


def draw_languages(langs):
    """langs = [(name, number of repositories)], most used first; None before the first count"""
    w, x0, x1 = 840, 220, 730
    rows = langs or [("Counting", 0)]
    h = 96 + len(rows) * 40 + 16
    top, dur, css = max(max(v for _, v in rows), 1), 7, []
    b = [f'<rect x="2" y="2" width="{w - 4}" height="{h - 4}" rx="26" fill="{PAPER}" stroke="{INK}" stroke-width="3"/>',
         text("Languages I use most", 34, 54, 30, INK, "b"), text("by number of repos", w - 34, 54, 20, INK, "m", "end")]

    def ease(u):
        u = min(max(u, 0), 1)
        return u * u * u * (u * (6 * u - 15) + 10)

    for i, (name, count) in enumerate(rows):
        y, full = 96 + i * 40, (x1 - x0) * count / top
        grow = lambda t: ease((t - .2 - i * .14) / 1.1) * (1 - ease((t - 6.2) / .6))
        colour = RED if i % 2 == 0 else INK
        b.append(text(name, 34, y + 7, 21, INK, "b"))
        if not count:
            continue
        css.append(bake(f"l{i}", dur, lambda t: (full * (1 - grow(t)),), lambda v: f"stroke-dashoffset:{n(v)}"))
        css.append(bake(f"o{i}", dur, lambda t: (x0 + full * grow(t),), lambda v: f"transform:translateX({n(v)}px)"))
        b.append(f'<path class="l{i}" d="M{x0} {y}h{n(full)}" stroke="{colour}" stroke-width="12" stroke-linecap="round" stroke-dasharray="{n(full)} {n(full + 20)}"/>')
        b.append(f'<g class="o{i}" transform="translate({n(x0 + full)} 0)"><circle cy="{y}" r="11" fill="{colour}"/>{text(str(count), 24, y + 7, 20, INK, "b")}</g>')
    label = "Languages by number of repositories: " + ", ".join(f"{a} {c}" for a, c in rows) if langs else "Languages, waiting for the first count"
    return svg(w, h, "".join(b), "".join(css), label, "Bars slide out from the left, each led by a ball.", bg=False)


if __name__ == "__main__":
    weeks, total, langs = ([0] * 53, None, None) if "--empty" in sys.argv else fetch()
    (ASSETS / "contributions.svg").write_text(draw(weeks, total), encoding="utf-8")
    (ASSETS / "languages.svg").write_text(draw_languages(langs), encoding="utf-8")
