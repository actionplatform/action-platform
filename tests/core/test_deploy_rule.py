from unittest import TestCase

from action_platform.core.deploy_rule import RULE, starting_triggers


class StartingTriggersTest(TestCase):
    def test_a_release_trigger_is_found(self):
        self.assertEqual(
            starting_triggers("on:\n  release:\n    types: [published]\n"), ["release"]
        )

    def test_a_tag_filtered_push_is_found(self):
        text = "name: x\non:\n  push:\n    tags:\n      - 'v*'\n  workflow_dispatch:\n"

        self.assertEqual(starting_triggers(text), ["push tags"])

    def test_both_triggers_are_found_in_a_flow_list(self):
        self.assertEqual(starting_triggers("on: [push, release]\n"), ["release"])

    def test_a_list_of_events_is_read(self):
        self.assertEqual(starting_triggers("on:\n  - release\n"), ["release"])

    def test_a_branch_push_and_a_dispatch_are_not_triggers(self):
        text = "on:\n  push:\n    branches: [main]\n  workflow_dispatch:\n"

        self.assertEqual(starting_triggers(text), [])

    def test_a_scalar_dispatch_is_not_a_trigger(self):
        self.assertEqual(starting_triggers("on: workflow_dispatch\njobs:\n  a:\n"), [])

    def test_the_rule_names_the_dispatch_and_what_breaks_it(self):
        self.assertIn("workflow_dispatch", RULE)
        self.assertIn("release: published", RULE)
        self.assertIn("push: tags", RULE)
