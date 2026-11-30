from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from action_platform.abc import Plugin
from action_platform.plugins import (
    FileOptions,
    Loaded,
    Plugins,
    PluginState,
    ScopedOptions,
    acting_for,
    current_organization,
)


class Scope(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def store(self, slug: str) -> FileOptions:
        return FileOptions(slug, self.root / (current_organization() or "platform"))

    def test_no_organization_acts_outside_a_job(self):
        self.assertEqual(current_organization(), "")

    def test_the_organization_is_restored_after_the_job(self):
        with acting_for("org-a"):
            with acting_for("org-b"):
                self.assertEqual(current_organization(), "org-b")

            self.assertEqual(current_organization(), "org-a")

        self.assertEqual(current_organization(), "")

    def test_scoped_options_read_the_acting_organization(self):
        options = ScopedOptions("dokploy", self.store)

        with acting_for("org-a"):
            options.set("url", "https://a")

        with acting_for("org-b"):
            options.set("url", "https://b")
            self.assertEqual(options.all(), {"url": "https://b"})

        with acting_for("org-a"):
            self.assertEqual(options.get("url"), "https://a")
            options.delete("url")
            self.assertIsNone(options.get("url"))

        self.assertIsNone(options.get("url"))
        self.assertIsNone(options.credential("github"))

    def test_a_hook_reads_the_options_of_the_organization_it_runs_for(self):
        seen: list[str] = []

        class Hooked(Plugin):
            slug = "hooked"

            def register(self, surface) -> None:
                self.options = surface.options

            def after_deploy(self, results) -> None:
                seen.append(self.options.get("channel"))

        for org, channel in (("org-a", "#a"), ("org-b", "#b")):
            FileOptions("hooked", self.root / org).set("channel", channel)

        plugins = Plugins(
            [Loaded(Hooked(), "apx-hooked", "1.0.0")],
            PluginState(file=self.root / "p.json"),
        )
        plugins.options_factory = self.store
        plugins.register()

        with acting_for("org-b"):
            plugins.after_deploy([])

        with acting_for("org-a"):
            plugins.after_deploy([])

        self.assertEqual(seen, ["#b", "#a"])


if __name__ == "__main__":
    unittest.main()
