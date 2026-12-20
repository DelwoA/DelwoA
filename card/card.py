#!/usr/bin/env python3
"""Draws the images on my GitHub profile, each in a light and a dark version.

hero      what I do, in one line
work      how much I ship: totals, and one block per merged pull request
tests     how many code pull requests come with tests
live      production deployments per month
stack     which parts of a product each recent pull request touched
weekday, projects, depth      three smaller facts

Contributions come from the public contribution graph. Everything else comes from
pulls.json, which collect.py writes. Standard library only.

    python3 card/card.py
"""
import base64
import datetime as dt
import html
import json
import pathlib
import re
import urllib.request

USER = "DelwoA"
HERE = pathlib.Path(__file__).parent
W, M = 830, 32                  # card width and margin
DAYS = 84                       # days on the pull request chart
LAYERS = ("Interface", "Server", "Database", "Tests", "Docs")
AREAS = ("SaaS platforms", "Commerce", "AI products", "Billing", "Websites", "Other")

# Colours from dorian.bot. The area colours were checked for colour-blind separation
# in this order; every area also carries a written label and count.
DARK = dict(bg="#0E0E10", edge="#2E2E33", grid="#232326", ink="#FAFAFA", text="#C8C8CC", soft="#A5A5A5",
            hot="#FF5F6D", bar="#5C5C63", areas=("#FF5F6D", "#3987E5", "#CF8F0A", "#199E70", "#8F8F8F", "#5C5C63"))
LIGHT = dict(bg="#F8F8F8", edge="#D4D4D8", grid="#EBEBEB", ink="#0A0A0A", text="#404040", soft="#656565",
             hot="#FF5F6D", bar="#A3A3A3", areas=("#E0436A", "#2E64F5", "#E8A20C", "#1D7F4E", "#8A8A8A", "#A3A3A3"))


# ---------------------------------------------------------------- numbers

def parse(page):
    """{date: count} from the HTML of the public contribution graph."""
    ids = {i: d for d, i in re.findall(
        r'data-date="([\d-]+)" id="(contribution-day-component-[\d-]+)"', page)}
    days = {}
    for i, tip in re.findall(
            r'<tool-tip[^>]*for="(contribution-day-component-[\d-]+)"[^>]*>([^<]*)<', page):
        n = re.match(r"\s*(No|[\d,]+) contribution", tip)
        if i in ids and n:
            days[ids[i]] = 0 if n[1] == "No" else int(n[1].replace(",", ""))
    if len(days) < 360:
        raise SystemExit(f"read only {len(days)} days, so the images stay as they are")
    return days


def fetch():
    req = urllib.request.Request(f"https://github.com/users/{USER}/contributions",
                                 headers={"User-Agent": "profile-card"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode()


def streak(days):
    counts = [c for _, c in sorted(days.items())]
    n = 0
    for c in reversed(counts if counts[-1] else counts[:-1]):   # a quiet today does not end it
        if not c:
            break
        n += 1
    return n


def stats(contributions, pulls):
    end = dt.date.fromisoformat(pulls["as_of"])
    chart = [(d, pulls["days"].get(str(d), {}))
             for d in (end - dt.timedelta(days=i) for i in range(DAYS - 1, -1, -1))]
    areas = {a: sum(c.get(a, 0) for _, c in chart) for a in AREAS}
    weekdays = [0] * 7
    for d, c in pulls["days"].items():
        weekdays[dt.date.fromisoformat(d).weekday()] += sum(c.values())
    return {"weekdays": weekdays, "live": pulls["live"], "tests": pulls["tests"],
            "projects": pulls["projects_per_week"], "layers": pulls["layers"],
            "contributions": sum(contributions.values()), "streak": streak(contributions),
            "merged": sum(sum(c.values()) for c in pulls["days"].values()),
            "chart": chart, "areas": areas, "recent": sum(areas.values())}


# ---------------------------------------------------------------- drawing

def embed(path, kind):
    return f"data:{kind};base64,{base64.b64encode((HERE / path).read_bytes()).decode()}"


def svg(p, w, h, alt, css, body):
    fonts = "".join(f"@font-face{{font-family:{n};src:url({embed(f'fonts/{n}.woff2', 'font/woff2')}) format('woff2')}}"
                    for n in ("tall", "wide", "text"))
    base = (f".t{{font-family:tall,'Arial Narrow',sans-serif;fill:{p['ink']}}}"
            f".w{{font-family:wide,sans-serif;fill:{p['ink']}}}"
            f".b{{font-family:text,sans-serif;fill:{p['text']}}}.s{{font-family:text,sans-serif;fill:{p['soft']}}}")
    alt = html.escape(alt)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{alt}"><title>{alt}</title><style>{fonts}{base}{css}'
            f'@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>'
            f'<clipPath id="card"><rect width="{w}" height="{h}" rx="12"/></clipPath><g clip-path="url(#card)">'
            f'<rect width="{w}" height="{h}" fill="{p["bg"]}"/>{body}</g>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="none" stroke="{p["edge"]}"/></svg>\n')


def hero(p):
    css = (".h{font-size:146px;letter-spacing:-4px}@keyframes live{50%{opacity:.25}}"
           f".dot{{fill:{p['hot']};animation:live 2.4s ease-in-out infinite}}")
    return svg(p, W, 408, "Delwo Athauda. I build software and get it live. Full-stack engineer for web apps, "
               "mobile apps and AI products, in Colombo, Sri Lanka.", css,
               f'<text class="w" font-size="17" x="{M}" y="50">Delwo Athauda</text>'
               f'<text class="s" font-size="16" text-anchor="end" x="{W - M}" y="50">Colombo, Sri Lanka</text>'
               f'<text class="t h" x="{M - 8}" y="184">I build software</text>'
               f'<text class="t h" x="{M - 4}" y="310">and get it live<tspan class="dot">.</tspan></text>'
               f'<text class="b" font-size="21" x="{M}" y="376">'
               'Full-stack engineer for web apps, mobile apps and AI products.</text>')


def work(p, st):
    out = []
    totals = ((f"{st['merged']:,}", "pull requests merged", "in 12 months"),
              (f"{round(st['recent'] / (DAYS / 7)):,}", "merged per week", f"last {DAYS // 7} weeks, average"),
              (f"{st['contributions']:,}", "contributions", "in 12 months"),
              (f"{st['streak']:,}", "day streak" if st["streak"] != 1 else "day so far", "contributing daily"))
    for x, (n, a, b) in zip((M, 244, 430, 642), totals):
        out.append(f'<text class="t" font-size="86" letter-spacing="-2" x="{x - 3}" y="98">{n}</text>'
                   f'<text class="w" font-size="14" x="{x}" y="126">{a}</text>'
                   f'<text class="s" font-size="14" x="{x}" y="146">{b}</text>')

    out.append(f'<path d="M{M} 176.5H{W - M}" stroke="{p["edge"]}"/>'
               f'<text class="w" font-size="17" x="{M}" y="212">Each block is a merged pull request</text>'
               f'<text class="s" font-size="14" text-anchor="end" x="{W - M}" y="212">'
               f'{st["recent"]:,} in the last {DAYS // 7} weeks, updated {st["chart"][-1][0]:%-d %b %Y}</text>')
    base, room, left = 432, 190, M + 26
    col = (W - M - left) / DAYS
    top = max([sum(c.values()) for _, c in st["chart"]] + [10])
    step = min(5, room / top)
    for n in range(10, top + 1, max(10, round(top / 40) * 10)):
        y = base - n * step
        out.append(f'<path d="M{left} {y:.1f}H{W - M}" stroke="{p["grid"]}"/>'
                   f'<text class="s" font-size="13" x="{M}" y="{y + 4.5:.1f}">{n}</text>')
    for i, (day, counts) in enumerate(st["chart"]):
        x, n, blocks = left + i * col, 0, ""
        for area, colour in zip(AREAS, p["areas"]):
            k = counts.get(area, 0)
            if k:
                d = "".join(f"M{x + 1:.1f} {base - (n + j + 1) * step + 1:.1f}h{col - 2:.1f}v{step - 1.3:.1f}h-{col - 2:.1f}z"
                            for j in range(k))
                blocks += f'<path fill="{colour}" d="{d}"/>'
                n += k
        if blocks:
            out.append(f'<g class="d" style="animation-delay:{.2 + i * .014:.2f}s">{blocks}</g>')
        if day.day == 1:
            out.append(f'<path d="M{x:.1f} {base}v7" stroke="{p["soft"]}"/>'
                       f'<text class="s" font-size="13" x="{x:.1f}" y="{base + 23}">{day:%b}</text>')
    out.append(f'<path d="M{left} {base + .5}H{W - M}" stroke="{p["soft"]}"/>')

    shown = [(a, c, st["areas"][a]) for a, c in zip(AREAS, p["areas"]) if st["areas"][a]]
    for i, (area, colour, n) in enumerate(shown):
        x = M + i * (W - 2 * M) / max(len(shown), 1)
        out.append(f'<rect x="{x:.1f}" y="478" width="26" height="5" fill="{colour}"/>'
                   f'<text class="t" font-size="38" letter-spacing="-.5" x="{x - 1:.1f}" y="522">{n:,}</text>'
                   f'<text class="b" font-size="14" x="{x:.1f}" y="544">{area}</text>')
    split = ", ".join(f"{n} {a}" for a, _, n in shown)
    return svg(p, W, 572, f"{st['merged']:,} pull requests merged and {st['contributions']:,} contributions in 12 months, "
               f"{st['streak']} day streak. Merged in the last {DAYS // 7} weeks by kind of work: {split}.",
               "@keyframes land{from{opacity:0;transform:translateY(-14px)}}"
               ".d{animation:land .45s cubic-bezier(.2,.8,.2,1) backwards}", "".join(out))


def bars(p, x, base, w, h, values, labels, size=13):
    """Columns with the tallest in colour. Only the tallest carries its number."""
    step, top = w / len(values), max(values)
    peak, out = values.index(top), []
    for i, (v, label) in enumerate(zip(values, labels)):
        tall = max(2, v / top * h) if top else 2
        mid, hot = x + (i + .5) * step, top and i == peak
        out.append(f'<rect class="g" style="transform-origin:0 {base}px;animation-delay:{.2 + i * .04:.2f}s" '
                   f'x="{x + i * step + 2:.1f}" y="{base - tall:.1f}" width="{step - 4:.1f}" height="{tall:.1f}" '
                   f'fill="{p["hot"] if hot else p["bar"]}"/>'
                   f'<text class="{"w" if hot else "s"}" font-size="{size}" text-anchor="middle" x="{mid:.1f}" '
                   f'y="{base + 19}">{label}</text>')
        if hot:
            out.append(f'<text class="w" font-size="{size}" text-anchor="middle" x="{mid:.1f}" '
                       f'y="{base - tall - 7:.1f}">{v:,}</text>')
    return "".join(out)


GROW = "@keyframes grow{from{transform:scaleY(0)}}.g{animation:grow .6s cubic-bezier(.2,.8,.2,1) backwards}"
HALF, PAD = 409, 28


def headline(number, first, second):
    return (f'<text class="t" font-size="112" letter-spacing="-3" x="{PAD - 4}" y="118">{number}</text>'
            f'<text class="w" font-size="16" x="{PAD}" y="152">{first}</text>'
            f'<text class="s" font-size="15" x="{PAD}" y="174">{second}</text>')


def tests(p, st):
    code, tested = st["tests"]["code"], st["tests"]["tested"]
    share = f"{100 if tested == code else min(99, round(100 * tested / code))}%" if code else "0%"
    columns = 46
    gap = min((HALF - 2 * PAD) / columns, 118 / max(1, -(-code // columns)))
    dots = {True: "", False: ""}
    for i in range(code):
        dots[i < tested] += (f"M{PAD + i % columns * gap:.1f} {206 + i // columns * gap:.1f}"
                             f"h{gap - 2:.1f}v{gap - 2:.1f}h-{gap - 2:.1f}z")
    return svg(p, HALF, 330, f"{share} of code pull requests add or update tests: {tested} of {code}.", "",
               headline(share, "of my code changes come with tests", f"{tested:,} of {code:,} code pull requests")
               + f'<path fill="{p["hot"]}" d="{dots[True]}"/><path fill="{p["bar"]}" d="{dots[False]}"/>')


def live(p, st):
    months = st["live"]["months"]
    total, projects = sum(months.values()), st["live"]["projects"]
    return svg(p, HALF, 330, f"{total} production deployments across {projects} projects in 12 months.", GROW,
               headline(f"{total:,}", "releases to production",
                        f"across {projects} project{'' if projects == 1 else 's'} in 12 months")
               + bars(p, PAD - 2, 296, HALF - 2 * PAD + 4, 72, list(months.values()),
                      [f"{dt.date.fromisoformat(m + '-01'):%b}" for m in months], 12))


def stack(p, st):
    pulls = st["layers"]
    wide = sum(len(x) >= 3 for x in pulls)
    left, right = M + 92, W - M - 56
    step = (right - left) / max(len(pulls), 1)
    out = [f'<text class="t" font-size="50" letter-spacing="-1" x="{M - 2}" y="72">From the screen to the database</text>'
           f'<text class="b" font-size="15" x="{M}" y="102">My last {len(pulls)} pull requests, oldest to newest. '
           f'Each line is one that changed that layer.</text>']
    for i, layer in enumerate(LAYERS):
        y = 130 + i * 40
        hits = [n for n, x in enumerate(pulls) if layer in x]
        marks = "".join(f"M{left + n * step:.1f} {y}h{step - 1:.1f}v30h-{step - 1:.1f}z" for n in hits)
        share = f"{round(100 * len(hits) / len(pulls))}%" if pulls else "0%"
        out.append(f'<rect x="{left}" y="{y}" width="{right - left}" height="30" fill="{p["grid"]}" opacity=".6"/>'
                   f'<path class="r" style="animation-delay:{.2 + i * .12:.2f}s" '
                   f'fill="{p["hot"] if layer == "Tests" else p["ink"]}" d="{marks}"/>'
                   f'<text class="w" font-size="14" x="{M}" y="{y + 20}">{layer}</text>'
                   f'<text class="t" font-size="26" text-anchor="end" x="{W - M}" y="{y + 24}">{share}</text>')
    return svg(p, W, 352, f"Layers touched by the last {len(pulls)} pull requests. {wide} changed three or more layers.",
               "@keyframes show{from{opacity:0}}.r{animation:show .6s backwards}", "".join(out))


def fact(p, title, lines, values, labels):
    return svg(p, 270, 290, f"{title}. {' '.join(lines)}", GROW,
               f'<text class="t" font-size="46" letter-spacing="-1" x="20" y="60">{title}</text>'
               f'<text class="b" font-size="14" x="21" y="86">{lines[0]}</text>'
               f'<text class="b" font-size="14" x="21" y="105">{lines[1]}</text>'
               + bars(p, 18, 254, 234, 100, values, labels, 12))


def facts(p, st):
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    day = names[st["weekdays"].index(max(st["weekdays"]))]
    yield "weekday", fact(p, day, ("is when I merge the most.", "Pull requests by day of the week."),
                          st["weekdays"], [n[0] for n in names])
    most = max(st["projects"])
    yield "projects", fact(p, f"{most} project{'' if most == 1 else 's'}", ("moving in my busiest week.",
                           f"Projects per week, last {len(st['projects'])} weeks."), st["projects"],
                           [f"{st['chart'][0][0]:%b}"] + [""] * (len(st["projects"]) - 2) + ["Now"])
    counts = [sum(len(x) == n for x in st["layers"]) for n in range(1, len(LAYERS) + 1)]
    deep = sum(counts[2:])
    share = f"{round(100 * deep / len(st['layers']))}%" if st["layers"] else "0%"
    yield "depth", fact(p, share, ("of my changes span 3+ layers.", f"Layers changed, last {len(st['layers'])} requests."),
                        counts, [str(n) for n in range(1, len(LAYERS) + 1)])


def render(st):
    for theme, p in (("light", LIGHT), ("dark", DARK)):
        for name, image in (("hero", hero(p)), ("work", work(p, st)), ("tests", tests(p, st)), ("live", live(p, st)),
                            ("stack", stack(p, st)), *facts(p, st)):
            yield f"{name}-{theme}", image


if __name__ == "__main__":
    st = stats(parse(fetch()), json.loads((HERE / "pulls.json").read_text()))
    for name, image in render(st):
        (HERE / f"{name}.svg").write_text(image)
    print({k: v for k, v in st.items() if k not in ("chart", "layers")})
