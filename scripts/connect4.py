"""Playable Connect Four for the profile README.

A visitor clicks a column, GitHub opens a prefilled issue titled "drop|<1-7>",
and the workflow runs this script. The visitor is red, the bot answers in black.

    python scripts/connect4.py play "drop|4" some-user   # play a move
    python scripts/connect4.py render                    # redraw only
"""
import json
import math
import re
import sys
from pathlib import Path
from kit import *

ROOT = Path(__file__).parent.parent
STATE, PLAY, README = ROOT / "play/state.json", ROOT / "play", ROOT / "README.md"
REPO = "sraj041100/sraj041100"
COLS, ROWS = 7, 6
ORDER = [3, 2, 4, 1, 5, 0, 6]
LINES = [[(c + i * dc, r + i * dr) for i in range(4)] for c in range(COLS) for r in range(ROWS)
         for dc, dr in ((1, 0), (0, 1), (1, 1), (1, -1))
         if 0 <= c + 3 * dc < COLS and 0 <= r + 3 * dr < ROWS]


def fresh():
    return {"cols": ["" for _ in range(COLS)], "last": [], "over": None, "game": 1, "move": 0,
            "score": {"visitors": 0, "bot": 0, "draws": 0}, "players": []}


def at(cols, c, r):
    return cols[c][r] if r < len(cols[c]) else "."


def winner(cols):
    for line in LINES:
        v = {at(cols, c, r) for c, r in line}
        if v in ({"R"}, {"W"}):
            return v.pop(), line
    return None, None


def legal(cols):
    return [c for c in ORDER if len(cols[c]) < ROWS]


def drop(cols, c, who):
    return cols[:c] + [cols[c] + who] + cols[c + 1:]


def evaluate(cols):
    total = 0
    for line in LINES:
        v = [at(cols, c, r) for c, r in line]
        w, r = v.count("W"), v.count("R")
        if w and not r:
            total += (0, 1, 6, 30)[w]
        elif r and not w:
            total -= (0, 1, 6, 30)[r]
    return total


def search(cols, depth, alpha, beta, who):
    w, _ = winner(cols)
    if w:
        return (10000 + depth) * (1 if w == "W" else -1), None
    moves = legal(cols)
    if not moves:
        return 0, None
    if depth == 0:
        return evaluate(cols), None
    best = None
    for c in moves:
        v, _ = search(drop(cols, c, who), depth - 1, alpha, beta, "R" if who == "W" else "W")
        if who == "W" and v > alpha:
            alpha, best = v, c
        elif who == "R" and v < beta:
            beta, best = v, c
        if alpha >= beta:
            break
    return (alpha if who == "W" else beta), best if best is not None else moves[0]


def play(state, col, user):
    """Returns the message to post on the issue. Mutates state."""
    if state["over"]:
        state.update(cols=["" for _ in range(COLS)], last=[], over=None, game=state["game"] + 1)
    cols = state["cols"]
    if len(cols[col]) >= ROWS:
        return f"Column {col + 1} is full. Pick another one on the profile page."
    cols = drop(cols, col, "R")
    state["last"], state["move"] = [col], state["move"] + 1
    state["players"] = ([user] + [p for p in state["players"] if p != user])[:5]
    msg = None
    if winner(cols)[0]:
        state["over"], msg = "R", f"Four in a row. You beat the bot, @{user}!"
        state["score"]["visitors"] += 1
    elif legal(cols):
        _, reply = search(cols, 5, -10**9, 10**9, "W")
        cols = drop(cols, reply, "W")
        state["last"].append(reply)
        msg = f"You dropped red in column {col + 1}. The bot answered in column {reply + 1}. Your turn again."
        if winner(cols)[0]:
            state["over"], msg = "W", f"The bot answered in column {reply + 1} and made four in a row. Drop again to start a rematch."
            state["score"]["bot"] += 1
    if not state["over"] and not legal(cols):
        state["over"], msg = "D", "The board is full. It's a draw. Drop again to start a new game."
        state["score"]["draws"] += 1
    state["cols"] = cols
    return msg


# ---------- drawing: one SVG per column, so the board itself is clickable ----------
CELL, HEAD, FOOT = 120, 92, 16


def fall(t, h):
    """Height above the resting place, t seconds after letting go: a drop, then two bounces."""
    g = 5200
    T = (2 * h / g) ** .5
    if t < T:
        return h - g * t * t / 2
    t -= T
    for k in (.30, .13):
        v = k * (2 * g * h) ** .5
        if t < 2 * v / g:
            return v * t - g * t * t / 2
        t -= 2 * v / g
    return 0


def column_svg(state, c):
    cols, last = state["cols"], state["last"]
    height = HEAD + ROWS * CELL + FOOT
    win = winner(cols)[1] or []
    css, b = [], []
    css.append(bake("ar", 1.6, lambda t: (4 - 4 * math.cos(2 * math.pi * t / 1.6),), lambda v: f"transform:translateY({n(v)}px)"))
    b.append(text(str(c + 1), 60, 48, 30, INK, "b", "middle"))
    b.append(f'<path class="ar" d="M50 62l10 9l10-9" fill="none" stroke="{RED}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    # which discs landed this turn: visitor first, then the bot's reply
    landed = {}
    if last:
        landed[(last[0], len(cols[last[0]]) - (2 if last == [last[0]] * 2 else 1))] = .3
    if len(last) == 2:
        landed[(last[1], len(cols[last[1]]) - 1)] = 1.15
    for r in range(ROWS):
        y = HEAD + (ROWS - 1 - r) * CELL + CELL / 2
        v = at(cols, c, r)
        b.append(f'<circle cx="60" cy="{n(y)}" r="46" fill="{PAPER}" stroke="{INK}" stroke-width="3"/>')
        if v == ".":
            continue
        disc = f'<circle cx="60" cy="{n(y)}" r="47.5" fill="{RED if v == "R" else INK}"/><circle cx="60" cy="{n(y)}" r="33" fill="none" stroke="{PAPER}" stroke-width="3"/>'
        if (c, r) in win:
            css.append(bake(f"w{r}", 1.4, lambda t: (100 + 5 * math.sin(2 * math.pi * (t / 1.4 - c * .08 - r * .08)),), lambda v: f"transform:scale({n(v / 100, 3)})")
                       + f".w{r}{{transform-origin:60px {n(y)}px}}")
            disc = f'<g class="w{r}">{disc}</g>'
        if (c, r) in landed:
            start, drop_h = landed[(c, r)], y + 60
            one = bake(f"d{r}", 1.2, lambda t: (-fall(t, drop_h),), lambda v: f"transform:translateY({n(v)}px)")
            css.append(one.replace("1.2s linear infinite", f"1.2s linear {start}s both"))
            disc = f'<g class="d{r}">{disc}</g>'
        b.append(disc)
    # every strip draws the whole frame and shows its own slice of it
    b.append(f'<rect x="{2 - c * 120}" y="2" width="836" height="{height - 4}" rx="28" fill="none" stroke="{INK}" stroke-width="4"/>')
    ground = f'<rect x="{2 - c * 120}" y="2" width="836" height="{height - 4}" rx="28" fill="{PAPER}"/>'
    return svg(120, height, ground + "".join(b), "".join(css), f"Drop a red disc in column {c + 1}", f"{len(cols[c])} of {ROWS} filled", bg=False)


def render(state):
    for old in PLAY.glob("col-*.svg"):
        old.unlink()
    tag = f"g{state['game']}m{state['move']}"   # new name each move, so no image cache can show an old board
    links = []
    for c in range(COLS):
        name = f"col-{c + 1}-{tag}.svg"
        (PLAY / name).write_text(column_svg(state, c), encoding="utf-8")
        url = f"https://github.com/{REPO}/issues/new?title=drop%7C{c + 1}&amp;body=Press+the+green+Create+button.+The+bot+replies+in+about+a+minute."
        links.append(f'<a href="{url}"><img src="play/{name}" width="10%" alt="Drop in column {c + 1}"></a>')
    s = state["score"]
    turn = {None: "Red to move. That's you.", "R": "Red wins. Drop a disc to start the next game.",
            "W": "The bot wins. Drop a disc for a rematch.", "D": "A draw. Drop a disc to start the next game."}[state["over"]]
    who = ", ".join(f"<b>{p}</b>" for p in state["players"]) or "nobody yet, so you could be first"
    block = (f'<p align="center"><b>{turn}</b></p>\n<p align="center">{"".join(links)}</p>\n'
             f'<p align="center">Visitors {s["visitors"]} · Bot {s["bot"]} · Draws {s["draws"]}<br>Last players: {who}</p>')
    t = README.read_text(encoding="utf-8")
    t, found = re.subn(r"<!-- game:start -->.*?<!-- game:end -->", lambda m: f"<!-- game:start -->\n{block}\n<!-- game:end -->", t, flags=re.S)
    if found != 1:
        sys.exit("README.md needs exactly one game:start / game:end block")
    README.write_text(t, encoding="utf-8")
    STATE.write_text(json.dumps(state, indent=1), encoding="utf-8")


def main():
    PLAY.mkdir(exist_ok=True)
    state = json.loads(STATE.read_text()) if STATE.exists() else fresh()
    if sys.argv[1] == "render":
        return render(state)
    m = re.fullmatch(r"drop\|([1-7])", sys.argv[2].strip())
    user = sys.argv[3]
    if not m or not re.fullmatch(r"[A-Za-z0-9-]{1,39}(\[bot\])?", user):
        print("That isn't a move I know. Click a column on the profile page to play.")
        return
    print(play(state, int(m[1]) - 1, user))
    render(state)


if __name__ == "__main__":
    main()
