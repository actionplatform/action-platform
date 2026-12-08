"""The template prompt: one template of the catalog as a Markdown brief, readable by whoever may read the catalog."""

from __future__ import annotations

import unittest

from tests.support import ApiCase, TestClient
from tests.test_briefs import ToolsExist

INDEX = {
    "types": [
        {"id": "web", "label": "Web application", "description": "HTTP services"}
    ],
    "stacks": [{"id": "python", "label": "Python"}],
    "projects": [
        {
            "id": "web/python/fastapi",
            "type": "web",
            "stack": "python",
            "template": "fastapi",
            "framework": "FastAPI",
            "language": "python",
            "description": "FastAPI service",
            "default": True,
            "path": "projects/web/python/fastapi",
            "url": "https://github.com/actionplatform/templates/tree/main/projects/web/python/fastapi",
        },
        {
            "id": "web/python/flask",
            "type": "web",
            "stack": "python",
            "template": "flask",
            "description": "Flask service",
            "default": False,
        },
    ],
    "clouds": [
        {
            "id": "docker",
            "description": "Docker",
            "types": ["web"],
            "languages": ["python"],
        },
        {
            "id": "aws/amplify",
            "description": "Amplify",
            "types": ["site"],
            "languages": [],
        },
    ],
    "services": [],
}


@unittest.skipUnless(TestClient, "fastapi is not installed")
class TemplatePromptTest(ToolsExist, ApiCase):
    def setUp(self):
        super().setUp()
        from app.services.templates import published, service as catalog

        self.delenv("ACTION_PLATFORM_TEMPLATES")
        fake = published.TemplatesIndex("https://example.com/index.json", ttl=600)
        fake.cached = INDEX
        fake.fetched_at = 10**12
        self.patch(catalog, "index", fake)

    def get(self, accept: str | None = None, **query):
        query = {"type": "web", "stack": "python", "template": "fastapi", **query}
        headers = {"accept": accept} if accept else {}

        return self.client.get("/api/templates/prompt", params=query, headers=headers)

    def test_the_brief_comes_from_the_catalog_metadata(self):
        res = self.get()

        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        text = res.text
        self.assertIn("# Create an app from the fastapi template", text)
        self.assertIn("`web/python/fastapi`", text)
        self.assertIn("FastAPI service", text)
        self.assertIn("- Framework: FastAPI", text)
        self.assertIn("- Language: `python`", text)
        self.assertIn("projects/web/python/fastapi", text)
        self.assertIn("default template", text)
        self.assertIn("`docker`", text)
        self.assertNotIn("aws/amplify", text)

    def test_options_and_ci(self):
        text = self.get().text

        self.assertIn("`ci`: default `github`", text)
        self.assertIn("`github`, `gitlab`, `jenkins`, `bitbucket`", text)
        self.assertIn("`license`: default `none`", text)
        self.assertIn("`private`: default `true`", text)
        self.assertIn(".gitlab-ci.yml", text)
        self.assertIn("Jenkinsfile", text)

    def test_the_steps_are_ordered_and_the_tools_exist(self):
        from app.services.templates.prompt import TemplatePrompt

        builder = TemplatePrompt()
        text = builder.build("web", "fastapi", "python")

        self.assertToolsExist(builder.tools)
        self.assertLessEqual(
            {
                "apps_init",
                "releases_create",
                "releases_readiness",
                "deployments_create",
                "scopes_list",
            },
            builder.tools,
        )
        order = [
            text.index(f"`{name}`: ")
            for name in (
                "apps_init",
                "releases_create",
                "releases_readiness",
                "deployments_create",
            )
        ]
        self.assertEqual(order, sorted(order))
        self.assertIn("dry_run=false", text)

    def test_a_template_without_a_default_flag_or_cloud(self):
        text = self.get(template="flask").text

        self.assertNotIn("default template", text)
        self.assertIn("`docker`", text)

    def test_json_when_the_caller_accepts_it(self):
        body = self.get("application/json").json()

        self.assertEqual(list(body), ["markdown"])
        self.assertIn("fastapi", body["markdown"])

    def test_an_unknown_template_is_not_found(self):
        self.assertEqual(self.get(template="nope").status_code, 404)
        self.assertEqual(self.get(stack="").status_code, 404)

    def test_it_asks_for_what_reading_the_catalog_asks_for(self):
        from app.api.app import build

        guarded = TestClient(build(token="s3cret", database_url="sqlite://"))
        query = {"type": "web", "stack": "python", "template": "fastapi"}

        self.assertEqual(
            guarded.get("/api/templates/prompt", params=query).status_code, 401
        )
        self.assertEqual(
            guarded.get(
                "/api/templates/prompt",
                params=query,
                headers={"authorization": "Bearer s3cret"},
            ).status_code,
            200,
        )
