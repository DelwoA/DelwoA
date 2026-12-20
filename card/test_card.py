import datetime as dt
import unittest
import xml.dom.minidom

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


def pull(when, repo="me/app", files=(), checks=None):
    return {"mergedAt": when, "repository": {"nameWithOwner": repo}, "files": {"nodes": [{"path": f} for f in files]},
            "commits": {"nodes": [{"commit": {"statusCheckRollup": checks and {"state": checks}}}]}}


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


    def test_tests_count_only_against_code_changes(self):
        when = "2026-12-01T00:00:00Z"
        out = saved([pull(when, files=["src/a.ts", "src/a.test.ts"], checks="SUCCESS"), pull(when, files=["src/a.ts"]),
                     pull(when, files=["README.md"]), pull(when, files=["tests/only.ts"], checks="FAILURE")])
        self.assertEqual(out["tests"], {"code": 2, "tested": 1})
        self.assertEqual(out["checks"], {"ran": 2, "green": 1})

    def test_layers(self):
        self.assertEqual(collect.layers(["app/page.tsx", "app/api/x/route.ts", "db/0001.sql", "README.md"]),
                         ["Interface", "Server", "Database", "Docs"])
        self.assertEqual(collect.layers(["server/api/page.test.tsx"]), ["Tests"])
        self.assertEqual([n for n, _ in collect.LAYERS], list(card.LAYERS))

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

    def test_months_cross_the_year(self):
        months = collect.months(dt.date(2027, 2, 1))
        self.assertEqual((len(months), months[0], months[-1]), (12, "2026-03", "2027-02"))


class Drawing(unittest.TestCase):
    def test_every_state_draws_valid_svg(self):
        busy = [pull("2026-12-01T00:00:00Z", f"a/{i % 9}", ["a.tsx", "a.test.ts"], "SUCCESS") for i in range(400)]
        for pulls in ([], busy[:1], busy):
            for counts in ([0] * 365, [5000] * 365):
                st = card.stats(year(counts), saved(pulls, [deploy()] if pulls else []))
                images = list(card.render(st))
                self.assertEqual(len(images), 16)
                for _, image in images:
                    xml.dom.minidom.parseString(image)


if __name__ == "__main__":
    unittest.main()
