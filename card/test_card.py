import contextlib
import datetime as dt
import io
import re
import subprocess
import unittest
import xml.dom.minidom
from unittest import mock

import card
import collect

TODAY = dt.date(2026, 12, 20)


def year(counts):
    return {str(TODAY - dt.timedelta(len(counts) - 1 - i)): c for i, c in enumerate(counts)}


def page(days):
    out = ""
    for i, (d, c) in enumerate(days.items()):
        key = f"contribution-day-component-0-{i}"
        out += (f'<td data-date="{d}" id="{key}"></td><tool-tip for="{key}">'
                f'{f"{c:,}" if c else "No"} contribution{"" if c == 1 else "s"} on a day.</tool-tip>')
    return out


def pull(when, repo="me/app", files=()):
    return {"mergedAt": when, "repository": {"nameWithOwner": repo}, "files": {"nodes": [{"path": f} for f in files]}}


def deploy(when="2026-12-01T00:00:00Z", repo="me/app", oid="a", env="Production", state="SUCCESS", login="DelwoA"):
    return {"createdAt": when, "repo": repo, "environment": env, "latestStatus": {"state": state},
            "commit": {"oid": oid, "author": {"user": {"login": login}}}}


def saved(pulls=(), deployments=(), areas=None):
    return collect.summarise(list(pulls), areas or {}, TODAY) | {"live": collect.live(list(deployments), TODAY)}


class Contributions(unittest.TestCase):
    def test_parse_reads_none_one_and_thousands(self):
        days = year([0, 1, 1234] + [2] * 362)
        self.assertEqual(card.parse(page(days)), days)

    def test_parse_refuses_a_page_it_cannot_read(self):
        with self.assertRaises(SystemExit):
            card.parse("<html>changed</html>")

    def test_streak(self):
        for tail, want in (([0, 3, 3], 2), ([0, 3, 0], 1), ([3, 0, 0], 0)):
            self.assertEqual(card.streak(year([0] * 362 + tail)), want)


class Pulls(unittest.TestCase):
    def test_days_are_colombo_days(self):
        out = collect.summarise([pull("2026-12-18T18:29:00Z"), pull("2026-12-18T18:30:00Z")], {}, TODAY)
        self.assertEqual(out["days"], {"2026-12-18": {"Other": 1}, "2026-12-19": {"Other": 1}})

    def test_only_the_last_year_counts(self):
        out = collect.summarise([pull("2025-12-19T12:00:00Z"), pull("2025-12-21T12:00:00Z")], {}, TODAY)
        self.assertEqual(list(out["days"]), ["2025-12-21"])

    def test_repository_names_are_never_saved(self):
        out = collect.summarise([pull("2026-12-01T00:00:00Z", "client/secret"),
                                 pull("2026-12-01T00:00:00Z", "client/new")], {"client/secret": "Billing"}, TODAY)
        self.assertNotIn("client", str(out))
        self.assertEqual(out["days"]["2026-12-01"], {"Billing": 1, "Other": 1})

    def test_legend_adds_up_to_the_chart(self):
        pulls = saved() | {"days": {str(TODAY): {"Billing": 2, "Commerce": 3}, "2026-01-01": {"Billing": 9}}}
        st = card.stats(year([1] * 365), pulls)
        self.assertEqual((st["merged"], st["recent"], sum(st["areas"].values())), (14, 5, 5))


    def test_parts(self):
        self.assertEqual(collect.parts(["app/page.tsx", "app/api/x/route.ts", "db/0001.sql", "README.md"]),
                         ["Product UI", "APIs and services", "Data", "Documentation"])
        self.assertEqual(collect.parts(["server/api/page.test.tsx"]), ["Testing"])
        self.assertEqual([n for n, _ in collect.PARTS], [n for n, _ in card.PARTS])

    def test_projects_per_week(self):
        out = saved([pull("2026-12-20T01:00:00Z", "a/a"), pull("2026-12-15T01:00:00Z", "a/b"),
                     pull("2026-12-13T01:00:00Z", "a/a")])
        self.assertEqual(out["projects_per_week"][-2:], [1, 2])


class Deployments(unittest.TestCase):
    def test_counts_my_successful_production_commits_once(self):
        out = collect.live([deploy(), deploy(env="Production \u2013 demo"), deploy(oid="b", repo="me/two"),
                            deploy(oid="c", state="FAILURE"), deploy(oid="d", env="Preview"),
                            deploy(oid="e", login="someone"), deploy(oid="f", when="2025-11-01T00:00:00Z")], TODAY)
        self.assertEqual((sum(out["months"].values()), out["months"]["2026-12"], out["projects"]), (2, 2, 2))

    def run_gh(self, stderr):
        done = subprocess.CompletedProcess([], 1, "", stderr)
        with mock.patch("subprocess.run", return_value=done), contextlib.redirect_stdout(io.StringIO()):
            return collect.deployments("me/gone", TODAY)

    def test_a_deleted_repository_is_skipped_but_other_failures_stop(self):
        self.assertEqual(self.run_gh("GraphQL: Could not resolve to a Repository with the name 'me/gone'."), [])
        with self.assertRaises(SystemExit):
            self.run_gh("HTTP 502")

    def test_months_cross_the_year(self):
        months = collect.months(dt.date(2027, 2, 1))
        self.assertEqual((len(months), months[0], months[-1]), (12, "2026-03", "2027-02"))


class Drawing(unittest.TestCase):
    def test_every_state_draws_valid_svg(self):
        busy = [pull("2026-12-01T00:00:00Z", f"a/{i % 9}", ["a.tsx", "a.test.ts"]) for i in range(400)]
        for pulls in ([], busy[:1], busy):
            for counts in ([0] * 365, [5000] * 365):
                st = card.stats(year(counts), saved(pulls, [deploy()] if pulls else []))
                images = list(card.render(st))
                self.assertEqual(len(images), 20)
                for _, image in images:
                    xml.dom.minidom.parseString(image)

    def test_readme_gets_each_images_description(self):
        st = card.stats(year([3] * 365), saved([pull("2026-12-01T00:00:00Z", files=["a.tsx"])], [deploy()]))
        images = list(card.render(st))
        text = card.readme((card.HERE.parent / "README.md").read_text(), images)
        for name, image in images:
            if name.endswith("-light"):
                alt = re.search(r'aria-label="([^"]*)"', image).group(1)
                self.assertIn(f'alt="{alt}" src="https://raw.githubusercontent.com/DelwoA/DelwoA/main/card/{name}.svg"', text)
        self.assertIn('alt="1 release to production across 1 project in 12 months."', text)
        self.assertIn("Full-stack engineer in Colombo, Sri Lanka", text)

    def test_readme_keeps_everything_else(self):
        images = [("x-light", card.svg(card.LIGHT, 10, 10, 'Say "hi" & go', "", "")), ("x-dark", "<svg/>")]
        text = '<p>top</p><img alt="old" src="/card/x-light.svg" width="9"><img alt="keep" src="/card/x-dark.svg">'
        self.assertEqual(card.readme(text, images),
                         '<p>top</p><img alt="Say &quot;hi&quot; &amp; go" src="/card/x-light.svg" width="9">'
                         '<img alt="keep" src="/card/x-dark.svg">')

    def test_readme_must_show_each_image_once(self):
        images = [("x-light", card.svg(card.LIGHT, 10, 10, "x", "", ""))]
        for text in ("", '<img alt="a" src="/card/x-light.svg"><img alt="b" src="/card/x-light.svg">'):
            with self.assertRaises(SystemExit):
                card.readme(text, images)


if __name__ == "__main__":
    unittest.main()
