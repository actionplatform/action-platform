from __future__ import annotations

import unittest
from pathlib import Path

from action_platform.core.vulnerabilities.lockfiles import (
    dotnet,
    elixir,
    golang,
    java,
    lockfile_of,
    node,
    parse,
    php,
    python,
    ruby,
    rust,
    swift,
    tracked,
)

FIXTURES = Path(__file__).parent / "fixtures"


def read(name: str) -> str:
    return (FIXTURES / f"{name}.fixture").read_text(encoding="utf-8")


def by_name(packages):
    return {p.name: p for p in packages}


class LockfileRegistryTest(unittest.TestCase):
    def test_known_names(self):
        for name in (
            "poetry.lock",
            "uv.lock",
            "requirements.txt",
            "requirements-dev.txt",
            "requirements.prod.txt",
            "package-lock.json",
            "pnpm-lock.yaml",
            "yarn.lock",
            "go.mod",
            "go.sum",
            "Cargo.lock",
            "composer.lock",
            "Gemfile.lock",
            "pom.xml",
            "packages.lock.json",
            "mix.lock",
            "Package.resolved",
        ):
            self.assertIsNotNone(lockfile_of(name), name)

        for name in ("package.json", "pyproject.toml", "requirements.in", "README.md"):
            self.assertIsNone(lockfile_of(name), name)

    def test_scan_on_push_tracks_the_new_files_and_their_manifests(self):
        for path in (
            "go.mod",
            "svc/go.sum",
            "Cargo.lock",
            "composer.lock",
            "composer.json",
            "Gemfile.lock",
            "api/pom.xml",
            "packages.lock.json",
            "mix.lock",
            "mix.exs",
            "App.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved",
            "Package.swift",
        ):
            self.assertTrue(tracked(path), path)

        for path in ("Cargo.toml", "Gemfile", "main.go", "README.md"):
            self.assertFalse(tracked(path), path)

    def test_unreadable_file_yields_nothing(self):
        self.assertEqual(parse("package-lock.json", "{not json"), [])
        self.assertEqual(parse("poetry.lock", "[[package"), [])
        self.assertEqual(parse("README.md", "anything"), [])

        for name in (
            "Cargo.lock",
            "composer.lock",
            "packages.lock.json",
            "Package.resolved",
            "pom.xml",
        ):
            self.assertEqual(parse(name, "{[ not valid"), [], name)

        self.assertEqual(
            parse("pom.xml", '<!DOCTYPE x [<!ENTITY a "b">]><project/>'), []
        )


class PythonTest(unittest.TestCase):
    def test_poetry_with_pyproject(self):
        found = by_name(
            python.poetry_lock(
                "poetry.lock", read("poetry.lock"), read("pyproject.toml")
            )
        )

        self.assertEqual(found["starlette"].version, "0.38.2")
        self.assertFalse(found["starlette"].direct)
        self.assertEqual(
            found["starlette"].path, ("fastapi 0.115.0", "starlette 0.38.2")
        )
        self.assertEqual(
            found["anyio"].path, ("fastapi 0.115.0", "starlette 0.38.2", "anyio 4.4.0")
        )
        self.assertTrue(found["pyjwt"].direct)
        self.assertEqual(found["pyjwt"].ecosystem, "PyPI")

    def test_poetry_without_pyproject_does_not_guess(self):
        found = by_name(python.poetry_lock("poetry.lock", read("poetry.lock")))

        self.assertIsNone(found["starlette"].direct)
        self.assertIsNone(found["starlette"].path)

    def test_uv_root_dependencies_are_direct(self):
        found = by_name(python.uv_lock("uv.lock", read("uv.lock")))

        self.assertNotIn("app", found)
        self.assertTrue(found["httpx"].direct)
        self.assertTrue(found["pytest"].direct)
        self.assertEqual(found["certifi"].path, ("httpx 0.27.0", "certifi 2024.2.2"))

    def test_pip_compile_notes(self):
        found = by_name(
            python.requirements("requirements.txt", read("requirements.txt"))
        )

        self.assertEqual(set(found), {"anyio", "fastapi", "h11", "httpx", "starlette"})
        self.assertTrue(found["fastapi"].direct)
        self.assertFalse(found["starlette"].direct)
        self.assertEqual(
            found["starlette"].path, ("fastapi 0.100.0", "starlette 0.27.0")
        )
        self.assertEqual(found["h11"].path, ("httpx 0.25.0", "h11 0.14.0"))

    def test_plain_pins_only(self):
        found = by_name(
            python.requirements("requirements-dev.txt", read("requirements-dev.txt"))
        )

        self.assertEqual(set(found), {"django", "flask"})
        self.assertEqual(found["django"].version, "4.2.1")
        self.assertTrue(found["flask"].direct)


class NodeTest(unittest.TestCase):
    def test_package_lock_v3(self):
        found = {
            (p.name, p.version): p
            for p in node.package_lock("package-lock.json", read("package-lock.json"))
        }

        self.assertTrue(found[("axios", "1.6.8")].direct)
        self.assertEqual(
            found[("follow-redirects", "1.15.5")].path,
            ("axios 1.6.8", "follow-redirects 1.15.5"),
        )
        self.assertEqual(
            found[("postcss", "8.4.31")].path, ("vite 6.0.0", "postcss 8.4.31")
        )
        self.assertIsNone(found[("postcss", "8.5.0")].path)
        self.assertEqual(found[("axios", "1.6.8")].ecosystem, "npm")

    def test_package_lock_v1_with_package_json(self):
        found = by_name(
            node.package_lock(
                "package-lock.json",
                read("package-lock-v1.json"),
                read("package-v1.json"),
            )
        )

        self.assertTrue(found["express"].direct)
        self.assertEqual(found["qs"].path, ("express 4.17.1", "qs 6.7.0"))

    def test_pnpm_v9(self):
        found = by_name(node.pnpm_lock("pnpm-lock.yaml", read("pnpm-lock.yaml")))

        self.assertEqual(found["axios"].version, "1.6.8")
        self.assertTrue(found["axios"].direct)
        self.assertTrue(found["@vitejs/plugin-react"].direct)
        self.assertEqual(
            found["follow-redirects"].path, ("axios 1.6.8", "follow-redirects 1.15.5")
        )

    def test_pnpm_v6(self):
        found = by_name(node.pnpm_lock("pnpm-lock.yaml", read("pnpm-lock-v6.yaml")))

        self.assertTrue(found["axios"].direct)
        self.assertFalse(found["follow-redirects"].direct)
        self.assertEqual(found["follow-redirects"].version, "1.15.5")

    def test_yarn_v1(self):
        found = by_name(
            node.yarn_lock("yarn.lock", read("yarn.lock"), read("package-yarn.json"))
        )

        self.assertEqual(found["@babel/code-frame"].version, "7.12.13")
        self.assertTrue(found["lodash"].direct)
        self.assertEqual(
            found["@babel/highlight"].path,
            ("@babel/code-frame 7.12.13", "@babel/highlight 7.13.10"),
        )

    def test_yarn_without_package_json(self):
        found = by_name(node.yarn_lock("yarn.lock", read("yarn.lock")))

        self.assertIsNone(found["lodash"].direct)

    def test_yarn_berry_workspace(self):
        found = by_name(node.yarn_lock("yarn.lock", read("yarn-berry.lock")))

        self.assertEqual(set(found), {"lodash"})
        self.assertTrue(found["lodash"].direct)
        self.assertEqual(found["lodash"].version, "4.17.20")


class GoTest(unittest.TestCase):
    def test_go_mod_marks_indirect_and_applies_replace(self):
        found = by_name(golang.go_mod("go.mod", read("go.mod")))

        self.assertEqual({p.ecosystem for p in found.values()}, {"Go"})
        self.assertEqual(found["github.com/gin-gonic/gin"].version, "1.9.1")
        self.assertTrue(found["github.com/gin-gonic/gin"].direct)
        self.assertFalse(found["golang.org/x/net"].direct)
        self.assertFalse(found["github.com/bytedance/sonic"].direct)
        self.assertTrue(found["github.com/stretchr/testify"].direct)
        self.assertEqual(found["github.com/fork/pkg"].version, "1.0.1")
        self.assertNotIn("github.com/old/pkg", found)
        self.assertNotIn("github.com/local/pkg", found)

    def test_go_sum_alone_lists_the_modules_that_were_downloaded(self):
        found = by_name(golang.go_sum("go.sum", read("go.sum")))

        self.assertEqual(set(found), {"github.com/gin-gonic/gin", "golang.org/x/net"})
        self.assertEqual(found["golang.org/x/net"].version, "0.17.0")
        self.assertIsNone(found["golang.org/x/net"].direct)

    def test_go_sum_next_to_a_go_mod_adds_nothing(self):
        self.assertEqual(golang.go_sum("go.sum", read("go.sum"), read("go.mod")), [])


class RustTest(unittest.TestCase):
    def test_cargo_lock_roots_are_the_workspace_members(self):
        found = {
            (p.name, p.version): p
            for p in rust.cargo_lock("Cargo.lock", read("Cargo.lock"))
        }

        self.assertEqual(
            set(found),
            {
                ("itoa", "1.0.9"),
                ("itoa", "0.4.8"),
                ("serde", "1.0.188"),
                ("serde_derive", "1.0.188"),
                ("tokio", "1.32.0"),
            },
        )
        self.assertEqual({p.ecosystem for p in found.values()}, {"crates.io"})
        self.assertTrue(found[("serde", "1.0.188")].direct)
        self.assertTrue(found[("itoa", "1.0.9")].direct)
        self.assertFalse(found[("serde_derive", "1.0.188")].direct)
        self.assertEqual(found[("itoa", "0.4.8")].path, ("tokio 1.32.0", "itoa 0.4.8"))


class PhpTest(unittest.TestCase):
    def test_composer_lock_with_composer_json(self):
        found = by_name(
            php.composer_lock(
                "composer.lock", read("composer.lock"), read("composer.json")
            )
        )

        self.assertEqual(
            set(found),
            {
                "laravel/framework",
                "symfony/console",
                "symfony/string",
                "phpunit/phpunit",
            },
        )
        self.assertEqual(found["laravel/framework"].version, "10.48.2")
        self.assertEqual(found["laravel/framework"].ecosystem, "Packagist")
        self.assertTrue(found["laravel/framework"].direct)
        self.assertTrue(found["phpunit/phpunit"].direct)
        self.assertFalse(found["symfony/string"].direct)
        self.assertEqual(
            found["symfony/string"].path,
            (
                "laravel/framework v10.48.2",
                "symfony/console v6.4.4",
                "symfony/string v6.4.4",
            ),
        )

    def test_composer_lock_alone_does_not_know_directness(self):
        found = by_name(php.composer_lock("composer.lock", read("composer.lock")))

        self.assertIsNone(found["symfony/console"].direct)


class RubyTest(unittest.TestCase):
    def test_gemfile_lock_dependencies_are_direct(self):
        found = by_name(ruby.gemfile_lock("Gemfile.lock", read("Gemfile.lock")))

        self.assertEqual(
            set(found),
            {
                "actionpack",
                "nokogiri",
                "puma",
                "nio4r",
                "racc",
                "rack",
                "rack-session",
                "rails",
            },
        )
        self.assertEqual(found["rails"].ecosystem, "RubyGems")
        self.assertTrue(found["rails"].direct)
        self.assertTrue(found["nokogiri"].direct)
        self.assertEqual(found["nokogiri"].version, "1.16.2")
        self.assertFalse(found["rack"].direct)
        self.assertEqual(
            found["rack"].path,
            ("rails 7.1.3", "actionpack 7.1.3", "rack 3.0.9"),
        )


class JavaTest(unittest.TestCase):
    def test_pom_xml_resolves_properties_and_managed_versions(self):
        found = by_name(java.pom_xml("pom.xml", read("pom.xml")))

        self.assertEqual(
            set(found),
            {
                "com.fasterxml.jackson.core:jackson-databind",
                "org.apache.logging.log4j:log4j-core",
                "com.acme:sibling",
            },
        )
        self.assertEqual(
            found["com.fasterxml.jackson.core:jackson-databind"].version, "2.15.2"
        )
        self.assertEqual(found["org.apache.logging.log4j:log4j-core"].version, "2.14.1")
        self.assertEqual(found["com.acme:sibling"].version, "1.4.0")
        self.assertEqual({p.ecosystem for p in found.values()}, {"Maven"})
        self.assertTrue(all(p.direct for p in found.values()))

    def test_ranges_and_unresolved_versions_are_skipped(self):
        found = by_name(java.pom_xml("pom.xml", read("pom.xml")))

        self.assertNotIn("junit:junit", found)
        self.assertNotIn("org.slf4j:slf4j-api", found)
        self.assertNotIn("org.springframework:spring-core", found)


class DotnetTest(unittest.TestCase):
    def test_packages_lock_types(self):
        found = by_name(
            dotnet.packages_lock("packages.lock.json", read("packages.lock.json"))
        )

        self.assertEqual(
            set(found),
            {"Newtonsoft.Json", "System.Text.Json", "System.Memory", "Serilog"},
        )
        self.assertEqual(found["Serilog"].ecosystem, "NuGet")
        self.assertTrue(found["Serilog"].direct)
        self.assertFalse(found["System.Memory"].direct)
        self.assertEqual(
            found["System.Memory"].path,
            ("Serilog 3.1.1", "System.Text.Json 6.0.0", "System.Memory 4.5.4"),
        )


class ElixirTest(unittest.TestCase):
    def test_mix_lock_with_mix_exs(self):
        found = by_name(elixir.mix_lock("mix.lock", read("mix.lock"), read("mix.exs")))

        self.assertEqual(set(found), {"cowboy", "cowlib", "phoenix", "ranch"})
        self.assertEqual(found["cowboy"].ecosystem, "Hex")
        self.assertEqual(found["cowboy"].version, "2.10.0")
        self.assertTrue(found["phoenix"].direct)
        self.assertFalse(found["ranch"].direct)
        self.assertEqual(
            found["ranch"].path, ("phoenix 1.7.10", "cowboy 2.10.0", "ranch 1.8.0")
        )

    def test_mix_lock_alone_does_not_know_directness(self):
        found = by_name(elixir.mix_lock("mix.lock", read("mix.lock")))

        self.assertIsNone(found["phoenix"].direct)


class SwiftTest(unittest.TestCase):
    def test_v2_pins_with_a_version(self):
        found = by_name(
            swift.package_resolved(
                "Package.resolved", read("Package.resolved"), read("Package.swift")
            )
        )

        self.assertEqual(
            set(found), {"github.com/apple/swift-nio", "github.com/apple/swift-log"}
        )
        self.assertEqual(found["github.com/apple/swift-nio"].version, "2.62.0")
        self.assertEqual(found["github.com/apple/swift-nio"].ecosystem, "SwiftURL")
        self.assertTrue(found["github.com/apple/swift-nio"].direct)
        self.assertFalse(found["github.com/apple/swift-log"].direct)

    def test_v1_layout_without_package_swift(self):
        found = by_name(
            swift.package_resolved("Package.resolved", read("Package-v1.resolved"))
        )

        self.assertEqual(found["github.com/Alamofire/Alamofire"].version, "5.8.1")
        self.assertIsNone(found["github.com/Alamofire/Alamofire"].direct)


if __name__ == "__main__":
    unittest.main()
