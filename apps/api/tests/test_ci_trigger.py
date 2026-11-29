from __future__ import annotations

import unittest

from action_platform.core.context import Cause, Run
from app.services.ci.pipelines import cause_lines, run_row
from app.services.ci.trigger import clean_trigger

BRANCH_EVENT = "Push event to branch develop"
INDEXING = "Branch indexing"
PULL_REQUEST = "Pull request #102 opened by octocat"
STARTED_BY = "Started by user Fernando"
UNSET_PR = "PR # -&gt; / push to refs/heads/develop"


class CleanTriggerTest(unittest.TestCase):
    def test_causes_that_are_already_clean_are_kept(self):
        for text in (BRANCH_EVENT, INDEXING, PULL_REQUEST, STARTED_BY):
            self.assertEqual(clean_trigger(text), text)

    def test_a_pr_label_without_a_number_is_dropped_and_the_push_is_shown(self):
        self.assertEqual(clean_trigger(UNSET_PR), "push to develop")

    def test_entities_are_decoded_once(self):
        self.assertEqual(
            clean_trigger("PR #102 bugfix/101 -&gt; develop"),
            "PR #102 bugfix/101 -> develop",
        )
        self.assertEqual(clean_trigger("a &amp;gt; b"), "a &gt; b")

    def test_a_numbered_pr_keeps_its_push(self):
        self.assertEqual(
            clean_trigger("PR #102 -&gt; develop / push to refs/heads/bugfix/101-x"),
            "PR #102 -> develop / push to bugfix/101-x",
        )

    def test_nothing_left_is_none(self):
        self.assertIsNone(clean_trigger("PR #"))
        self.assertIsNone(clean_trigger(""))
        self.assertIsNone(clean_trigger(None))


class RunLabelsTest(unittest.TestCase):
    def test_run_row_and_causes_use_the_clean_text(self):
        run = Run(
            number=151,
            status="success",
            branch="develop",
            trigger=UNSET_PR,
            causes=[Cause(UNSET_PR, None), Cause(STARTED_BY, "fernando")],
        )

        self.assertEqual(run_row("CI", run).trigger, "push to develop")
        self.assertEqual(
            cause_lines(run), ["push to develop", f"{STARTED_BY} (fernando)"]
        )
