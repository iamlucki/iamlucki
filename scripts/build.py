#!/usr/bin/env python3
"""Draws the two blueprint sheets shown on the profile README.

  assets/blueprint.svg  the stack as an exploded diagram, content from profile.json
  assets/stats.svg      live numbers from the GitHub GraphQL API

Standard library only, so the workflow needs no install step.

  python scripts/build.py            # uses $GH_TOKEN; without one, stats show "pending"
  python scripts/build.py --sample   # fake data, for previewing the layout locally
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
ASSETS = ROOT / "assets"

W = 840            # viewBox width
PAD = 28           # inner margin
FS = 13            # base font size
CH = 7.8           # width of one character cell at the base size

PAPER, LINE, SOFT, MARK = "#0f4c81", "#dbe9f6", "#a9c3dc", "#ffd166"
FONT = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

STYLE = f"""
text{{font-family:{FONT};font-size:{FS}px;fill:{LINE};white-space:pre}}
.s{{fill:{SOFT}}}.y{{fill:{MARK}}}.b{{font-weight:600}}
.ln{{fill:none;stroke:{LINE};stroke-width:1.5}}
.o{{opacity:0;animation:show .35s ease-out forwards}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw .7s ease-out forwards}}
.grow{{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(0);animation:grow .4s ease-out forwards}}
.pull{{animation:pull .5s cubic-bezier(.3,.7,.2,1) forwards}}
.fill{{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(.06)}}
@keyframes show{{to{{opacity:1}}}}
@keyframes hide{{to{{opacity:0}}}}
@keyframes draw{{to{{stroke-dashoffset:0}}}}
@keyframes grow{{to{{transform:scaleX(1)}}}}
@keyframes pull{{to{{transform:translateX(40px)}}}}
@keyframes brew{{to{{transform:scaleX(1)}}}}
@media (prefers-reduced-motion:reduce){{
*{{animation:none!important}}
.o{{opacity:1}}.draw{{stroke-dashoffset:0}}.grow,.fill{{transform:none}}
.pull{{transform:translateX(40px)}}.pre{{display:none}}
}}
"""


def text(x, y, s, cls="", size=FS):
    """A run of text pinned to a fixed character width, so columns line up
    whatever monospace font the viewer ends up with."""
    lead = len(s) - len(s.lstrip(" "))
    s = s.strip(" ")
    if not s:
        return ""
    ch = CH * size / FS
    c = f' class="{cls}"' if cls else ""
    fs = f' style="font-size:{size}px"' if size != FS else ""
    return f'<text x="{x + lead * ch:.1f}" y="{y}"{c}{fs} textLength="{len(s) * ch:.1f}">{escape(s)}</text>'


def at(delay):
    return f'style="animation-delay:{delay:.2f}s"'


def sheet(body, height, label):
    """Blue paper, a drafting grid and the border every drawing sheet has."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" aria-label="{escape(label, {'"': '&quot;'})}">
<style>{STYLE}</style>
<defs><pattern id="g" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="{LINE}" stroke-opacity=".13"/></pattern></defs>
<rect width="{W}" height="{height}" rx="6" fill="{PAPER}"/>
<rect width="{W}" height="{height}" rx="6" fill="url(#g)"/>
<rect x="8" y="8" width="{W - 16}" height="{height - 16}" class="ln" stroke-width="2"/>
{body}
</svg>
"""


def title_block(x, y, w, rows, key_w=78, row_h=28):
    """rows: (key, svg for the value cell). The value svg is drawn at (0, 0) = the cell's text origin."""
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{row_h * len(rows)}" fill="{PAPER}" class="ln" style="fill:{PAPER}"/>',
           f'<path d="M{x + key_w} {y}v{row_h * len(rows)}" class="ln"/>']
    for i, (key, value) in enumerate(rows):
        ty = y + i * row_h
        if i:
            out.append(f'<path d="M{x} {ty}h{w}" class="ln"/>')
        out.append(text(x + 10, ty + 18, key, "s"))
        out.append(f'<g transform="translate({x + key_w + 10} {ty + 18})">{value}</g>')
    return "".join(out)


# ---- blueprint.svg ---------------------------------------------------------
# "lucki" as single-stroke technical lettering: x offset, pen path (baseline at y=0).
LETTERS = [
    (0, "M0-80V-8q0 8 8 8"),
    (26, "M0-44V-16a16 16 0 0 0 16 16h4a16 16 0 0 0 16-16V-44M36-44V0"),
    (84, "M36-36A20 22 0 1 0 36-8"),
    (140, "M0-80V0M30-44L2-18M12-27L32 0"),
    (192, "M0-44V0"),
]


def build_blueprint():
    parts = []
    layers = CFG["layers"]

    # title, drawn stroke by stroke
    tx, ty, scale = 40, 150, 1.45
    pen = f'fill="none" stroke="{LINE}" stroke-width="{5 / scale:.2f}" stroke-linecap="round" stroke-linejoin="round" pathLength="1"'
    letters = "".join(f'<path class="draw" {at(0.2 + i * 0.2)} transform="translate({x} 0)" d="{d}" {pen}/>'
                      for i, (x, d) in enumerate(LETTERS))
    dot = f'<circle class="o" {at(1.3)} cx="192" cy="-62" r="4" fill="{LINE}"/>'
    parts.append(f'<g transform="translate({tx} {ty}) scale({scale})">{letters}{dot}</g>')
    parts.append(f'<g class="o" {at(1.4)}>{text(tx, ty + 36, CFG["tagline"], "", 15)}</g>')

    # title block with the caffeine gauge
    brew_at, brew_for = 2.0, 4.0
    done = brew_at + brew_for
    gauge = (f'<rect x="{9 * CH:.1f}" y="-10" width="70" height="11" rx="2" fill="{PAPER}" stroke="{LINE}"/>'
             f'<rect class="fill" x="{9 * CH:.1f}" y="-10" width="70" height="11" rx="2" fill="{MARK}" '
             f'style="animation:brew {brew_for}s cubic-bezier(.45,.05,.3,1) {brew_at}s forwards"/>'
             f'<g class="pre" style="animation:hide .25s linear {done}s forwards">{text(9 * CH + 80, 0, "warming up", "s")}</g>'
             f'<g class="o" {at(done)}>{text(9 * CH + 80, 0, "running", "y")}</g>')
    block = title_block(W - PAD - 316, PAD + 6, 316, [
        ("drawing", text(0, 0, f'{CFG["name"]}, full stack')),
        ("scale", text(0, 0, "1 : 1")),
        ("power", text(0, 0, "caffeine") + gauge),
        ("live at", text(0, 0, CFG["site"], "y")),
    ])
    parts.append(f'<g class="o" {at(1.5)}>{block}</g>')

    # the exploded stack: isometric plates, bottom one first so upper plates overlap it
    cx, a, b, step, top = 215, 150, 80, 54, 310
    n = len(layers)
    bottom = top + (n - 1) * step
    stack_done = 1.8 + n * 0.25
    for i in range(n - 1, -1, -1):
        cy = top + i * step
        d = f"M{cx} {cy - b}L{cx + a} {cy}L{cx} {cy + b}L{cx - a} {cy}Z"
        delay = 1.8 + (n - 1 - i) * 0.25
        first = i == 0
        stroke = MARK if first else LINE
        fill_op = 0.22 if first else max(0.05, 0.16 - i * 0.025)
        plate = (f'<path class="o" {at(delay + 0.25)} d="{d}" fill="{stroke}" fill-opacity="{fill_op:.3f}"/>'
                 f'<path class="draw" {at(delay)} d="{d}" fill="none" stroke="{stroke}" stroke-width="1.6" stroke-linejoin="round" pathLength="1"/>')
        parts.append(f'<g class="pull" {at(stack_done)}>{plate}</g>' if first else plate)

    # dimension line: the whole thing is "full stack"
    dx, y0, y1 = 38, top - b, bottom + b
    mid = (y0 + y1) / 2
    parts.append(f'<g class="o" {at(1.7)}><path class="ln" d="M{dx - 8} {y0}h16M{dx - 8} {y1}h16M{dx} {y0}V{mid - 48}M{dx} {mid + 48}V{y1}"/>'
                 f'<text x="{dx}" y="{mid}" text-anchor="middle" dominant-baseline="middle" transform="rotate(-90 {dx} {mid})">full stack</text></g>')

    # leader lines and notes, one per layer
    note_x = 470
    for i, (name, tools) in enumerate(layers):
        cy = top + i * step
        first = i == 0
        x_from = cx + a + (48 if first else 8)
        delay = stack_done + 0.5 + i * 0.14
        color = MARK if first else LINE
        parts.append(f'<path class="grow" {at(delay)} d="M{x_from} {cy}H{note_x - 12}" stroke="{color}" stroke-width="1.5"/>'
                     f'<circle class="o" {at(delay + 0.3)} cx="{note_x - 12}" cy="{cy}" r="3" fill="{color}"/>')
        letter = "ABCDEFGH"[i]
        parts.append(f'<g class="o" {at(delay + 0.3)}>{text(note_x, cy - 2, f"{letter}. {name}", "y b" if first else "b", 15)}'
                     f'{text(note_x, cy + 17, tools, "s")}</g>')

    height = bottom + b + 44
    parts.append(f'<g class="o" {at(stack_done + 1.6)}>{text(note_x, height - 30, "note: the layers pull apart on the site", "y")}</g>')

    label = (f"Blueprint of {CFG['name']}, full-stack developer, as an exploded stack of layers. "
             + " ".join(f"{'ABCDEFGH'[i]}, {name}: {tools}." for i, (name, tools) in enumerate(layers))
             + " Power: caffeine, takes about 30 minutes to warm up.")
    return sheet("\n".join(parts), height, label)


# ---- data ------------------------------------------------------------------
QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name description stargazerCount pushedAt
        primaryLanguage { name }
      }
    }
    # Everything the token can see: public only with the default workflow token,
    # private too with PROFILE_TOKEN. Used for language totals only, never for names.
    code: repositories(first: 100, ownerAffiliations: OWNER, isFork: false,
                       orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes {
        name
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionLevel } }
      }
    }
  }
}
"""

LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": CFG["login"]}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-readme-build"})
    with urllib.request.urlopen(req, timeout=30) as res:
        payload = json.load(res)
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub API error: {json.dumps(payload.get('errors') or payload)[:500]}")
    u = payload["data"]["user"]
    repos = u["repositories"]["nodes"]

    langs = {}
    for r in u["code"]["nodes"]:
        if r["name"].lower() == CFG["login"].lower():
            continue  # this repo's own build script shouldn't count as "my languages"
        for e in r["languages"]["edges"]:
            name = e["node"]["name"]
            size, _ = langs.get(name, (0, None))
            langs[name] = (size + e["size"], e["node"]["color"])

    cal = u["contributionsCollection"]["contributionCalendar"]
    return {
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": u["followers"]["totalCount"],
        "contributions": cal["totalContributions"],
        "weeks": [[(d["date"], LEVELS.get(d["contributionLevel"], 0)) for d in w["contributionDays"]]
                  for w in cal["weeks"]],
        "languages": sorted(((n, s) for n, (s, _) in langs.items()), key=lambda x: -x[1]),
        "recent": [{"name": r["name"], "desc": r["description"] or "",
                    "lang": (r["primaryLanguage"] or {}).get("name") or "mixed", "pushed": r["pushedAt"][:10]}
                   for r in repos if r["name"].lower() != CFG["login"].lower()],
    }


def sample():
    rnd = random.Random(7)
    today = dt.date.today()
    start = today - dt.timedelta(days=today.weekday() + 1 + 52 * 7)
    weeks, day = [], start
    while day <= today:
        week = []
        for _ in range(7):
            if day > today:
                break
            busy = rnd.random() < (0.25 if day.weekday() >= 5 else 0.7)
            week.append((day.isoformat(), rnd.choice([1, 1, 2, 2, 3, 4]) if busy else 0))
            day += dt.timedelta(days=1)
        weeks.append(week)
    ago = lambda n: (today - dt.timedelta(days=n)).isoformat()
    return {
        "repos": 23, "stars": 41, "followers": 18, "contributions": 1204, "weeks": weeks,
        "languages": [("C#", 420), ("TypeScript", 310), ("Dart", 260), ("PHP", 120), ("JavaScript", 80), ("SCSS", 40), ("HTML", 30)],
        "recent": [
            {"name": "sample-mobile-app", "desc": "Sample row: a Flutter app", "lang": "Dart", "pushed": ago(0)},
            {"name": "sample-api", "desc": "Sample row: a .NET minimal API with clean architecture", "lang": "C#", "pushed": ago(4)},
            {"name": "sample-web", "desc": "Sample row: a Next.js frontend", "lang": "TypeScript", "pushed": ago(40)},
            {"name": "sample-tools", "desc": "", "lang": "mixed", "pushed": ago(500)},
        ],
    }


# ---- stats.svg -------------------------------------------------------------
HEAT = [(LINE, 0.08), (LINE, 0.3), (LINE, 0.55), (LINE, 0.85), (MARK, 1)]
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def age(iso):
    days = (dt.date.today() - dt.date.fromisoformat(iso)).days
    if days <= 0:
        return "today"
    if days < 14:
        return f"{days}d ago"
    if days < 70:
        return f"{days // 7}w ago"
    if days < 730:
        return f"{days // 30}mo ago"
    return f"{days // 365}y ago"


def clip(s, n):
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"


def build_stats(data):
    parts, y = [], PAD + 30
    inner = W - 2 * PAD

    def heading(title, note=""):
        nonlocal y
        parts.append(text(PAD, y, title, "b", 18))
        if note:
            parts.append(text(PAD + (len(title) + 2) * CH * 18 / FS, y, note, "s"))
        y += 20

    if data is None:
        heading("activity survey")
        parts.append(text(PAD, y + 10, "waiting for the first workflow run…", "y"))
        parts.append(text(PAD, y + 32, "note: push this repo, or run the 'profile' workflow from the Actions tab", "s"))
        return sheet("\n".join(parts), y + 60, "GitHub stats: waiting for the first workflow run")

    # figures, boxed like a title block
    heading("activity survey", f"github.com/{CFG['login']}")
    figures = [("repos", data["repos"]), ("stars", data["stars"]), ("followers", data["followers"]),
               ("contributions / year", data["contributions"])]
    cell_w, cell_h = inner / len(figures), 58
    parts.append(f'<rect x="{PAD}" y="{y}" width="{inner}" height="{cell_h}" class="ln" style="fill:{PAPER}"/>')
    for i, (label, value) in enumerate(figures):
        x = PAD + i * cell_w
        if i:
            parts.append(f'<path class="ln" d="M{x:.1f} {y}v{cell_h}"/>')
        parts.append(text(x + 12, y + 20, label, "s") + text(x + 12, y + 45, f"{value:,}", "y b", 20))
    y += cell_h + 44

    # contribution heatmap; the busiest days get the yellow pencil
    heading("commits", "one square a day, last 12 months")
    cell, pitch = 11, 14
    weeks = data["weeks"][-53:]
    gx, gy = PAD, y + 10
    last_month, last_col = None, -9
    for i, week in enumerate(weeks):
        if not week:
            continue
        month = int(week[0][0][5:7])
        if month != last_month and i - last_col >= 3 and i <= len(weeks) - 2:
            if last_month is not None or int(week[0][0][8:10]) <= 7:
                parts.append(f'<text x="{gx + i * pitch}" y="{gy}" class="s" style="font-size:11px">{MONTHS[month - 1]}</text>')
                last_col = i
        last_month = month
        first_weekday = (dt.date.fromisoformat(week[0][0]).weekday() + 1) % 7  # Sunday = row 0
        cells = "".join(
            f'<rect x="{gx + i * pitch}" y="{gy + 8 + (first_weekday + j) * pitch}" width="{cell}" height="{cell}" '
            f'fill="{HEAT[lvl][0]}" fill-opacity="{HEAT[lvl][1]}"/>'
            for j, (_, lvl) in enumerate(week))
        parts.append(f'<g class="o" {at(i * 0.018)}>{cells}</g>')
    y = gy + 8 + 7 * pitch + 46

    # languages
    hidden = {h.lower() for h in CFG.get("hide_languages", [])}
    langs = [l for l in data["languages"] if l[0].lower() not in hidden]
    total = sum(s for _, s in langs)
    if total:
        heading("materials", "languages by bytes of code")
        y += 6
        bar_x, bar_max = PAD + 15 * CH, 52 * CH
        for name, size in langs[:CFG.get("max_languages", 6)]:
            pct = size / total
            parts.append(text(PAD, y + 10, clip(name, 13)))
            parts.append(f'<rect x="{bar_x:.1f}" y="{y}" width="{bar_max:.1f}" height="12" class="ln" stroke-opacity=".45"/>')
            parts.append(f'<rect x="{bar_x:.1f}" y="{y}" width="{max(3, bar_max * pct):.1f}" height="12" fill="{LINE}"/>')
            parts.append(text(bar_x + bar_max + 12, y + 10, f"{pct * 100:5.1f}%", "s"))
            y += 24
        y += 38

    # recently pushed repos, as a parts list
    recent = data["recent"][:CFG.get("max_repos", 4)]
    if recent:
        heading("parts list", "most recently pushed")
        cols = [("no.", 5), ("part", 26), ("material", 13), ("revised", 10), ("description", 0)]
        xs, x = [], PAD
        for _, width in cols:
            xs.append(x)
            x += width * CH
        row_h = 26
        table_h = row_h * (len(recent) + 1)
        parts.append(f'<rect x="{PAD}" y="{y}" width="{inner}" height="{table_h}" class="ln" style="fill:{PAPER}"/>')
        parts.append(f'<path class="ln" d="M{PAD} {y + row_h}h{inner}"/>')
        for cx in xs[1:]:
            parts.append(f'<path class="ln" stroke-opacity=".5" d="M{cx:.1f} {y}v{table_h}"/>')
        for (label, _), cx in zip(cols, xs):
            parts.append(text(cx + 8, y + 17, label, "s"))
        desc_chars = int((PAD + inner - xs[4]) / CH) - 2
        for i, r in enumerate(recent):
            ry = y + row_h * (i + 1)
            if i:
                parts.append(f'<path class="ln" stroke-opacity=".3" d="M{PAD} {ry}h{inner}"/>')
            parts.append(text(xs[0] + 8, ry + 17, str(i + 1), "s") + text(xs[1] + 8, ry + 17, clip(r["name"], 24), "y")
                         + text(xs[2] + 8, ry + 17, clip(r["lang"], 11)) + text(xs[3] + 8, ry + 17, age(r["pushed"]))
                         + text(xs[4] + 8, ry + 17, clip(r["desc"], desc_chars), "s"))
        y += table_h + 30

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    parts.append(text(PAD, y, f"rev. {stamp}, redrawn daily by a workflow in this repo", "s"))

    top = ", ".join(f"{n} {s / total * 100:.0f}%" for n, s in langs[:5]) if total else "none yet"
    label = (f"GitHub stats for {CFG['login']}: {data['repos']} public repos, {data['stars']} stars, "
             f"{data['followers']} followers, {data['contributions']} contributions in the last 12 months. "
             f"Top languages: {top}.")
    return sheet("\n".join(parts), y + 26, label)


def main():
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "blueprint.svg").write_text(build_blueprint(), encoding="utf-8", newline="\n")
    print("wrote assets/blueprint.svg")

    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    stats_path = ASSETS / "stats.svg"
    if "--sample" in sys.argv:
        data = sample()
    elif token:
        data = fetch(token)  # on failure this exits non-zero and leaves the last good stats.svg alone
    elif stats_path.exists() and "--pending" not in sys.argv:
        print("no GH_TOKEN: kept the existing assets/stats.svg")
        return
    else:
        data = None
    stats_path.write_text(build_stats(data), encoding="utf-8", newline="\n")
    print("wrote assets/stats.svg" + ("" if data else " (pending placeholder)"))


if __name__ == "__main__":
    main()
