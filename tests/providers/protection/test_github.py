"""action_platform.providers.protection.github — rulesets as the REST API documents them, applied, read back and compared."""

from __future__ import annotations

import unittest

from action_platform.core.flow.protection import (
    BRANCH_DELETION_OPEN,
    CHECK,
    INACTIVE,
    NATIVE,
    Identity,
    Policy,
)
from action_platform.providers.protection.github import (
    HEAD_DELETION_EXPOSED,
    HEAD_DELETION_OFF,
    NAMES_RULESET,
    PLAN_UNAVAILABLE,
    RELEASES_RULESET,
    RULESET,
    GithubProtection,
)
from action_platform.testing.hosts import FakeHost, refused

APP = Identity("github_app", "4242", "action-platform")
REPO = "acme/orders"
BASE = f"/repos/{REPO}"


def policy(**kw) -> Policy:
    return Policy(
        branches=kw.get("branches", ("main", "develop")),
        checks=kw.get("checks", ("gitflow", "conventional-commit", "jenkins/ci")),
        identity=kw.get("identity", APP),
    )


class GithubSimulator:
    """Rulesets kept in memory the way the repository rulesets endpoints keep them."""

    def __init__(self, plan: str = "team") -> None:
        self.rulesets: dict[int, dict] = {}
        self.host = FakeHost(
            {
                ("GET", f"{BASE}/rulesets?includes_parents=false"): lambda _: [
                    {"id": i, "name": r["name"], "source_type": "Repository"}
                    for i, r in self.rulesets.items()
                ],
                ("POST", f"{BASE}/rulesets"): self.create,
                ("GET", BASE): {"owner": {"login": "acme", "type": "Organization"}},
                ("GET", "/orgs/acme"): {"plan": {"name": plan}},
            }
        )

    def named(self, name: str) -> dict:
        return next(r for r in self.rulesets.values() if r["name"] == name)

    def create(self, body: dict) -> dict:
        id = len(self.rulesets) + 1
        self.rulesets[id] = {"id": id, "source_type": "Repository", **body}
        self.host.routes[("GET", f"{BASE}/rulesets/{id}")] = lambda _: self.rulesets[id]
        self.host.routes[("PUT", f"{BASE}/rulesets/{id}")] = lambda b: self.rulesets[
            id
        ].update(b)
        self.host.routes[("GET", f"{BASE}/rulesets/{id}/history?per_page=1")] = [
            {"version_id": 2, "actor": {"id": 77, "type": "User"}}
        ]

        return self.rulesets[id]


class ApplyTest(unittest.TestCase):
    def test_creates_one_ruleset_with_the_documented_rules(self):
        sim = GithubSimulator()
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        ((path, body), _) = sim.host.sent("POST")
        self.assertEqual(path, f"{BASE}/rulesets")
        self.assertEqual(body["name"], RULESET)
        self.assertEqual(body["enforcement"], "active")
        self.assertEqual(
            body["bypass_actors"],
            [{"actor_id": 4242, "actor_type": "Integration", "bypass_mode": "always"}],
        )
        self.assertEqual(
            body["conditions"]["ref_name"]["include"],
            ["refs/heads/main", "refs/heads/develop"],
        )
        types = [r["type"] for r in body["rules"]]
        self.assertEqual(
            types,
            ["deletion", "non_fast_forward", "pull_request", "required_status_checks"],
        )
        pull = body["rules"][2]["parameters"]
        self.assertEqual(pull["required_approving_review_count"], 0)
        self.assertEqual(
            set(pull),
            {
                "required_approving_review_count",
                "dismiss_stale_reviews_on_push",
                "require_code_owner_review",
                "require_last_push_approval",
                "required_review_thread_resolution",
            },
        )
        self.assertEqual(
            body["rules"][3]["parameters"]["required_status_checks"],
            [
                {"context": "gitflow"},
                {"context": "conventional-commit"},
                {"context": "jenkins/ci"},
            ],
        )
        self.assertTrue(state.active)
        self.assertEqual(state.drift, [])
        modes = {r.rule: r.mode for r in state.rules}
        self.assertEqual(modes["direct_push"], NATIVE)
        self.assertEqual(modes["required_checks"], NATIVE)
        self.assertEqual(modes["branch_names"], CHECK)
        self.assertEqual(modes["commit_messages"], CHECK)
        self.assertEqual(state.bypass, "GitHub App action-platform")

    def test_enterprise_adds_the_names_ruleset(self):
        sim = GithubSimulator(plan="enterprise")
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        names = [b["name"] for _, b in sim.host.sent("POST")]
        self.assertEqual(names, [RULESET, RELEASES_RULESET, NAMES_RULESET])
        named = sim.named(NAMES_RULESET)
        rules = {r["type"]: r["parameters"] for r in named["rules"]}
        self.assertEqual(rules["branch_name_pattern"]["operator"], "regex")
        self.assertEqual(named["conditions"]["ref_name"]["include"], ["~ALL"])
        self.assertEqual(state.rule("branch_names").mode, NATIVE)
        self.assertEqual(state.rule("commit_messages").mode, NATIVE)

    def test_no_checks_skips_the_status_rule(self):
        sim = GithubSimulator()
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(
            policy(checks=())
        )

        self.assertNotIn(
            "required_status_checks", [r["type"] for r in sim.rulesets[1]["rules"]]
        )
        self.assertEqual(state.rule("required_checks").mode, INACTIVE)
        self.assertEqual(state.rule("branch_names").mode, INACTIVE)

    def test_existing_ruleset_is_replaced_not_duplicated(self):
        sim = GithubSimulator()
        provider = GithubProtection(REPO, "t", app=APP, send=sim.host)
        provider.apply(policy())
        provider.apply(policy())

        self.assertEqual(len(sim.host.sent("POST")), 2)
        self.assertEqual(len(sim.host.sent("PUT")), 2)

    def test_release_branches_are_locked_to_the_app(self):
        sim = GithubSimulator()
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        releases = sim.named(RELEASES_RULESET)
        self.assertEqual(releases["enforcement"], "active")
        self.assertEqual(
            releases["conditions"]["ref_name"],
            {"include": ["refs/heads/release/**"], "exclude": []},
        )
        self.assertEqual(
            releases["rules"],
            [
                {"type": "creation"},
                {"type": "update"},
                {"type": "deletion"},
                {"type": "non_fast_forward"},
            ],
        )
        self.assertEqual(
            releases["bypass_actors"],
            [{"actor_id": 4242, "actor_type": "Integration", "bypass_mode": "always"}],
        )
        self.assertEqual(state.rule("release_branches").mode, NATIVE)
        self.assertIn("release/**", state.rule("release_branches").detail)
        self.assertIn("GitHub App", state.rule("release_branches").detail)
        self.assertEqual(state.drift, [])

    def test_only_release_branches_restrict_creation_and_update(self):
        sim = GithubSimulator()
        GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        def having(kind: str) -> list[str]:
            return [
                ruleset["name"]
                for ruleset in sim.rulesets.values()
                if any(r["type"] == kind for r in ruleset["rules"])
            ]

        self.assertEqual(having("creation"), [RELEASES_RULESET])
        self.assertEqual(having("update"), [RELEASES_RULESET])
        self.assertEqual(having("deletion"), [RULESET, RELEASES_RULESET])
        includes = [
            ref
            for ruleset in sim.rulesets.values()
            for ref in ruleset["conditions"]["ref_name"]["include"]
        ]
        self.assertFalse(any("hotfix" in ref for ref in includes))

    def test_branch_deletion_is_inactive_with_the_reason(self):
        sim = GithubSimulator()
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        self.assertEqual(state.rule("branch_deletion").mode, INACTIVE)
        self.assertEqual(state.rule("branch_deletion").detail, BRANCH_DELETION_OPEN)
        self.assertEqual(state.rule("deletion").mode, NATIVE)

    def test_a_refused_releases_ruleset_keeps_the_main_one(self):
        sim = GithubSimulator()
        create = sim.create

        def post(body: dict) -> dict:
            if body["name"] == RELEASES_RULESET:
                raise refused(422, "Validation Failed")

            return create(body)

        sim.host.routes[("POST", f"{BASE}/rulesets")] = post
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        self.assertIsNone(state.error)
        self.assertTrue(state.active)
        self.assertEqual(state.rule("direct_push").mode, NATIVE)
        self.assertEqual(state.rule("release_branches").mode, INACTIVE)
        self.assertEqual(state.drift, [f"ruleset `{RELEASES_RULESET}` missing"])

    def test_without_the_platform_identity_nothing_is_sent(self):
        sim = GithubSimulator()
        state = GithubProtection(REPO, "t", send=sim.host).apply(policy(identity=None))

        self.assertEqual(sim.host.calls, [])
        self.assertFalse(state.active)
        self.assertIn("GitHub App", state.error)

    def test_plan_refusal_is_the_reason_shown(self):
        sim = GithubSimulator()
        sim.host.routes[("GET", f"{BASE}/rulesets?includes_parents=false")] = refused(
            403,
            "Upgrade to GitHub Pro or make this repository public to enable this feature.",
        )
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        self.assertFalse(state.active)
        self.assertEqual(state.unavailable, "plan")
        self.assertEqual(state.error, PLAN_UNAVAILABLE)
        self.assertEqual(state.signature, "public:team")
        self.assertTrue(all(r.mode == INACTIVE for r in state.rules))

    def test_another_403_is_not_a_plan_limit(self):
        sim = GithubSimulator()
        sim.host.routes[("GET", f"{BASE}/rulesets?includes_parents=false")] = refused(
            403, "Resource not accessible by integration"
        )
        state = GithubProtection(REPO, "t", app=APP, send=sim.host).apply(policy())

        self.assertIsNone(state.unavailable)
        self.assertIn("Resource not accessible", state.error)

    def test_the_signature_reads_visibility_and_plan_in_two_gets(self):
        sim = GithubSimulator(plan="free")
        sim.host.routes[("GET", BASE)] = {
            "private": True,
            "owner": {"login": "acme", "type": "Organization"},
        }
        provider = GithubProtection(REPO, "t", app=APP, send=sim.host)

        self.assertEqual(provider.signature(), "private:free")
        self.assertEqual(len(sim.host.calls), 2)

        sim.host.routes[("GET", BASE)] = {
            "private": False,
            "owner": {"login": "acme", "type": "Organization"},
        }

        self.assertEqual(provider.signature(), "public:free")


class DriftTest(unittest.TestCase):
    def setUp(self):
        self.sim = GithubSimulator()
        self.provider = GithubProtection(REPO, "t", app=APP, send=self.sim.host)
        self.provider.apply(policy())

    def test_a_human_bypass_and_a_removed_rule_are_drift(self):
        ruleset = self.sim.rulesets[1]
        ruleset["bypass_actors"].append(
            {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}
        )
        ruleset["rules"] = [
            r for r in ruleset["rules"] if r["type"] != "non_fast_forward"
        ]

        state = self.provider.status(policy())

        self.assertIn("bypass granted to RepositoryRole 5", state.drift)
        self.assertIn("rule `non_fast_forward` missing", state.drift)
        self.assertEqual(state.rule("force_push").mode, INACTIVE)
        self.assertEqual(state.changed_by, "User 77")

    def test_a_missing_releases_ruleset_is_drift(self):
        del self.sim.rulesets[2]

        state = self.provider.status(policy())

        self.assertEqual(state.drift, [f"ruleset `{RELEASES_RULESET}` missing"])
        self.assertEqual(state.rule("release_branches").mode, INACTIVE)
        self.assertEqual(state.rule("direct_push").mode, NATIVE)

    def test_a_changed_releases_ruleset_is_drift(self):
        releases = self.sim.named(RELEASES_RULESET)
        releases["rules"] = []
        releases["bypass_actors"].append(
            {"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}
        )
        releases["conditions"]["ref_name"]["include"] = ["refs/heads/hotfix/**"]

        state = self.provider.status(policy())

        for kind in ("creation", "update", "deletion", "non_fast_forward"):
            self.assertIn(f"ruleset `{RELEASES_RULESET}` has no `{kind}`", state.drift)
        self.assertIn(
            f"ruleset `{RELEASES_RULESET}` does not cover release/**", state.drift
        )
        self.assertIn(
            f"ruleset `{RELEASES_RULESET}` bypass differs from the platform's GitHub App",
            state.drift,
        )
        self.assertEqual(state.rule("release_branches").mode, INACTIVE)

    def test_a_release_ruleset_without_creation_is_drift(self):
        releases = self.sim.named(RELEASES_RULESET)
        releases["rules"] = [r for r in releases["rules"] if r["type"] != "creation"]

        state = self.provider.status(policy())

        self.assertEqual(
            state.drift, [f"ruleset `{RELEASES_RULESET}` has no `creation`"]
        )
        self.assertEqual(state.rule("release_branches").mode, INACTIVE)

    def test_drift_on_the_releases_ruleset_is_put_back(self):
        self.sim.named(RELEASES_RULESET)["enforcement"] = "evaluate"

        fixed = self.provider.apply(policy())

        self.assertEqual(fixed.drift, [])
        self.assertEqual(fixed.rule("release_branches").mode, NATIVE)

    def test_disabled_enforcement_turns_every_native_rule_off(self):
        self.sim.rulesets[1]["enforcement"] = "disabled"

        state = self.provider.status(policy())

        self.assertFalse(state.active)
        self.assertIn("ruleset enforcement is disabled", state.drift)

    def test_deleted_ruleset_is_drift_without_an_error(self):
        self.sim.rulesets.clear()

        state = self.provider.status(policy())

        self.assertIsNone(state.error)
        self.assertFalse(state.active)
        self.assertEqual(state.drift, [f"ruleset `{RULESET}` missing"])


class HeadDeletionTest(unittest.TestCase):
    def setUp(self):
        self.sim = GithubSimulator()
        self.settings = {
            "owner": {"login": "acme", "type": "Organization"},
            "delete_branch_on_merge": True,
        }
        self.sim.host.routes[("GET", BASE)] = lambda _: dict(self.settings)
        self.sim.host.routes[("PATCH", BASE)] = self.settings.update
        self.provider = GithubProtection(REPO, "t", app=APP, send=self.sim.host)

    def refuse_rulesets(self):
        self.sim.host.routes[("GET", f"{BASE}/rulesets?includes_parents=false")] = (
            refused(
                403,
                "Upgrade to GitHub Pro or make this repository public to enable this feature.",
            )
        )

    def test_a_plan_without_rulesets_turns_auto_delete_off(self):
        self.refuse_rulesets()
        state = self.provider.apply(policy())

        self.assertEqual(state.unavailable, "plan")
        self.assertFalse(self.settings["delete_branch_on_merge"])
        self.assertEqual(
            state.changes, [HEAD_DELETION_OFF.format(branches="main, develop")]
        )
        self.assertEqual(state.as_dict()["changes"], state.changes)

    def test_an_active_deletion_rule_leaves_auto_delete_on(self):
        state = self.provider.apply(policy())

        self.assertTrue(state.active)
        self.assertEqual(self.sim.host.sent("PATCH"), [])
        self.assertTrue(self.settings["delete_branch_on_merge"])
        self.assertEqual(state.changes, [])

    def test_status_flags_auto_delete_with_an_unprotected_branch(self):
        self.provider.apply(policy())
        self.sim.rulesets[1]["conditions"]["ref_name"]["include"] = ["refs/heads/main"]

        state = self.provider.status(policy())

        self.assertIn(
            HEAD_DELETION_EXPOSED.format(branches="main, develop"), state.drift
        )
        self.assertEqual(self.sim.host.sent("PATCH"), [])

        state = self.provider.apply(policy())

        self.assertEqual(state.rule("deletion").mode, NATIVE)
        self.assertNotIn(
            HEAD_DELETION_EXPOSED.format(branches="main, develop"), state.drift
        )
        self.assertTrue(self.settings["delete_branch_on_merge"])

    def test_status_on_a_plan_without_rulesets_names_the_fix(self):
        self.refuse_rulesets()
        state = self.provider.status(policy())

        self.assertTrue(any("delete_branch_on_merge" in d for d in state.drift))
        self.assertEqual(self.sim.host.sent("PATCH"), [])

    def test_auto_delete_off_raises_no_finding(self):
        self.settings["delete_branch_on_merge"] = False
        self.refuse_rulesets()

        self.assertEqual(self.provider.status(policy()).drift, [])
        self.assertEqual(self.provider.apply(policy()).changes, [])

    def test_a_refused_change_is_drift_with_the_reason(self):
        self.refuse_rulesets()
        self.sim.host.routes[("PATCH", BASE)] = refused(403, "Must have admin rights")
        state = self.provider.apply(policy())

        self.assertTrue(self.settings["delete_branch_on_merge"])
        self.assertEqual(state.changes, [])
        self.assertTrue(any("Must have admin rights" in d for d in state.drift))


class ContextsTest(unittest.TestCase):
    def test_statuses_from_the_ci_origin_on_merged_pull_requests(self):
        host = FakeHost(
            {
                ("GET", f"{BASE}/pulls?state=closed&per_page=20"): [
                    {"merged_at": "2026-11-20T10:00:00Z", "head": {"sha": "a1"}},
                    {"merged_at": None, "head": {"sha": "b2"}},
                ],
                ("GET", f"{BASE}/commits/a1/status"): {
                    "statuses": [
                        {
                            "context": "jenkins/ci",
                            "target_url": "https://jenkins.acme.io/job/x/1/",
                        },
                        {"context": "other", "target_url": "https://ci.example.org/1"},
                    ]
                },
            }
        )

        found = GithubProtection(REPO, "t", app=APP, send=host).contexts(
            "https://jenkins.acme.io"
        )

        self.assertEqual(found, ("jenkins/ci",))


if __name__ == "__main__":
    unittest.main()
