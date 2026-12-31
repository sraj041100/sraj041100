"""Small SVG motion kit shared by the live graphics on the profile.

White ground, black ink, one red ball. Motion is worked out in Python as plain
functions of time, then baked into CSS keyframes, so it runs inside GitHub's
image sandbox and switches off for visitors who prefer reduced motion.
"""
import json
from pathlib import Path

PAPER, INK, RED = "#FFFFFF", "#000000", "#E60012"
FONT = json.loads((Path(__file__).parent / "glyphs.json").read_text())   # Archivo, SIL Open Font License


def n(v, p=1):
    s = f"{v:.{p}f}"
    s = s.rstrip("0").rstrip(".") if "." in s else s
    return "0" if s in ("-0", "") else s


def width(s, size, w="m"):
    f = FONT[w]
    return sum(f["g"][c][0] + f["k"].get(s[i:i + 2], 0) for i, c in enumerate(s)) * size / 1000


def text(s, x, y, size=22, fill=INK, w="m", anchor="start"):
    f, k, cx, out = FONT[w], size / 1000, 0, []
    x -= {"start": 0, "middle": .5, "end": 1}[anchor] * width(s, size, w)
    for i, c in enumerate(s):
        adv, d = f["g"][c]
        if d:
            out.append(f'<path transform="translate({cx} 0)" d="{d}"/>' if cx else f'<path d="{d}"/>')
        cx += adv + f["k"].get(s[i:i + 2], 0)
    return f'<g fill="{fill}" transform="translate({n(x)} {n(y)}) scale({n(k, 4)} {n(-k, 4)})">{"".join(out)}</g>'


def simplify(pts, tol):
    """Ramer-Douglas-Peucker over (t, v1, v2, ...), error measured at equal t."""
    keep, stack = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        worst, at = tol, None
        ta, tb = pts[a][0], pts[b][0]
        for i in range(a + 1, b):
            u = (pts[i][0] - ta) / (tb - ta)
            e = max(abs(p - (q + (r - q) * u)) for p, q, r in zip(pts[i][1:], pts[a][1:], pts[b][1:]))
            if e > worst:
                worst, at = e, i
        if at:
            keep.add(at)
            stack += [(a, at), (at, b)]
    return [pts[i] for i in sorted(keep)]


def bake(name, dur, fn, css, tol=.35, fps=60):
    """fn(t) -> numbers; css(*numbers) -> declaration. Returns a class called name."""
    N = round(dur * fps)
    pts = simplify([(i / N, *fn(dur * i / N)) for i in range(N + 1)], tol)
    ks = "".join(f"{n(p[0] * 100, 2)}%{{{css(*p[1:])}}}" for p in pts)
    return f"@keyframes {name}{{{ks}}}.{name}{{animation:{name} {n(dur, 2)}s linear infinite}}"


def move(x, y, sx=1, sy=1):
    return f"transform:translate({n(x)}px,{n(y)}px)" + (f" scale({n(sx, 3)},{n(sy, 3)})" if abs(sx - 1) + abs(sy - 1) > .004 else " scale(1,1)")


def svg(w, h, body, css="", title="", desc="", bg=True):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{title}">'
            f"<title>{title}</title><desc>{desc}</desc>"
            f"<style>{css}@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>"
            + (f'<rect width="{w}" height="{h}" rx="28" fill="{PAPER}"/>' if bg else "") + body + "</svg>")
