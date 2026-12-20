#!/usr/bin/env python3
"""Counts my merged pull requests and production deployments, and writes totals to pulls.json.

Most of my work is in private repositories, so this runs on my own machine with
the gh login, never in GitHub Actions. Only totals are saved. The repository names
stay in areas.local.json, which git ignores:

    {"areas": {"owner/repo": "Kind of work"}, "deployments": ["owner/repo"]}

    python3 card/collect.py
"""
import collections
import datetime as dt
import json
import pathlib
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

USER = "DelwoA"
HERE = pathlib.Path(__file__).parent
LOCAL = dt.timezone(dt.timedelta(hours=5, minutes=30))      # Colombo
RECENT = 200                                                # pull requests on the layers chart

PULLS = """query($q:String!,$after:String){search(query:$q,type:ISSUE,first:25,after:$after){
issueCount pageInfo{hasNextPage endCursor} nodes{... on PullRequest{mergedAt repository{nameWithOwner}
files(first:100){nodes{path}} commits(last:1){nodes{commit{statusCheckRollup{state}}}}}}}}"""
DEPLOYMENTS = """query($owner:String!,$name:String!,$after:String){repository(owner:$owner,name:$name){
deployments(first:100,after:$after,orderBy:{field:CREATED_AT,direction:DESC}){pageInfo{hasNextPage endCursor}
nodes{createdAt environment latestStatus{state} commit{oid author{user{login}}}}}}}"""

TEST = re.compile(r"\.(test|spec)\.[a-z]+$|(^|/)(tests?|e2e|__tests__)/")
CODE = re.compile(r"\.(tsx?|jsx?|mjs|py|swift|dart|sql|css|astro)$")
LAYERS = (("Interface", re.compile(r"\.(tsx|jsx|css|astro|html|swift|dart)$")),
          ("Server", re.compile(r"(^|/)(api|server|actions|services|jobs|workers)/|(^|/)route\.ts$")),
          ("Database", re.compile(r"\.(sql|prisma)$|(^|/)(db|database)/")),
          ("Tests", TEST),
          ("Docs", re.compile(r"\.md$")))


def gh(query, **variables):
    cmd = ["gh", "api", "graphql", "-f", f"query={query}"]
    for k, v in variables.items():
        if v:
            cmd += ["-f", f"{k}={v}"]
    return json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)["data"]


def search(first, last):
    """Merged pull requests between two dates. GitHub returns 1,000 at most per search."""
    found, after = [], None
    while True:
        page = gh(PULLS, q=f"is:pr is:merged author:{USER} merged:{first}..{last}", after=after)["search"]
        if page["issueCount"] > 1000:
            raise SystemExit(f"more than 1,000 results for {first}..{last}: use shorter date ranges")
        found += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return found
        after = page["pageInfo"]["endCursor"]


def deployments(repo, since):
    owner, name = repo.split("/")
    found, after = [], None
    while True:
        page = gh(DEPLOYMENTS, owner=owner, name=name, after=after)["repository"]["deployments"]
        found += page["nodes"]
        if not page["pageInfo"]["hasNextPage"] or found[-1]["createdAt"] < str(since):
            return [dict(d, repo=repo) for d in found]
        after = page["pageInfo"]["endCursor"]


def local_day(stamp):
    return dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(LOCAL).date()


def layers(paths):
    """Which parts of a product a pull request touches. A test file counts as Tests only."""
    return [name for name, rule in LAYERS
            if any(rule.search(f) and (name == "Tests" or not TEST.search(f)) for f in paths)]


def months(today):
    """The last 12 calendar months, this one included, as YYYY-MM."""
    n = today.year * 12 + today.month - 1
    return [f"{m // 12}-{m % 12 + 1:02}" for m in range(n - 11, n + 1)]


def live(found, today):
    """Successful production deployments of my commits. One commit counts once per project."""
    seen, by_month = set(), dict.fromkeys(months(today), 0)
    for d in sorted(found, key=lambda d: d["createdAt"]):
        commit = d["commit"] or {}
        login = ((commit.get("author") or {}).get("user") or {}).get("login")
        month, key = str(local_day(d["createdAt"]))[:7], (d["repo"], commit.get("oid"))
        if (d["environment"].lower().startswith("production") and login == USER and key not in seen
                and (d["latestStatus"] or {}).get("state") == "SUCCESS" and month in by_month):
            seen.add(key)
            by_month[month] += 1
    return {"months": by_month, "projects": len({repo for repo, _ in seen})}


def summarise(pulls, areas, today):
    start = today - dt.timedelta(days=364)
    pulls = sorted((p for p in pulls if start <= local_day(p["mergedAt"]) <= today), key=lambda p: p["mergedAt"])
    days, weeks = collections.defaultdict(collections.Counter), [set() for _ in range(12)]
    code = tested = ran = green = 0
    for p in pulls:
        day, repo = local_day(p["mergedAt"]), p["repository"]["nameWithOwner"]
        days[str(day)][areas.get(repo, "Other")] += 1
        ago = (today - day).days // 7
        if ago < 12:
            weeks[11 - ago].add(repo)
        paths = [f["path"] for f in p["files"]["nodes"]]
        if any(CODE.search(f) and not TEST.search(f) for f in paths):
            code += 1
            tested += any(TEST.search(f) for f in paths)
        checks = p["commits"]["nodes"][0]["commit"]["statusCheckRollup"] if p["commits"]["nodes"] else None
        if checks:
            ran += 1
            green += checks["state"] == "SUCCESS"
    return {"as_of": str(today), "days": {d: dict(sorted(c.items())) for d, c in sorted(days.items())},
            "tests": {"code": code, "tested": tested}, "checks": {"ran": ran, "green": green},
            "projects_per_week": [len(w) for w in weeks],
            "layers": [layers([f["path"] for f in p["files"]["nodes"]]) for p in pulls[-RECENT:]]}


if __name__ == "__main__":
    local = json.loads((HERE / "areas.local.json").read_text())
    today = dt.datetime.now(LOCAL).date()
    spans, first = [], today - dt.timedelta(days=366)
    while first <= today:
        spans.append((first, min(first + dt.timedelta(days=13), today)))
        first += dt.timedelta(days=14)
    with ThreadPoolExecutor(4) as pool:
        pulls = [p for found in pool.map(lambda s: search(*s), spans) for p in found]
        shipped = [d for found in pool.map(lambda r: deployments(r, today - dt.timedelta(days=366)),
                                           local["deployments"]) for d in found]
    unknown = {p["repository"]["nameWithOwner"] for p in pulls} - set(local["areas"])
    if unknown:
        print("counted as Other, add to areas.local.json:", ", ".join(sorted(unknown)))
    out = summarise(pulls, local["areas"], today) | {"live": live(shipped, today)}
    (HERE / "pulls.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print({k: v for k, v in out.items() if k not in ("days", "layers")})
