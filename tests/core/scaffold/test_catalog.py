"""action_platform.core.scaffold.catalog — the matrix read from index.json, and repositories as sources."""

from __future__ import annotations

import json

from action_platform.core.exception import TemplateError
from action_platform.core.scaffold.catalog import Matrix, plain_matrix
from action_platform.core.scaffold.language import detect_language
from action_platform.core.scaffold.sources import TemplateSource
from tests.support import TempCase

INDEX = json.dumps(
    {
        "types": [{"id": "web", "label": "Web application", "description": "APIs"}],
        "stacks": [
            {"id": "python", "label": "Python", "icon": "assets/icons/python.svg"}
        ],
        "projects": [
            {
                "id": "web/python/fastapi",
                "default": True,
                "description": "FastAPI",
                "framework": "FastAPI",
                "icons": {
                    "language": "assets/icons/python.svg",
                    "framework": "assets/icons/fastapi.svg",
                },
            },
            {"id": "web/python/django", "description": "Django"},
            {"id": "web/go/gin", "default": True},
            {"id": "empty", "type": "empty", "description": "Only platform.toml"},
        ],
        "clouds": [
            {
                "id": "aws/lambda",
                "description": "SAM",
                "languages": ["python"],
                "types": ["web"],
            },
            {"id": "docker", "description": "Dockerfile"},
        ],
    }
)


class MatrixTest(TempCase):
    def setUp(self):
        super().setUp()
        path = self.tmp_path / "index.json"
        path.write_text(INDEX, encoding="utf-8")
        self.matrix = Matrix.from_json(path)

    def test_types_and_stacks(self):
        self.assertEqual(self.matrix.types(), ["empty", "web"])
        self.assertEqual(self.matrix.stacks("web"), ["go", "python"])
        self.assertEqual(self.matrix.stacks("empty"), [])

    def test_resolve_default_explicit_and_empty(self):
        leaf = self.matrix.resolve("web", "python", None)
        self.assertEqual(leaf.template, "fastapi")
        self.assertEqual(leaf.directory, "projects/web/python/fastapi")
        self.assertEqual(
            self.matrix.resolve("web", "python", "django").description, "Django"
        )
        self.assertEqual(
            self.matrix.resolve("empty", None, None).directory, "projects/empty"
        )

    def test_resolve_errors(self):
        for args in [
            ("nope", None, None),
            ("web", None, None),
            ("web", "rust", None),
            ("web", "python", "flask"),
        ]:
            with self.assertRaises(TemplateError):
                self.matrix.resolve(*args)

    def test_clouds(self):
        self.assertEqual([c.name for c in self.matrix.clouds], ["aws/lambda", "docker"])
        lam = self.matrix.cloud("aws/lambda")
        self.assertEqual(lam.directory, "cloud/aws/lambda")
        self.assertTrue(lam.supports("web", "python"))
        self.assertFalse(lam.supports("web", "go"))
        self.assertFalse(lam.supports("library", "python"))
        self.assertTrue(self.matrix.cloud("docker").supports("library", "rust"))
        self.assertEqual(
            [c.name for c in self.matrix.clouds_for("web", "go")], ["docker"]
        )
        with self.assertRaises(TemplateError):
            self.matrix.cloud("gcp/run")

    def test_empty_sections(self):
        path = self.tmp_path / "empty.json"
        path.write_text('{"projects": [], "clouds": []}', encoding="utf-8")
        matrix = Matrix.from_json(path)
        self.assertEqual(matrix.leaves, [])
        self.assertEqual(matrix.clouds, [])

    def test_services(self):
        data = json.loads(INDEX)
        data["services"] = [
            {"id": "postgres", "description": "db", "providers": ["docker", "aws-rds"]}
        ]
        path = self.tmp_path / "svc.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        matrix = Matrix.from_json(path)
        svc = matrix.service("postgres")
        self.assertEqual(svc.directory, "service/postgres")
        self.assertEqual(svc.providers, ["docker", "aws-rds"])
        with self.assertRaises(TemplateError):
            matrix.service("kafka")

    def test_new_types_resolve_from_the_index_without_code(self):
        matrix = Matrix.from_dict(
            {
                "projects": [
                    {"id": "static/node/astro", "default": True},
                    {"id": "worker/python/basic", "default": True},
                    {"id": "cli/go/cobra", "default": True},
                    {"id": "mobile/node/expo", "default": True},
                    {"id": "desktop/rust/tauri", "default": True},
                ]
            }
        )

        self.assertEqual(
            matrix.types(), ["cli", "desktop", "mobile", "static", "worker"]
        )
        self.assertEqual(
            matrix.resolve("desktop", "rust", None).directory,
            "projects/desktop/rust/tauri",
        )
        self.assertEqual(
            {t.id: t.scope_kind for t in matrix.type_infos},
            {
                "static": "static",
                "worker": "worker",
                "cli": "library",
                "mobile": "library",
                "desktop": "library",
            },
        )
        self.assertTrue(all(t.label and t.description for t in matrix.type_infos))

    def test_the_index_describes_a_type_over_the_platform(self):
        matrix = Matrix.from_dict(
            {
                "types": [
                    {"id": "static", "label": "Site", "scope_kind": "web"},
                    {"id": "game", "label": "Game", "description": "A game"},
                ],
                "projects": [{"id": "static/node/astro"}, {"id": "game/rust/bevy"}],
            }
        )
        infos = {t.id: t for t in matrix.type_infos}

        self.assertEqual(infos["static"].label, "Site")
        self.assertEqual(infos["static"].scope_kind, "web")
        self.assertTrue(infos["static"].description)
        self.assertEqual(
            (infos["game"].label, infos["game"].scope_kind), ("Game", "web")
        )


class PlainRepositoryTest(TempCase):
    def test_source_parsing(self):
        self.assertEqual(TemplateSource.parse("https://x/y.git@main").ref, "main")
        self.assertEqual(TemplateSource.parse("https://x/y.git").ref, "main")
        self.assertEqual(
            TemplateSource.parse("https://x/y.git", name="acme").label, "acme"
        )
        self.assertEqual(TemplateSource.parse("https://x/y.git").label, "y")

    def test_language_detection_by_marker_then_by_extension(self):
        (self.tmp_path / "go.mod").write_text("module x\n", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "go")

        src = self.tmp_path / "src"
        src.mkdir()
        (self.tmp_path / "go.mod").unlink()
        for name in ["a.ts", "b.ts", "c.py"]:
            (src / name).write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "node")

        (self.tmp_path / "README.md").write_text("only docs", encoding="utf-8")
        for name in ["a.ts", "b.ts", "c.py"]:
            (src / name).unlink()
        self.assertEqual(detect_language(self.tmp_path), "")

    def test_ruby_detected_by_gemfile_then_by_extension(self):
        (self.tmp_path / "Gemfile").write_text(
            'source "https://rubygems.org"\n', encoding="utf-8"
        )
        self.assertEqual(detect_language(self.tmp_path), "ruby")

        (self.tmp_path / "Gemfile").unlink()
        (self.tmp_path / "app.rb").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "ruby")

    def test_new_languages_detected_by_manifest_then_by_extension(self):
        cases = {
            "mix.exs": ("elixir", "app.ex"),
            "Package.swift": ("swift", "main.swift"),
            "build.sbt": ("scala", "Main.scala"),
            "App.csproj": ("csharp", "Program.cs"),
            "App.sln": ("csharp", "Program.cs"),
        }

        for manifest, (language, source) in cases.items():
            with self.subTest(language=language, manifest=manifest):
                (self.tmp_path / manifest).write_text("", encoding="utf-8")
                self.assertEqual(detect_language(self.tmp_path), language)

                (self.tmp_path / manifest).unlink()
                (self.tmp_path / source).write_text("", encoding="utf-8")
                self.assertEqual(detect_language(self.tmp_path), language)
                (self.tmp_path / source).unlink()

    def test_kotlin_is_detected_from_gradle_scripts_and_sources(self):
        cases = {
            "build.gradle.kts": "kotlin",
            "settings.gradle.kts": "kotlin",
            "src/main/kotlin": "kotlin",
            "svc/src/main/kotlin": "kotlin",
        }

        for marker, language in cases.items():
            with self.subTest(marker=marker):
                path = self.tmp_path / marker
                path.parent.mkdir(parents=True, exist_ok=True)

                if marker.endswith("kotlin"):
                    path.mkdir()
                else:
                    path.write_text("", encoding="utf-8")

                self.assertEqual(detect_language(self.tmp_path), language)

                if path.is_dir():
                    path.rmdir()
                else:
                    path.unlink()

    def test_kotlin_on_maven_and_kt_sources(self):
        (self.tmp_path / "pom.xml").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "java")

        (self.tmp_path / "src/main/kotlin").mkdir(parents=True)
        self.assertEqual(detect_language(self.tmp_path), "kotlin")

        (self.tmp_path / "src/main/kotlin").rmdir()
        (self.tmp_path / "pom.xml").unlink()
        (self.tmp_path / "App.kt").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "kotlin")

    def test_groovy_gradle_and_java_sources_stay_java(self):
        (self.tmp_path / "build.gradle").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "java")

    def test_package_json_does_not_outweigh_another_languages_sources(self):
        (self.tmp_path / "package.json").write_text(
            '{"scripts": {"build": "gulp"}}', encoding="utf-8"
        )
        self.assertEqual(detect_language(self.tmp_path), "node")

        (self.tmp_path / "composer.json").write_text("{}", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "php")
        (self.tmp_path / "composer.json").unlink()

        (self.tmp_path / "App.csproj").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "csharp")
        (self.tmp_path / "App.csproj").unlink()

        (self.tmp_path / "index.js").write_text("", encoding="utf-8")
        for name in ("a.php", "b.php"):
            (self.tmp_path / name).write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "php")

    def test_package_json_still_wins_with_more_node_sources(self):
        (self.tmp_path / "package.json").write_text("{}", encoding="utf-8")
        (self.tmp_path / "a.ts").write_text("", encoding="utf-8")
        (self.tmp_path / "b.ts").write_text("", encoding="utf-8")
        (self.tmp_path / "a.php").write_text("", encoding="utf-8")
        self.assertEqual(detect_language(self.tmp_path), "node")

    def test_plain_repository_is_one_template_that_resolves_under_any_type(self):
        (self.tmp_path / "pyproject.toml").write_text(
            '[project]\nname = "x"\n', encoding="utf-8"
        )
        matrix = plain_matrix(
            TemplateSource("https://x/starter.git", "main", "starter"), self.tmp_path
        )

        (leaf,) = matrix.leaves
        self.assertTrue(leaf.plain)
        self.assertEqual(
            (leaf.template, leaf.stack, leaf.directory), ("starter", "python", "")
        )
        self.assertEqual(matrix.resolve("web", None, "starter").type, "web")
        self.assertEqual(matrix.resolve("library", "python", "starter").type, "library")
