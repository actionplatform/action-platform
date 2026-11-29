from __future__ import annotations

import unittest

from app.services.security.prompt import SECTIONS, FixPrompt


class HowToFixTest(unittest.TestCase):
    def how(self, *ecosystems: str) -> str:
        todo = [{"ecosystem": e} for e in ecosystems]

        return "\n".join(FixPrompt(None)._how(todo, {}))

    def test_each_ecosystem_gets_its_commands(self):
        expected = {
            "Go": "go get <module>@v<fixed>",
            "crates.io": "cargo update -p <crate> --precise <fixed>",
            "Packagist": "composer update <vendor/pkg> --with-dependencies",
            "RubyGems": "bundle update <gem> --conservative",
            "Maven": "mvn dependency:tree",
            "NuGet": "dotnet add package <Id> --version <fixed>",
            "Hex": "mix deps.update <dep>",
            "SwiftURL": "swift package update <package>",
        }

        self.assertEqual({s[0] for s in SECTIONS}, set(expected))

        for ecosystem, command in expected.items():
            text = self.how(ecosystem)

            self.assertIn(command, text, ecosystem)
            self.assertNotIn("### npm", text, ecosystem)

    def test_only_the_ecosystems_with_findings_appear(self):
        text = self.how("npm", "Go")

        self.assertIn("### npm, pnpm, yarn", text)
        self.assertIn("### Go", text)
        self.assertNotIn("### Rust", text)
        self.assertNotIn("### Python", text)
