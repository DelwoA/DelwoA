#!/usr/bin/env python3
"""Draws the images on my GitHub profile, each in a light and a dark version.

hero      what I do, in one line
work      how much I ship: totals, and one block per merged pull request
live      production deployments per month
parts     how often recent pull requests touched each part of a product
stack     the tools I use
weekday, projects      two smaller facts
email, linkedin, x     contact buttons

Contributions come from the public contribution graph. Everything else comes from
pulls.json, which collect.py writes. Each image's description also goes into its alt
text in README.md, so search engines and screen readers read the same numbers.
Standard library only.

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
PARTS = (("Product UI", "Every screen people use"), ("APIs and services", "The logic behind each screen"),
         ("Data", "How information is stored"), ("Testing", "Checks that it keeps working"),
         ("Documentation", "So others can pick it up"))
# Every tool here is in the code of at least one of my projects. Logos: simple-icons (CC0).
# Black means the logo has no colour of its own, so it follows the theme.
BLACK = "#000000"
STACK = (
    ("Web apps", 0, 0, (("typescript", "TypeScript", "#3178C6"), ("react", "React", "#087EA4"),
                         ("nextdotjs", "Next.js", BLACK), ("tailwindcss", "Tailwind CSS", "#0891B2"))),
    ("APIs and services", 1, 0, (("nodedotjs", "Node.js", "#3C873A"), ("python", "Python", "#3776AB"),
                        ("fastapi", "FastAPI", "#009688"), ("zod", "Zod", "#3E67B1"))),
    ("Data", 2, 0, (("postgresql", "PostgreSQL", "#4169E1"), ("drizzle", "Drizzle", "#5C8A00"),
                        ("prisma", "Prisma", "#2D3748"))),
    ("Mobile and desktop", 3, 0, (("swift", "Swift", "#F05138"), ("flutter", "Flutter", "#02569B"),
                                  ("electron", "Electron", "#47848F"))),
    ("AI", 0, 1, (("claude", "Claude", "#D97757"), ("vercel", "Vercel AI SDK", BLACK))),
    ("Testing", 1, 1, (("vitest", "Vitest", "#6E9F18"), ("playwright", "Playwright", "#2EAD33"))),
    ("Cloud", 2, 1, (("vercel", "Vercel", BLACK), ("cloudflare", "Cloudflare", "#F38020"))),
    ("", 3, 1, (("docker", "Docker", "#2496ED"), ("githubactions", "GitHub Actions", "#2088FF"))),
)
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
    return {"weekdays": weekdays, "live": pulls["live"],
            "projects": pulls["projects_per_week"], "parts": pulls["parts"],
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
    css = (".h{font-size:64px;letter-spacing:-1.2px}@keyframes live{50%{opacity:.25}}"
           f".dot{{fill:{p['hot']};animation:live 2.4s ease-in-out infinite}}")
    return svg(p, W, 192, "Delwo Athauda. I build software and get it live. Full-stack engineer for web apps, "
               "mobile apps and AI products, in Colombo, Sri Lanka.", css,
               f'<text class="w" font-size="17" x="{M}" y="50">Delwo Athauda</text>'
               f'<text class="s" font-size="16" text-anchor="end" x="{W - M}" y="50">Colombo, Sri Lanka</text>'
               f'<text class="t h" x="{M - 3}" y="118">I build software and get it live<tspan class="dot">.</tspan></text>'
               f'<text class="b" font-size="18" x="{M}" y="156">'
               'Full-stack engineer for web apps, mobile apps and AI products.</text>')


def work(p, st):
    out = []
    totals = ((f"{st['merged']:,}", "pull requests merged", "in 12 months"),
              (f"{round(st['recent'] / (DAYS / 7)):,}", "merged per week", f"last {DAYS // 7} weeks, average"),
              (f"{st['contributions']:,}", "contributions", "mostly in private repos"),
              (f"{st['streak']:,}", "day streak" if st["streak"] != 1 else "day so far", "contributing daily"))
    for x, (n, a, b) in zip((M, 244, 430, 642), totals):
        out.append(f'<text class="t" font-size="86" letter-spacing="-2" x="{x - 3}" y="98">{n}</text>'
                   f'<text class="w" font-size="14" x="{x}" y="126">{a}</text>'
                   f'<text class="s" font-size="14" x="{x}" y="146">{b}</text>')

    out.append(f'<path d="M{M} 176.5H{W - M}" stroke="{p["edge"]}"/>'
               f'<text class="w" font-size="17" x="{M}" y="212">Each block is one finished change</text>'
               f'<text class="s" font-size="14" text-anchor="end" x="{W - M}" y="212">'
               f'{st["recent"]:,} merged pull requests in {DAYS // 7} weeks, updated {st["chart"][-1][0]:%-d %b %Y}</text>')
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
HALF = 409
ICONS = json.loads((HERE / "icons.json").read_text())


def live(p, st):
    months = st["live"]["months"]
    total, projects = sum(months.values()), st["live"]["projects"]
    plural = lambda n, word: f"{n:,} {word}{'' if n == 1 else 's'}"
    return svg(p, W, 262, f"{plural(total, 'release')} to production across {plural(projects, 'project')} "
               "in 12 months.", GROW,
               f'<text class="t" font-size="112" letter-spacing="-3" x="{M - 4}" y="124">{total:,}</text>'
               f'<text class="w" font-size="17" x="{M}" y="160">releases to production</text>'
               f'<text class="b" font-size="15" x="{M}" y="186">Each one put a new version live.</text>'
               f'<text class="s" font-size="15" x="{M}" y="208">{projects} project{"" if projects == 1 else "s"}, '
               'last 12 months</text>'
               + bars(p, 318, 212, W - M - 316, 150, list(months.values()),
                      [f"{dt.date.fromisoformat(m + '-01'):%b}" for m in months]))


def parts(p, st):
    pulls = st["parts"]
    left, right = M + 206, W - M - 62
    step = (right - left) / max(len(pulls), 1)
    out = [f'<text class="t" font-size="50" letter-spacing="-1" x="{M - 2}" y="72">I work across the whole product</text>'
           f'<text class="b" font-size="15" x="{M}" y="102">How many of my last {len(pulls)} pull requests touched '
           'each part. One can touch several.</text>']
    shares = []
    for i, (part, meaning) in enumerate(PARTS):
        y, n = 132 + i * 52, sum(part in x for x in pulls)
        share = f"{round(100 * n / len(pulls))}%" if pulls else "0%"
        shares.append(f"{part} {share}")
        tick = lambda a, b: "".join(f"M{left + k * step:.1f} {y}h{step - 1:.1f}v32h-{step - 1:.1f}z" for k in range(a, b))
        out.append(f'<text class="w" font-size="15" x="{M}" y="{y + 13}">{part}</text>'
                   f'<text class="s" font-size="13" x="{M}" y="{y + 31}">{meaning}</text>'
                   f'<path fill="{p["edge"]}" d="{tick(n, len(pulls))}"/>'
                   f'<path class="r" style="animation-delay:{.2 + i * .12:.2f}s" fill="{p["hot"]}" d="{tick(0, n)}"/>'
                   f'<text class="t" font-size="30" text-anchor="end" x="{W - M}" y="{y + 27}">{share}</text>')
    return svg(p, W, 408, f"Share of my last {len(pulls)} pull requests that touched each part: {', '.join(shares)}.",
               "@keyframes show{from{opacity:0}}.r{animation:show .6s backwards}", "".join(out))


def logo(p, name, colour, x, y, size):
    """A tool's logo on a rounded tile."""
    tile, mark = (p["ink"], p["bg"]) if colour == BLACK else (colour, "#FFFFFF")
    inset = size * .2
    return (f'<rect x="{x}" y="{y}" width="{size}" height="{size}" rx="{size * .24:.1f}" fill="{tile}"/>'
            f'<path transform="translate({x + inset:.1f} {y + inset:.1f}) scale({size * .6 / 24:.3f})" '
            f'fill="{mark}" d="{ICONS[name]}"/>')


def stack(p):
    out = [f'<text class="t" font-size="50" letter-spacing="-1" x="{M - 2}" y="72">What I build with</text>']
    for title, column, row, tools in STACK:
        x, y = M + column * 196, 112 + row * 200
        out.append(f'<text class="s" font-size="14" x="{x}" y="{y}">{title}</text>')
        for i, (name, label, colour) in enumerate(tools):
            top = y + 16 + i * 40
            out.append(logo(p, name, colour, x, top, 28)
                       + f'<text class="w" font-size="14" x="{x + 39}" y="{top + 19}">{label}</text>')
    tools = ", ".join(label for *_, group in STACK for _, label, _ in group)
    return svg(p, W, 430, f"What I build with: {tools}.", "", "".join(out))


def fact(p, title, lines, values, labels):
    return svg(p, HALF, 290, f"{title} {lines[0]} {lines[1]}.", GROW,
               f'<text class="t" font-size="50" letter-spacing="-1" x="26" y="64">{title}</text>'
               f'<text class="b" font-size="15" x="28" y="91">{lines[0]}</text>'
               f'<text class="s" font-size="15" x="28" y="112">{lines[1]}</text>'
               + bars(p, 26, 252, HALF - 52, 96, values, labels))


def facts(p, st):
    names = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    day = names[st["weekdays"].index(max(st["weekdays"]))]
    yield "weekday", fact(p, day, ("is when I finish the most work.", "Merged pull requests by day of the week"),
                          st["weekdays"], [n[:3] for n in names])
    most = max(st["projects"])
    yield "projects", fact(p, f"{most} project{'' if most == 1 else 's'}", ("moved forward in my busiest week.",
                           f"Projects per week, last {len(st['projects'])} weeks"), st["projects"],
                           [f"{st['chart'][0][0]:%b}"] + [""] * (len(st["projects"]) - 2) + ["Now"])


def button(p, label, icon, strong):
    fill, ink = (p["ink"], p["bg"]) if strong else (p["bg"], p["ink"])
    if icon == "email":
        mark = (f'<g transform="translate(22 21)" fill="none" stroke="{ink}" stroke-width="2" stroke-linejoin="round">'
                '<rect x="1" y="3" width="20" height="16" rx="2.5"/><path d="M1.5 5.5 11 12.5l9.5-7"/></g>')
    else:
        mark = f'<path transform="translate(23 22) scale(.833)" fill="{ink}" d="{ICONS[icon]}"/>'
    return svg(p, 270, 64, label, "", f'<rect width="270" height="64" fill="{fill}"/>{mark}'
               f'<text class="w" font-size="15" style="fill:{ink}" x="58" y="37.5">{label}</text>'
               f'<path d="M235 37.500l10-10m-8 0h8v8" fill="none" stroke="{ink}" stroke-width="1.8"/>')


def render(st):
    for theme, p in (("light", LIGHT), ("dark", DARK)):
        for name, image in (("hero", hero(p)), ("work", work(p, st)), ("live", live(p, st)),
                            ("parts", parts(p, st)), ("stack", stack(p)), *facts(p, st),
                            ("email", button(p, "Email me", "email", True)),
                            ("linkedin", button(p, "Message on LinkedIn", "linkedin", False)),
                            ("x", button(p, "Message on X", "x", False))):
            yield f"{name}-{theme}", image


def readme(text, images):
    """Puts each light image's description in its alt text in the README."""
    for name, image in images:
        if not name.endswith("-light"):
            continue
        alt = re.search(r'aria-label="([^"]*)"', image).group(1)  # already escaped by svg()
        text, n = re.subn(rf'alt="[^"]*"(?= src="[^"]*/card/{name}\.svg")', lambda _: f'alt="{alt}"', text)
        if n != 1:
            raise SystemExit(f"README.md should show {name}.svg once, but shows it {n} times.")
    return text


if __name__ == "__main__":
    st = stats(parse(fetch()), json.loads((HERE / "pulls.json").read_text()))
    images = list(render(st))
    for name, image in images:
        (HERE / f"{name}.svg").write_text(image)
    page = HERE.parent / "README.md"
    page.write_text(readme(page.read_text(), images))
    print({k: v for k, v in st.items() if k not in ("chart", "parts")})
