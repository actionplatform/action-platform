import time
import unittest

from action_platform.core.service_access import AccessError
from action_platform.providers.access.github.checks import Org
from action_platform.testing.github import FakeGitHub

CLASSIC = {
    "url": "https://api.github.com/repos/acme/api/branches/main/protection",
    "required_status_checks": {
        "strict": True,
        "contexts": ["build"],
        "checks": [{"context": "build", "app_id": 15368}],
    },
    "enforce_admins": {"enabled": True},
    "required_pull_request_reviews": {
        "dismiss_stale_reviews": True,
        "require_code_owner_reviews": False,
        "required_approving_review_count": 2,
    },
    "required_linear_history": {"enabled": False},
    "allow_force_pushes": {"enabled": False},
    "allow_deletions": {"enabled": False},
}


class Protection(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()
        self.org = Org(self.github, "acme")

    def one(self, name="api"):
        return next(r for r in self.org.branch_protection().repos if r.repo == name)

    def test_an_unprotected_branch_says_so(self):
        self.github.repo("api")

        r = self.one()

        self.assertIs(r.protected, False)
        self.assertEqual(r.required_reviews, 0)
        self.assertEqual(r.required_status_checks, [])
        self.assertIs(r.force_pushes_allowed, True)
        self.assertEqual(r.note, "")

    def test_a_protection_rule_is_read(self):
        self.github.repo("api")
        self.github.protection["api"] = CLASSIC

        r = self.one()

        self.assertIs(r.protected, True)
        self.assertEqual(r.required_reviews, 2)
        self.assertEqual(r.required_status_checks, ["build"])
        self.assertIs(r.force_pushes_allowed, False)

    def test_force_pushes_enabled_on_a_protection_rule(self):
        self.github.repo("api")
        self.github.protection["api"] = {
            **CLASSIC,
            "allow_force_pushes": {"enabled": True},
        }

        self.assertIs(self.one().force_pushes_allowed, True)

    def test_a_ruleset_protects_without_a_rule(self):
        self.github.repo("api")
        self.github.rules["api"] = [
            {
                "type": "pull_request",
                "parameters": {"required_approving_review_count": 1},
                "ruleset_source_type": "Repository",
                "ruleset_source": "acme/api",
                "ruleset_id": 4898070,
            },
            {
                "type": "required_status_checks",
                "parameters": {
                    "required_status_checks": [{"context": "lint", "integration_id": 1}]
                },
            },
            {"type": "non_fast_forward"},
        ]

        r = self.one()

        self.assertIs(r.protected, True)
        self.assertEqual(
            r.rule_types, ["non_fast_forward", "pull_request", "required_status_checks"]
        )
        self.assertEqual(r.required_reviews, 1)
        self.assertEqual(r.required_status_checks, ["lint"])
        self.assertIs(r.force_pushes_allowed, False)

    def test_rule_and_ruleset_add_up(self):
        self.github.repo("api")
        self.github.protection["api"] = CLASSIC
        self.github.rules["api"] = [
            {
                "type": "pull_request",
                "parameters": {"required_approving_review_count": 3},
            },
            {
                "type": "required_status_checks",
                "parameters": {"required_status_checks": [{"context": "lint"}]},
            },
        ]

        r = self.one()

        self.assertEqual(r.required_reviews, 3)
        self.assertEqual(r.required_status_checks, ["build", "lint"])

    def test_a_repository_the_plan_hides_is_noted_not_guessed(self):
        self.github.repo("api")
        self.github.repo("private", private=True, visibility="private")
        self.github.denied.add("private")

        r = self.one("private")

        self.assertIsNone(r.protected)
        self.assertIsNone(r.required_reviews)
        self.assertIsNone(r.force_pushes_allowed)
        self.assertIn("403", r.note)
        self.assertEqual(self.one("api").note, "")

    def test_one_repository(self):
        self.github.repo("api")
        self.github.repo("site")

        out = self.org.branch_protection("site")

        self.assertEqual([r.repo for r in out.repos], ["site"])

    def test_an_unknown_repository_is_an_error(self):
        with self.assertRaisesRegex(AccessError, "answered 404"):
            self.org.branch_protection("nope")

    def test_reads_only(self):
        self.github.repo("api")
        self.org.branch_protection()
        self.org.repo_settings()

        self.assertEqual(self.github.writes(), [])

    def test_every_page_is_read(self):
        self.github.page = 2

        for n in range(5):
            self.github.repo(f"r{n}")

        self.assertEqual(len(self.org.branch_protection().repos), 5)


class Settings(unittest.TestCase):
    def setUp(self):
        self.github = FakeGitHub()
        self.org = Org(self.github, "acme")

    def test_settings_come_from_the_full_record(self):
        self.github.repo(
            "api",
            delete_branch_on_merge=True,
            allow_auto_merge=True,
            security_and_analysis={
                "dependabot_security_updates": {"status": "enabled"},
                "secret_scanning": {"status": "enabled"},
                "secret_scanning_push_protection": {"status": "disabled"},
            },
        )
        self.github.alerts["api"] = True

        r = self.org.repo_settings().repos[0]

        self.assertEqual(
            (r.repo, r.visibility, r.default_branch, r.archived),
            ("api", "public", "main", False),
        )
        self.assertIs(r.delete_branch_on_merge, True)
        self.assertIs(r.allow_auto_merge, True)
        self.assertEqual(r.secret_scanning, "enabled")
        self.assertEqual(r.secret_scanning_push_protection, "disabled")
        self.assertEqual(r.dependabot_security_updates, "enabled")
        self.assertIs(r.dependabot_alerts, True)

    def test_disabled_alerts_are_false(self):
        self.github.repo("api")

        self.assertIs(self.org.repo_settings().repos[0].dependabot_alerts, False)

    def test_what_the_token_cannot_see_is_null(self):
        doc = self.github.repo("api", visibility="private", private=True)
        del doc["security_and_analysis"]

        r = self.org.repo_settings().repos[0]

        self.assertEqual(r.visibility, "private")
        self.assertIsNone(r.secret_scanning)
        self.assertIsNone(r.dependabot_security_updates)

    def test_one_repository(self):
        self.github.repo("api")
        self.github.repo("site")

        self.assertEqual(
            [r.repo for r in self.org.repo_settings("site").repos], ["site"]
        )


class ChangeSettings(unittest.TestCase):
    def setUp(self):
        from action_platform.providers.access.github import RepoSettingsChange

        self.github = FakeGitHub()
        self.github.repo("api")
        self.github.repo("web", delete_branch_on_merge=True)
        self.github.repo("old", archived=True)
        self.org = Org(self.github, "acme")
        self.change = RepoSettingsChange(delete_branch_on_merge=True)

    def test_the_plan_lists_what_differs_and_reads_only(self):
        plan = self.org.plan_repo_settings(self.change)

        self.assertEqual([r.repo for r in plan.repos], ["api"])
        self.assertEqual(plan.repos[0].before, {"delete_branch_on_merge": False})
        self.assertEqual(plan.repos[0].after, {"delete_branch_on_merge": True})
        self.assertEqual(plan.skipped, {"old": "archived"})
        self.assertFalse(plan.apply)
        self.assertEqual(self.github.writes(), [])

    def test_setting_writes_only_what_differs(self):
        plan = self.org.set_repo_settings(self.change)

        self.assertTrue(plan.apply)
        self.assertTrue(plan.applied)
        self.assertEqual(
            self.github.writes(),
            [("PATCH", "repos/acme/api", {"delete_branch_on_merge": True})],
        )
        self.assertTrue(self.github.documents["api"]["delete_branch_on_merge"])
        self.assertEqual(self.org.plan_repo_settings(self.change).repos, [])

    def test_a_refusal_is_reported_per_repository(self):
        self.github.denied.add("api")

        plan = self.org.set_repo_settings(self.change)

        self.assertFalse(plan.applied)
        self.assertIn("403", plan.errors["api"])

    def test_a_field_left_out_is_not_touched(self):
        from action_platform.providers.access.github import RepoSettingsChange

        plan = self.org.set_repo_settings(RepoSettingsChange(allow_auto_merge=True))

        self.assertEqual({r.repo for r in plan.repos}, {"api", "web"})
        self.assertFalse(self.github.documents["api"]["delete_branch_on_merge"])
        self.assertTrue(self.github.documents["api"]["allow_auto_merge"])

    def test_one_repository_only(self):
        plan = self.org.plan_repo_settings(self.change, "api")

        self.assertEqual([r.repo for r in plan.repos], ["api"])


class SlowGitHub(FakeGitHub):
    def send(self, method, path, body=None, query=None, form=None):
        time.sleep(DELAY)

        return super().send(method, path, body, query, form)


DELAY = 0.05
REPOS = 16


class Concurrency(unittest.TestCase):
    def setUp(self):
        self.github = SlowGitHub()

        for n in range(REPOS):
            self.github.repo(f"r{n:02}")

        self.org = Org(self.github, "acme")

    def timed(self, read):
        started = time.monotonic()
        out = read()

        return out, time.monotonic() - started

    def test_branch_protection_reads_repositories_at_once_in_order(self):
        out, took = self.timed(self.org.branch_protection)

        self.assertEqual(
            [r.repo for r in out.repos], [f"r{n:02}" for n in range(REPOS)]
        )
        self.assertLess(took, REPOS * 2 * DELAY / 2)

    def test_repo_settings_reads_repositories_at_once_in_order(self):
        out, took = self.timed(self.org.repo_settings)

        self.assertEqual(
            [r.repo for r in out.repos], [f"r{n:02}" for n in range(REPOS)]
        )
        self.assertLess(took, REPOS * 2 * DELAY / 2)

    def test_one_repository_reads_its_record_once(self):
        self.org.repo_settings("r03")

        self.assertEqual(
            [c[1] for c in self.github.calls if c[1].endswith("/r03")],
            ["repos/acme/r03"],
        )
