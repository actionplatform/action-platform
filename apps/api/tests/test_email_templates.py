from __future__ import annotations

import re
import unittest
from types import SimpleNamespace

from app.cli.email import KINDS, sample
from app.core.shared.email_layout import Action, Content, Strong, render
from app.services.auth.recovery import reset_mail


class LayoutTest(unittest.TestCase):
    def content(self, **extra):
        return Content(
            title="Hello <b>",
            paragraphs=["Hi <script>alert(1)</script>", ["By ", Strong("Acme & Co")]],
            preheader="Pre",
            action=Action("Go", 'https://x.test/a?b=1&c="2"'),
            reason="Because.",
            ignore="Ignore it.",
            instance="https://x.test",
            **extra,
        )

    def test_escapes_every_interpolated_value(self):
        text, html = render(self.content())

        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("Acme &amp; Co", html)
        self.assertIn("Hello &lt;b&gt;", html)
        self.assertNotIn('c="2"', html)
        self.assertIn("&amp;c=&quot;2&quot;", html)
        self.assertIn("<script>", text)

    def test_link_appears_as_button_and_as_plain_text(self):
        text, html = render(self.content())

        self.assertIn('href="https://x.test/a?b=1&amp;c=&quot;2&quot;"', html)
        self.assertEqual(html.count("c=&quot;2&quot;"), 3)
        self.assertIn('https://x.test/a?b=1&c="2"', text)

    def test_html_is_email_safe(self):
        _, html = render(self.content())

        self.assertNotIn("<script", html.replace("&lt;script", ""))
        self.assertNotIn("<img", html)
        self.assertNotIn("<link", html)
        self.assertIn("max-width:560px", html)
        self.assertIn("prefers-color-scheme: dark", html)
        self.assertIn("Pre", html)

    def test_text_keeps_the_footer(self):
        text, _ = render(self.content())

        self.assertIn("Because.", text)
        self.assertIn("Ignore it.", text)
        self.assertIn("https://x.test", text.splitlines()[-1])


class EmailsTest(unittest.TestCase):
    def test_every_kind_has_both_parts_and_a_subject(self):
        for kind in KINDS:
            with self.subTest(kind=kind):
                mail = sample(kind)

                self.assertTrue(mail.subject)
                self.assertTrue(mail.text.strip())
                self.assertTrue(mail.html.startswith("<!doctype html>"))
                self.assertIn("Action Platform", mail.html)
                self.assertIn("https://platform.example.com", mail.text)

    def test_reset(self):
        mail = sample("reset")
        link = "https://platform.example.com/reset-password?token=sample-token"

        self.assertEqual(mail.subject, "Reset your Action Platform password")
        self.assertIn("Hi Ana Souza,", mail.text)
        self.assertIn("within 30 minutes", mail.text)
        self.assertIn(link, mail.text)
        self.assertIn(f'href="{link}"', mail.html)
        self.assertIn("Reset password</a>", mail.html)
        self.assertIn("ignore this email", mail.html)

    def test_invitation(self):
        mail = sample("invitation")
        link = "https://platform.example.com/invite/sample"

        self.assertEqual(
            mail.subject, "Ana Souza invited you to Acme Inc. on Action Platform"
        )
        self.assertIn(
            "Ana Souza invited you to join Acme Inc. on Action Platform as developer.",
            mail.text,
        )
        self.assertIn("2026-12-05 UTC", mail.text)
        self.assertIn("Google", mail.text)
        self.assertIn(link, mail.text)
        self.assertIn(f'href="{link}"', mail.html)
        self.assertIn("<strong", mail.html)
        self.assertEqual(len(re.findall("Accept invitation</a>", mail.html)), 1)

    def test_test_email(self):
        mail = sample("test")

        self.assertEqual(mail.subject, "Action Platform test email")
        self.assertIn("Hi Ana Souza,", mail.text)
        self.assertIn("https://platform.example.com", mail.html)

    def test_names_are_escaped_in_the_html(self):
        user = SimpleNamespace(name="<i>Eve</i>", email="e@example.com")
        mail = reset_mail(user, "https://x.test/reset-password?token=t")

        self.assertIn("&lt;i&gt;Eve&lt;/i&gt;", mail.html)
        self.assertNotIn("<i>Eve", mail.html)
