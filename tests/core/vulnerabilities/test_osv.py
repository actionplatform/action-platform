from __future__ import annotations

import unittest

from action_platform.core.vulnerabilities import OsvClient, Scanner, findings
from action_platform.core.vulnerabilities.advisory import (
    advisory,
    cvss3_score,
    display_id,
    level_of,
)
from action_platform.core.vulnerabilities.packages import compare, package

RECORD = {
    "id": "GHSA-f96h-pmfr-66vw",
    "aliases": ["CVE-2026-40112", "PYSEC-2026-1"],
    "summary": "Unbounded multipart read",
    "modified": "2026-11-20T00:00:00Z",
    "published": "2026-11-01T00:00:00Z",
    "severity": [
        {"type": "CVSS_V3", "score": "CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"}
    ],
    "affected": [
        {
            "package": {"ecosystem": "PyPI", "name": "Starlette"},
            "ranges": [
                {
                    "type": "ECOSYSTEM",
                    "events": [
                        {"introduced": "0"},
                        {"fixed": "0.40.0"},
                        {"introduced": "0.41.0"},
                        {"fixed": "0.47.1"},
                    ],
                }
            ],
        },
        {
            "package": {"ecosystem": "npm", "name": "starlette"},
            "ranges": [{"type": "SEMVER", "events": [{"fixed": "9.9.9"}]}],
        },
    ],
    "database_specific": {"severity": "MODERATE"},
    "references": [{"type": "ADVISORY", "url": "https://example.com/a"}],
}


class SeverityTest(unittest.TestCase):
    def test_cvss3_base_scores(self):
        self.assertEqual(
            cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"), 9.8
        )
        self.assertEqual(
            cvss3_score("CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"), 7.5
        )
        self.assertEqual(
            cvss3_score("CVSS:3.1/AV:N/AC:L/PR:L/UI:N/S:C/C:L/I:L/A:N"), 6.4
        )
        self.assertEqual(
            cvss3_score("CVSS:3.0/AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:N"), 0.0
        )
        self.assertIsNone(cvss3_score("CVSS:4.0/AV:N/AC:L/AT:N"))
        self.assertIsNone(cvss3_score("CVSS:3.1/AV:N"))

    def test_levels(self):
        self.assertEqual(level_of(9.1), "critical")
        self.assertEqual(level_of(7.0), "high")
        self.assertEqual(level_of(5.3), "medium")
        self.assertEqual(level_of(3.1), "low")
        self.assertEqual(level_of(None), "unknown")

    def test_database_rating_wins_over_the_score(self):
        found = advisory(RECORD, package("PyPI", "starlette", "0.38.2"))

        self.assertEqual(found.severity, "medium")
        self.assertEqual(found.score, 7.5)

    def test_score_band_without_a_rating(self):
        record = {**RECORD, "database_specific": {}}

        self.assertEqual(
            advisory(record, package("PyPI", "starlette", "0.38.2")).severity, "high"
        )
        self.assertEqual(
            advisory({"id": "X-1"}, package("PyPI", "a", "1")).severity, "unknown"
        )


class FixTest(unittest.TestCase):
    def test_first_fix_of_the_range_holding_the_version(self):
        early = advisory(RECORD, package("PyPI", "starlette", "0.38.2"))
        late = advisory(RECORD, package("PyPI", "starlette", "0.45.0"))

        self.assertEqual(early.fix, "0.40.0")
        self.assertEqual(late.fix, "0.47.1")
        self.assertEqual(early.fixed, ("0.40.0", "0.47.1"))

    def test_no_fix(self):
        record = {
            "id": "X",
            "affected": [
                {
                    "package": {"ecosystem": "npm", "name": "image-size"},
                    "ranges": [{"type": "SEMVER", "events": [{"introduced": "0"}]}],
                }
            ],
        }

        self.assertIsNone(advisory(record, package("npm", "image-size", "1.1.1")).fix)

    def test_version_order(self):
        self.assertLess(compare("1.0.0-rc1", "1.0.0"), 0)
        self.assertLess(compare("0.9.0", "0.10.0"), 0)
        self.assertLess(compare("2.0rc1", "2.0"), 0)
        self.assertLess(compare("1.0", "1.0.1"), 0)
        self.assertEqual(compare("v1.2.3", "1.2.3"), 0)


class IdentityTest(unittest.TestCase):
    def test_cve_names_the_flaw(self):
        found = advisory(RECORD, package("PyPI", "starlette", "0.38.2"))

        self.assertEqual(found.id, "CVE-2026-40112")
        self.assertEqual(found.osv_id, "GHSA-f96h-pmfr-66vw")
        self.assertEqual(found.aliases, ("GHSA-f96h-pmfr-66vw", "PYSEC-2026-1"))
        self.assertEqual(
            found.references[0], "https://osv.dev/vulnerability/GHSA-f96h-pmfr-66vw"
        )
        self.assertEqual(display_id({"id": "RUSTSEC-1"}), "RUSTSEC-1")

    def test_names_for_osv(self):
        self.assertEqual(package("PyPI", "Py_JWT", "1").name, "py-jwt")
        self.assertEqual(
            package("SwiftURL", "https://github.com/apple/swift-nio.git", "2").name,
            "github.com/apple/swift-nio",
        )
        self.assertEqual(package("Go", "x/y", "v1.2.3+incompatible").version, "1.2.3")


class FakeCall:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url, body))

        return self.answers(method, url, body)


class OsvClientTest(unittest.TestCase):
    def test_querybatch_pages_and_details(self):
        def answers(method, url, body):
            if url.endswith("/v1/querybatch"):
                query = body["queries"][0]

                if query.get("page_token"):
                    return {"results": [{"vulns": [{"id": "B"}]}]}

                return {
                    "results": [
                        {
                            "vulns": [{"id": "A", "modified": "m"}],
                            "next_page_token": "t",
                        },
                        {},
                    ]
                }

            return {"id": url.rsplit("/", 1)[-1]}

        call = FakeCall(answers)
        client = OsvClient(call=call)
        hits = client.query(
            [package("PyPI", "starlette", "0.38.2"), package("npm", "axios", "1.6.8")]
        )

        self.assertEqual([h.id for h in hits[0]], ["A", "B"])
        self.assertEqual(hits[1], [])
        self.assertEqual(
            call.calls[0][2]["queries"][0],
            {
                "package": {"name": "starlette", "ecosystem": "PyPI"},
                "version": "0.38.2",
            },
        )
        self.assertEqual(client.vuln("GHSA-x/y")["id"], "GHSA-x%2Fy")

    def test_every_ecosystem_is_queried_by_the_name_osv_knows(self):
        packages = [
            package("Go", "github.com/gin-gonic/gin", "v1.9.1"),
            package("crates.io", "serde", "1.0.188"),
            package("Packagist", "laravel/framework", "v10.48.2"),
            package("RubyGems", "rails", "7.1.3"),
            package("Maven", "org.apache.logging.log4j:log4j-core", "2.14.1"),
            package("NuGet", "Newtonsoft.Json", "13.0.1"),
            package("Hex", "phoenix", "1.7.10"),
            package("SwiftURL", "https://github.com/apple/swift-nio.git", "2.62.0"),
        ]
        call = FakeCall(lambda m, u, b: {"results": [{} for _ in b["queries"]]})
        OsvClient(call=call).query(packages)

        self.assertEqual(
            [
                (q["package"]["ecosystem"], q["package"]["name"], q["version"])
                for q in call.calls[0][2]["queries"]
            ],
            [
                ("Go", "github.com/gin-gonic/gin", "1.9.1"),
                ("crates.io", "serde", "1.0.188"),
                ("Packagist", "laravel/framework", "10.48.2"),
                ("RubyGems", "rails", "7.1.3"),
                ("Maven", "org.apache.logging.log4j:log4j-core", "2.14.1"),
                ("NuGet", "Newtonsoft.Json", "13.0.1"),
                ("Hex", "phoenix", "1.7.10"),
                ("SwiftURL", "github.com/apple/swift-nio", "2.62.0"),
            ],
        )

    def test_batches_of_a_thousand(self):
        call = FakeCall(lambda m, u, b: {"results": [{} for _ in b["queries"]]})
        OsvClient(call=call).query([package("npm", f"p{i}", "1") for i in range(1500)])

        self.assertEqual([len(c[2]["queries"]) for c in call.calls], [1000, 500])


class FakeReader:
    def __init__(self, files):
        self.files = files
        self.reads = []

    def listing(self, repo, ref, path):
        prefix = f"{path}/" if path else ""

        return [
            p
            for (r, p) in self.files
            if r == ref and p.startswith(prefix) and "/" not in p[len(prefix) :]
        ]

    def file(self, repo, ref, path):
        self.reads.append((ref, path))

        return self.files.get((ref, path))


class ScannerTest(unittest.TestCase):
    def test_reads_lockfiles_at_a_ref_and_matches_osv(self):
        lock = '{"lockfileVersion": 3, "packages": {"": {"dependencies": {"axios": "1"}}, "node_modules/axios": {"version": "1.6.8"}}}'
        reader = FakeReader(
            {
                ("v1.0.0", "README.md"): "x",
                ("v1.0.0", "web/package-lock.json"): lock,
                ("v1.0.0", "web/package.json"): "{}",
                ("v1.0.0", "requirements.txt"): "django==4.2.1\n",
            }
        )
        inventory = Scanner(reader, "acme/app").inventory("v1.0.0", ("", "web"))

        self.assertEqual(
            inventory.lockfiles, ("requirements.txt", "web/package-lock.json")
        )
        self.assertEqual({p.name for p in inventory.packages}, {"django", "axios"})
        self.assertNotIn(("v1.0.0", "README.md"), reader.reads)

        record = {
            "id": "GHSA-1",
            "affected": [
                {
                    "package": {"ecosystem": "npm", "name": "axios"},
                    "ranges": [
                        {
                            "type": "SEMVER",
                            "events": [{"introduced": "0"}, {"fixed": "1.21.0"}],
                        }
                    ],
                }
            ],
        }
        call = FakeCall(
            lambda m, u, b: (
                {
                    "results": [
                        {"vulns": [{"id": "GHSA-1"}]}
                        if q["package"]["name"] == "axios"
                        else {}
                        for q in b["queries"]
                    ]
                }
                if m == "POST"
                else record
            )
        )
        cached = []
        found = findings(
            inventory.packages, OsvClient(call=call), lambda hit: cached.append(hit.id)
        )

        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].package.name, "axios")
        self.assertEqual(found[0].advisory.fix, "1.21.0")
        self.assertEqual(cached, ["GHSA-1"])


if __name__ == "__main__":
    unittest.main()


class MajorLineTest(unittest.TestCase):
    def test_major_or_zero_minor(self):
        from action_platform.core.vulnerabilities.packages import major_line

        self.assertEqual(major_line("1.1.11"), (1,))
        self.assertEqual(major_line("v2.0.1"), (2,))
        self.assertEqual(major_line("0.8.4"), (0, 8))
        self.assertEqual(major_line("3"), (3,))
