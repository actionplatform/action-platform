"""action_platform.core.target_edit — the short form and `[[deploy.targets]]` edited without changing what a target does."""

from __future__ import annotations

import unittest

import tomllib

from action_platform.core.exception import ConfigError
from action_platform.core.manifest.manifest import dump_toml
from action_platform.core.target_edit import (
    drop_target,
    entry_of,
    legacy_to_list,
    list_to_legacy,
    overlaps,
    put_target,
    validate,
)
from action_platform.core.targets import parse_targets

LEGACY = {"target": "aws/lambda", "region": "us-east-1"}
PYPI = entry_of(
    "pypi", "pypi", "github_actions", ["prod"], options={"workflow": "publish.yml"}
)


def behaviour(deploy: dict) -> list[tuple]:
    return [
        (t.name, t.kind, t.run_by, t.stages, t.options) for t in parse_targets(deploy)
    ]


class EntryTest(unittest.TestCase):
    def test_defaults_and_empty_values_are_left_out(self):
        self.assertEqual(
            entry_of("", "aws/lambda"), {"name": "aws/lambda", "kind": "aws/lambda"}
        )
        self.assertEqual(
            entry_of(
                "pypi",
                "pypi",
                "github_actions",
                ["prod", "prod", ""],
                options={"workflow": "p.yml", "job": "", "kind": "x", "package": None},
            ),
            {
                "name": "pypi",
                "kind": "pypi",
                "run_by": "github_actions",
                "stages": ["prod"],
                "workflow": "p.yml",
            },
        )

    def test_a_kind_is_required(self):
        with self.assertRaises(ConfigError):
            entry_of("x", " ")


class RoundTripTest(unittest.TestCase):
    def test_legacy_becomes_a_list_with_the_same_behaviour(self):
        listed = legacy_to_list(LEGACY)

        self.assertNotIn("target", listed)
        self.assertNotIn("region", listed)
        self.assertEqual(behaviour(listed), behaviour(LEGACY))

    def test_a_list_of_one_plain_target_goes_back_to_the_short_form(self):
        self.assertEqual(list_to_legacy(legacy_to_list(LEGACY)), LEGACY)

    def test_a_target_with_scopes_or_a_runner_stays_a_list(self):
        deploy = {"targets": [entry_of("a", "a", stages=["dev"])]}
        self.assertEqual(list_to_legacy(deploy), deploy)
        deploy = {
            "targets": [
                entry_of("a", "a", "github_actions", options={"workflow": "w.yml"})
            ]
        }
        self.assertEqual(list_to_legacy(deploy), deploy)

    def test_the_overlay_mark_follows_the_kinds_that_have_one(self):
        marked = legacy_to_list(LEGACY, overlaid=["aws/lambda"])
        self.assertTrue(marked["targets"][0]["overlay"])
        self.assertEqual(behaviour(marked), behaviour(LEGACY))
        self.assertNotIn("overlay", legacy_to_list(LEGACY)["targets"][0])

    def test_the_result_is_valid_toml_that_parses_back(self):
        deploy = put_target(LEGACY, PYPI, scopes=["dev", "prod"])
        parsed = tomllib.loads(dump_toml({"deploy": deploy}))["deploy"]

        self.assertEqual(behaviour(parsed), behaviour(deploy))


class PutTest(unittest.TestCase):
    def test_a_first_target_on_an_empty_deploy(self):
        self.assertEqual(
            put_target({}, entry_of("aws/lambda", "aws/lambda")),
            {"target": "aws/lambda"},
        )

    def test_the_second_target_converts_the_legacy_one(self):
        deploy = put_target(LEGACY, PYPI, scopes=["dev", "prod"])

        self.assertNotIn("target", deploy)
        self.assertEqual(
            [(t.name, t.run_by, t.stages) for t in parse_targets(deploy)],
            [("aws/lambda", "platform", ()), ("pypi", "github_actions", ("prod",))],
        )
        self.assertEqual(behaviour(deploy)[0], behaviour(LEGACY)[0])

    def test_edit_in_place_keeps_order_and_renames(self):
        deploy = put_target(LEGACY, PYPI)
        edited = put_target(
            deploy,
            entry_of(
                "publish",
                "pypi",
                "github_actions",
                ["dev"],
                options={"workflow": "w.yml"},
            ),
            replacing="pypi",
        )

        self.assertEqual(
            [t.name for t in parse_targets(edited)], ["aws/lambda", "publish"]
        )
        self.assertEqual(parse_targets(edited)[1].stages, ("dev",))

    def test_editing_the_only_legacy_target(self):
        edited = put_target(
            LEGACY,
            entry_of(
                "aws/lambda",
                "aws/lambda",
                stages=["prod"],
                options={"region": "eu-west-1"},
            ),
            replacing="aws/lambda",
        )

        self.assertEqual(
            behaviour(edited),
            [
                (
                    "aws/lambda",
                    "aws/lambda",
                    "platform",
                    ("prod",),
                    {"region": "eu-west-1"},
                )
            ],
        )

    def test_an_edit_keeps_the_overlay_mark_of_the_same_kind(self):
        deploy = put_target(legacy_to_list(LEGACY, ["aws/lambda"]), PYPI)
        edited = put_target(
            deploy,
            entry_of("aws/lambda", "aws/lambda", stages=["dev"]),
            replacing="aws/lambda",
        )

        self.assertTrue(edited["targets"][0]["overlay"])

    def test_refusals(self):
        with self.assertRaisesRegex(ConfigError, "exists"):
            put_target(LEGACY, entry_of("aws/lambda", "aws/lambda"))

        with self.assertRaisesRegex(ConfigError, "no deploy target named"):
            put_target(LEGACY, PYPI, replacing="nope")

        with self.assertRaisesRegex(ConfigError, "does not have"):
            put_target(LEGACY, entry_of("x", "pypi", stages=["qa"]), scopes=["dev"])


class RemoveTest(unittest.TestCase):
    def test_removing_the_second_returns_to_the_short_form(self):
        deploy = put_target(LEGACY, PYPI)

        self.assertEqual(drop_target(deploy, "pypi"), LEGACY)

    def test_removing_the_only_target_empties_deploy(self):
        self.assertEqual(drop_target(LEGACY, "aws/lambda"), {})
        self.assertEqual(drop_target({"targets": [PYPI], "x": 1}, "pypi"), {"x": 1})

    def test_removing_what_is_not_there(self):
        with self.assertRaisesRegex(ConfigError, "targets: aws/lambda"):
            drop_target(LEGACY, "pypi")


class ValidateTest(unittest.TestCase):
    def test_a_dispatched_run_names_its_workflow_or_job(self):
        with self.assertRaisesRegex(ConfigError, "workflow"):
            validate({"targets": [entry_of("p", "pypi", "github_actions")]})

        with self.assertRaisesRegex(ConfigError, "version_parameter"):
            validate(
                {
                    "targets": [
                        entry_of(
                            "d",
                            "docker",
                            "jenkins",
                            observe=False,
                            options={"job": "team/app"},
                        )
                    ]
                }
            )

        validate(
            {
                "targets": [
                    entry_of(
                        "d",
                        "docker",
                        "jenkins",
                        observe=False,
                        options={"job": "team/app", "version_parameter": "TAG"},
                    )
                ]
            }
        )

    def test_a_manual_target_needs_nothing(self):
        validate({"targets": [entry_of("m", "pypi", "manual")]})

    def test_two_platform_targets_of_one_kind_cannot_share_a_scope(self):
        two = {
            "targets": [
                entry_of("a", "aws/lambda", stages=["dev", "prod"]),
                entry_of("b", "aws/lambda", stages=["prod"]),
            ]
        }

        with self.assertRaisesRegex(ConfigError, "both serve prod"):
            validate(two, ["dev", "prod"])

        everywhere = {
            "targets": [
                entry_of("a", "aws/lambda"),
                entry_of("b", "aws/lambda", stages=["dev"]),
            ]
        }

        with self.assertRaisesRegex(ConfigError, "dev"):
            validate(everywhere, ["dev", "prod"])

        with self.assertRaises(ConfigError):
            validate(
                {"targets": [entry_of("a", "aws/lambda"), entry_of("b", "aws/lambda")]}
            )

    def test_disjoint_scopes_and_different_kinds_may_overlap(self):
        validate(
            {
                "targets": [
                    entry_of("a", "aws/lambda", stages=["dev"]),
                    entry_of("b", "aws/lambda", stages=["prod"]),
                ]
            },
            ["dev", "prod"],
        )
        validate({"targets": [entry_of("a", "aws/lambda"), PYPI]}, ["dev", "prod"])

    def test_overlaps_lists_who_serves_each_scope(self):
        specs = validate({"targets": [entry_of("a", "aws/lambda"), PYPI]})

        self.assertEqual(
            overlaps(specs, ["dev", "prod"]), {"dev": ["a"], "prod": ["a", "pypi"]}
        )
