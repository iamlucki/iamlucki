#!/usr/bin/env python3
"""Builds the SVGs shown on the profile README.

  assets/terminal.svg  animated terminal session, content from profile.json
  assets/stats.svg     live numbers from the GitHub GraphQL API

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

# ---- geometry: everything sits on a fixed character grid -------------------
W = 840            # viewBox width
PAD = 24           # inner padding
BAR = 38           # title bar height
FS = 14            # font size
CH = 8.4           # width of one character cell
LH = 23            # line height
GAP = 12           # extra space between command blocks

BG, BAR_BG, BORDER = "#0a0e14", "#10151c", "#232c38"
FONT = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

STYLE = f"""
text{{font-family:{FONT};font-size:{FS}px;fill:#c9d1d9;white-space:pre}}
.d{{fill:#6b7888}}.g{{fill:#56d364}}.c{{fill:#39c5cf}}.b{{fill:#6cb6ff}}
.a{{fill:#e3b341}}.m{{fill:#d2a8ff}}.w{{fill:#f0f6fc;font-weight:600}}
.ttl{{fill:#6b7888;font-size:12px}}
.o{{opacity:0;animation:show .18s ease-out forwards}}
.cur{{opacity:0}}
.blink{{animation:blink 1.1s steps(1) infinite}}
.fill{{transform-box:fill-box;transform-origin:0 50%;transform:scaleX(.06)}}
@keyframes show{{to{{opacity:1}}}}
@keyframes hide{{to{{opacity:0}}}}
@keyframes type{{to{{transform:translateX(var(--w))}}}}
@keyframes cur{{0%,99%{{opacity:1}}100%{{opacity:0}}}}
@keyframes blink{{50%{{opacity:0}}}}
@keyframes brew{{to{{transform:scaleX(1)}}}}
@media (prefers-reduced-motion:reduce){{
*{{animation:none!important}}
.o{{opacity:1}}.cover,.cur,.pre{{display:none}}.fill{{transform:none}}
}}
"""


def text(col, y, s, cls="", x0=PAD):
    """One run of text pinned to the character grid (textLength keeps columns
    aligned whatever monospace font the viewer ends up with)."""
    lead = len(s) - len(s.lstrip(" "))
    s = s.strip(" ")
    if not s:
        return ""
    x = x0 + (col + lead) * CH
    c = f' class="{cls}"' if cls else ""
    return f'<text x="{x:.1f}" y="{y}"{c} textLength="{len(s) * CH:.1f}">{escape(s)}</text>'


def window(title, body, height, label):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" aria-label="{escape(label, {'"': '&quot;'})}">
<style>{STYLE}</style>
<rect x=".5" y=".5" width="{W - 1}" height="{height - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>
<path d="M.5 {BAR}V10.5a10 10 0 0 1 10-10h{W - 21}a10 10 0 0 1 10 10V{BAR}z" fill="{BAR_BG}" stroke="{BORDER}"/>
<circle cx="22" cy="19" r="5.5" fill="#ff5f57"/><circle cx="41" cy="19" r="5.5" fill="#febc2e"/><circle cx="60" cy="19" r="5.5" fill="#28c840"/>
<text x="{W / 2}" y="23.5" text-anchor="middle" class="ttl">{escape(title)}</text>
{body}
</svg>
"""


def prompt(y):
    """lucki@github:~$  -> returns (svg, column where the command starts)"""
    who = f"{CFG['name']}@{CFG['host']}"
    out = text(0, y, who, "g") + text(len(who), y, ":", "d")
    out += text(len(who) + 1, y, "~", "b") + text(len(who) + 2, y, "$", "d")
    return out, len(who) + 4


# ---- terminal.svg ----------------------------------------------------------
def build_terminal():
    parts, y, t = [], BAR + 30, 0.5

    def command(cmd):
        """Types `cmd` out: a background-coloured cover slides off it one
        character cell at a time, carrying the cursor with it."""
        nonlocal y, t
        p, col = prompt(y)
        n, x = len(cmd), PAD + col * CH
        dur = round(n * 0.05, 2)
        parts.append(f'<g class="o" style="animation-delay:{t:.2f}s">{p}</g>')
        parts.append(text(col, y, cmd, "w"))
        parts.append(
            f'<g style="--w:{n * CH:.1f}px;animation:type {dur}s steps({n},end) {t + .3:.2f}s forwards">'
            f'<rect class="cover" x="{x:.1f}" y="{y - 16}" width="{n * CH + 4:.1f}" height="22" fill="{BG}" '
            # belt and braces: some browsers stop one step short, so drop the cover once typing ends
            f'style="animation:hide .01s linear {t + .3 + dur:.2f}s forwards"/>'
            f'<rect class="cur" x="{x:.1f}" y="{y - 13}" width="{CH}" height="17" fill="#c9d1d9" '
            f'style="animation:cur {dur + .55:.2f}s linear {t:.2f}s forwards"/></g>')
        t += 0.3 + dur + 0.35
        y += LH

    def output(svg, step=0.09):
        nonlocal y, t
        parts.append(f'<g class="o" style="animation-delay:{t:.2f}s">{svg}</g>')
        t += step
        y += LH

    def gap():
        nonlocal y, t
        y += GAP
        t += 0.25

    command("whoami")
    output(text(0, y, CFG["name"], "g") + text(len(CFG["name"]) + 1, y, "· " + CFG["tagline"], "d"))
    gap()

    command("cat focus.txt")
    for label, value in CFG["focus"]:
        output(text(0, y, "›", "d") + text(2, y, label, "c") + text(12, y, value))
    gap()

    command("ls ~/toolbox")
    per_row, col_w = 5, 15
    classes = ["b", "c", "m", "g", "a"]
    tools = CFG["toolbox"]
    for r in range(0, len(tools), per_row):
        row = "".join(text(i * col_w, y, name, classes[(r // per_row + i) % len(classes)])
                      for i, name in enumerate(tools[r:r + per_row]))
        output(row)
    gap()

    command("systemctl status caffeine")
    unit = "caffeine.service"
    dot = lambda fill: f'<circle cx="{PAD + CH / 2:.1f}" cy="{y - 5}" r="4.2" fill="{fill}"/>'
    brew_at, brew_for = t + 0.4, 4.0
    done = brew_at + brew_for
    fade_out = f'style="animation:hide .25s linear {done:.2f}s forwards"'
    fade_in = f'class="o" style="animation-delay:{done:.2f}s"'
    output(f'<g class="pre" {fade_out}>{dot("#e3b341")}</g><g {fade_in}>{dot("#56d364")}</g>'
           + text(2, y, unit, "w") + text(len(unit) + 3, y, "- " + CFG["caffeine"], "d"))
    bar_x, bar_w = PAD + 2 * CH, 28 * CH
    status_col = 2 + 28 + 2
    output(
        f'<rect x="{bar_x:.1f}" y="{y - 12}" width="{bar_w:.1f}" height="13" rx="2" fill="#1b2330"/>'
        f'<rect class="fill" x="{bar_x:.1f}" y="{y - 12}" width="{bar_w:.1f}" height="13" rx="2" fill="#e3b341" '
        f'style="animation:brew {brew_for}s cubic-bezier(.45,.05,.3,1) {brew_at:.2f}s forwards"/>'
        f'<g class="pre" {fade_out}>{text(status_col, y, "brewing… " + CFG["caffeine_note"], "a")}</g>'
        f'<g {fade_in}>{text(status_col, y, "active (running)", "g")}'
        f'{text(status_col + 17, y, "ok, ready now", "d")}</g>')
    t = done + 0.5
    gap()

    p, col = prompt(y)
    parts.append(f'<g class="o" style="animation-delay:{t:.2f}s">{p}'
                 f'<rect class="blink" x="{PAD + col * CH:.1f}" y="{y - 13}" width="{CH}" height="17" fill="#c9d1d9"/></g>')

    focus = "; ".join(f"{k}: {v}" for k, v in CFG["focus"])
    label = (f"Terminal session. whoami: {CFG['name']}, {CFG['tagline']}. Focus: {focus}. "
             f"Toolbox: {', '.join(tools)}. caffeine.service {CFG['caffeine']}.")
    return window(f"{CFG['name']}@{CFG['host']}: ~", "\n".join(parts), y + 22, label)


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
            langs[name] = (size + e["size"], e["node"]["color"] or "#8b949e")

    cal = u["contributionsCollection"]["contributionCalendar"]
    return {
        "repos": u["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in repos),
        "followers": u["followers"]["totalCount"],
        "contributions": cal["totalContributions"],
        "weeks": [[(d["date"], LEVELS.get(d["contributionLevel"], 0)) for d in w["contributionDays"]]
                  for w in cal["weeks"]],
        "languages": sorted(((n, s, c) for n, (s, c) in langs.items()), key=lambda x: -x[1]),
        "recent": [{"name": r["name"], "desc": r["description"] or "",
                    "lang": (r["primaryLanguage"] or {}).get("name") or "-", "pushed": r["pushedAt"][:10]}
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
        "languages": [("C#", 420, "#178600"), ("TypeScript", 310, "#3178c6"), ("Dart", 260, "#00B4AB"),
                      ("PHP", 120, "#4F5D95"), ("JavaScript", 80, "#f1e05a"), ("SCSS", 40, "#c6538c"),
                      ("HTML", 30, "#e34c26")],
        "recent": [
            {"name": "sample-mobile-app", "desc": "Sample row: a Flutter app", "lang": "Dart", "pushed": ago(0)},
            {"name": "sample-api", "desc": "Sample row: a .NET minimal API with clean architecture", "lang": "C#", "pushed": ago(4)},
            {"name": "sample-web", "desc": "Sample row: a Next.js frontend", "lang": "TypeScript", "pushed": ago(40)},
            {"name": "sample-tools", "desc": "", "lang": "-", "pushed": ago(500)},
        ],
    }


# ---- stats.svg -------------------------------------------------------------
HEAT = ["#141b24", "#0e4429", "#006d32", "#26a641", "#39d353"]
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
    parts, y = [], BAR + 30
    cols = int((W - 2 * PAD) / CH)

    def command(cmd):
        nonlocal y
        p, col = prompt(y)
        parts.append(p + text(col, y, cmd, "w"))
        y += LH

    if data is None:
        command(f"gh-stats --user {CFG['login']}")
        parts.append(text(0, y, "waiting for the first workflow run…", "a"))
        y += LH
        parts.append(text(0, y, "# push this repo, or run the 'profile' workflow from the Actions tab", "d"))
        return window(f"{CFG['name']}@{CFG['host']}: ~/stats", "\n".join(parts), y + 22,
                      "GitHub stats: waiting for the first workflow run")

    # numbers
    command(f"gh-stats --user {CFG['login']}")
    figures = [("repos", data["repos"]), ("stars", data["stars"]), ("followers", data["followers"]),
               ("contributions, last 12 months", data["contributions"])]
    for i, (label, value) in enumerate(figures):
        parts.append(text(i * 16, y, label, "d") + text(i * 16, y + LH, f"{value:,}", "g"))
    y += 2 * LH + GAP

    # contribution heatmap
    command("git heatmap --since '1 year ago'")
    cell, pitch = 11, 14
    weeks = data["weeks"][-53:]
    gx, gy = PAD, y + 4
    last_month, last_col = None, -9
    for i, week in enumerate(weeks):
        if not week:
            continue
        month = int(week[0][0][5:7])
        if month != last_month and i - last_col >= 3 and i <= len(weeks) - 2:
            if last_month is not None or int(week[0][0][8:10]) <= 7:
                parts.append(f'<text x="{gx + i * pitch}" y="{gy}" class="d" style="font-size:11px">{MONTHS[month - 1]}</text>')
                last_col = i
        last_month = month
        first_weekday = (dt.date.fromisoformat(week[0][0]).weekday() + 1) % 7  # Sunday = row 0
        cells = "".join(
            f'<rect x="{gx + i * pitch}" y="{gy + 8 + (first_weekday + j) * pitch}" width="{cell}" height="{cell}" rx="2" fill="{HEAT[lvl]}"/>'
            for j, (_, lvl) in enumerate(week))
        parts.append(f'<g class="o" style="animation-delay:{i * 0.018:.2f}s">{cells}</g>')
    y = gy + 8 + 7 * pitch + LH + GAP - 6

    # languages
    hidden = {h.lower() for h in CFG.get("hide_languages", [])}
    langs = [l for l in data["languages"] if l[0].lower() not in hidden]
    total = sum(s for _, s, _ in langs)
    if total:
        command("tokei ~/repos --sort bytes")
        bar_x, bar_max = PAD + 14 * CH, 46 * CH
        for name, size, color in langs[:CFG.get("max_languages", 6)]:
            pct = size / total
            parts.append(text(0, y, clip(name, 13)))
            parts.append(f'<rect x="{bar_x:.1f}" y="{y - 11}" width="{bar_max:.1f}" height="11" rx="2" fill="#141b24"/>')
            parts.append(f'<rect x="{bar_x:.1f}" y="{y - 11}" width="{max(3, bar_max * pct):.1f}" height="11" rx="2" fill="{color}"/>')
            parts.append(text(62, y, f"{pct * 100:5.1f}%", "d"))
            y += LH
        y += GAP

    # recently pushed repos
    recent = data["recent"][:CFG.get("max_repos", 4)]
    if recent:
        command(f"ls -t ~/repos | head -{len(recent)}")
        for r in recent:
            parts.append(text(0, y, clip(r["name"], 23), "c") + text(25, y, clip(r["lang"], 11), "m")
                         + text(38, y, clip(r["desc"], cols - 38 - 10), "d")
                         + text(cols - 9, y, f"{age(r['pushed']):>9}", "d"))
            y += LH
        y += GAP

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    parts.append(text(0, y, f"# refreshed {stamp} by a GitHub Action in this repo, no third-party stat servers", "d"))

    top = ", ".join(f"{n} {s / total * 100:.0f}%" for n, s, _ in langs[:5]) if total else "none yet"
    label = (f"GitHub stats for {CFG['login']}: {data['repos']} public repos, {data['stars']} stars, "
             f"{data['followers']} followers, {data['contributions']} contributions in the last 12 months. "
             f"Top languages: {top}.")
    return window(f"{CFG['name']}@{CFG['host']}: ~/stats", "\n".join(parts), y + 22, label)


def main():
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "terminal.svg").write_text(build_terminal(), encoding="utf-8", newline="\n")
    print("wrote assets/terminal.svg")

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
