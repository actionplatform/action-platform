from __future__ import annotations

import json
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from action_platform.core.exception import ActionPlatformError, ProviderError
from action_platform.core.feedback import (
    Report,
    Sender,
    fingerprint,
    redact,
)
from action_platform.core.feedback.send import URL_LIMIT, prefilled

ISSUE = "https://github.com/actionplatform/action-platform/issues/9"


def report(**changes) -> Report:
    fields = {
        "kind": "bug",
        "title": "releases_create answers 500",
        "what_happened": "the call answered 500 after the branch was pushed",
    }

    return Report(**{**fields, **changes})


def done(out="", code=0, err=""):
    return subprocess.CompletedProcess([], code, out, err)


class SendTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.state = Path(self.dir.name) / "feedback.json"

    def sender(self, env=None) -> Sender:
        return Sender(env or {}, self.state)

    def patch(self, target, **kwargs):
        patcher = mock.patch(target, **kwargs)
        self.addCleanup(patcher.stop)

        return patcher.start()

    def gh(self, *answers):
        self.patch(
            "action_platform.core.feedback.send.shutil.which", return_value="/bin/gh"
        )

        return self.patch(
            "action_platform.core.feedback.send.subprocess.run",
            side_effect=list(answers),
        )

    def no_gh(self):
        self.patch("action_platform.core.feedback.send.shutil.which", return_value=None)

    def test_gh_files_the_issue(self):
        run = self.gh(done("[]"), done(ISSUE + "\n"))

        sent = self.sender().send(report())

        self.assertEqual(
            (sent.number, sent.url, sent.duplicate, sent.filed), (9, ISSUE, False, True)
        )
        create = run.call_args_list[1]
        self.assertIn("--label", create.args[0])
        self.assertIn("agent-feedback", create.args[0])
        self.assertIn(report().fingerprint, create.kwargs["input"])

    def test_a_label_the_repository_refuses_is_skipped(self):
        run = self.gh(
            done("[]"),
            done(code=1, err="could not add label: 'bug' not found"),
            done(ISSUE),
        )

        sent = self.sender().send(report())

        self.assertEqual(sent.number, 9)
        self.assertNotIn("--label", run.call_args_list[2].args[0])

    def test_an_open_duplicate_answers_that_issue(self):
        self.gh(done(json.dumps([{"number": 4, "url": "https://x/4"}])))

        sent = self.sender().send(report())

        self.assertEqual((sent.number, sent.duplicate), (4, True))
        self.assertFalse(self.state.exists())

    def test_without_gh_the_token_files_it_through_the_api(self):
        self.no_gh()
        call = self.patch(
            "action_platform.core.feedback.send.rest.call",
            side_effect=[{"items": []}, {"number": 12, "html_url": "https://x/12"}],
        )

        sent = self.sender({"GITHUB_TOKEN": "tok"}).send(report())

        self.assertEqual((sent.number, sent.url), (12, "https://x/12"))
        self.assertEqual(call.call_args.args[0], "POST")
        self.assertTrue(call.call_args.args[2]["authorization"].startswith("Bearer "))

    def test_the_api_finds_a_duplicate(self):
        self.no_gh()
        self.patch(
            "action_platform.core.feedback.send.rest.call",
            return_value={"items": [{"number": 3, "html_url": "https://x/3"}]},
        )

        sent = self.sender({"GH_TOKEN": "tok"}).send(report())

        self.assertEqual((sent.number, sent.duplicate), (3, True))

    def test_a_failing_gh_falls_to_the_token(self):
        self.gh(done(code=1, err="not logged in"))
        self.patch(
            "action_platform.core.feedback.send.rest.call",
            side_effect=[{"items": []}, {"number": 5, "html_url": "https://x/5"}],
        )

        sent = self.sender({"GH_TOKEN": "tok"}).send(report())

        self.assertEqual(sent.number, 5)

    def test_github_refusing_falls_to_the_link(self):
        self.no_gh()
        self.patch(
            "action_platform.core.feedback.send.rest.call",
            side_effect=ProviderError("GET → 403: forbidden"),
        )

        sent = self.sender({"GH_TOKEN": "tok"}).send(report())

        self.assertFalse(sent.filed)
        self.assertTrue(
            sent.url.startswith(
                "https://github.com/actionplatform/action-platform/issues/new?"
            )
        )

    def test_without_network_the_link_comes_back(self):
        self.gh(OSError("no network"))
        self.patch(
            "action_platform.core.feedback.send.rest.call",
            side_effect=ProviderError("cannot reach"),
        )

        sent = self.sender({"GH_TOKEN": "tok"}).send(report())

        self.assertFalse(sent.filed)
        self.assertIsNone(sent.number)
        self.assertIn("labels=agent-feedback%2Cbug", sent.url)

    def test_the_link_is_cut_to_the_length_github_takes(self):
        self.no_gh()

        sent = self.sender().send(report(what_happened="x " * 2000, steps="y " * 2000))

        self.assertLessEqual(len(sent.url), URL_LIMIT)
        self.assertTrue(sent.truncated)
        self.assertIn("cut", sent.message)

    def test_a_short_link_is_not_cut(self):
        link, cut = prefilled("a/b", "title", "body", ["l"])

        self.assertFalse(cut)
        self.assertIn("body=body", link)

    def test_secrets_and_emails_never_leave(self):
        run = self.gh(done("[]"), done(ISSUE))

        self.sender().send(
            report(
                title="fails for ana@acme.io",
                what_happened="token=abc123def456 with ghp_"
                + "a" * 30
                + " by bob@x.io",
            )
        )

        sent = json.dumps(run.call_args_list[0].args[0]) + json.dumps(
            [run.call_args_list[1].args[0], run.call_args_list[1].kwargs["input"]]
        )

        for secret in ("ana@acme.io", "bob@x.io", "abc123def456", "ghp_"):
            self.assertNotIn(secret, sent)

    def test_the_link_is_redacted_too(self):
        self.no_gh()

        sent = self.sender().send(
            report(what_happened="password=hunter2hunter2 by ana@acme.io")
        )

        self.assertNotIn("hunter2", sent.url)
        self.assertNotIn("acme.io", sent.url)

    def test_the_machine_is_limited(self):
        self.no_gh()
        sender = self.sender()

        for _ in range(10):
            sender.send(report())

        with self.assertRaises(ActionPlatformError) as error:
            sender.send(report())

        self.assertIn("too much feedback", str(error.exception))
        self.assertIn("10 of 10 per hour used", str(error.exception))
        self.assertIn("retry in 60 minutes", str(error.exception))

    def test_the_refusal_counts_down_to_the_oldest_report(self):
        self.no_gh()
        stamps = [time.time() - 1140] + [time.time() - 60] * 9
        self.state.write_text(json.dumps(stamps), encoding="utf-8")

        with self.assertRaises(ActionPlatformError) as error:
            self.sender().send(report())

        self.assertIn("retry in 41 minutes", str(error.exception))

    def test_old_reports_do_not_count(self):
        self.no_gh()
        self.state.write_text(json.dumps([time.time() - 7200] * 9), encoding="utf-8")

        self.assertFalse(self.sender().send(report()).filed)

    def test_a_report_out_of_bounds_is_refused(self):
        with self.assertRaises(ActionPlatformError):
            self.sender().send(report(title="no"))

        with self.assertRaises(ActionPlatformError):
            self.sender().send(report(kind="rant"))

    def test_the_fingerprint_ignores_spacing_and_case(self):
        self.assertEqual(
            fingerprint("bug", "A  B", "c d"), fingerprint("bug", "a b", "C D")
        )

    def test_plain_text_is_kept(self):
        self.assertEqual(redact("answered 502 on compare"), "answered 502 on compare")
