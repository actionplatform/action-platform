"""The adoption suggestion on the hosted platform: registered as the `adoption` AI task, checked against this installation's catalog, refused while AI is off."""

from __future__ import annotations

from contextlib import contextmanager

from action_platform.core.repo_view import LocalView
from action_platform.providers.ai import FakeProvider
from app.core.errors import Forbidden
from app.services.ai import AiTasks, ProviderFactory, payload_of, task_names, task_spec
from app.services.projects.adoption import AI_TASK
from app.services.projects.adoption.ai import catalog
from tests.test_access import GateCase

KEY = "xai-0123456789abcdefWXYZ"
JENKINSFILE = """pipeline {
  stages {
    stage('Build') { steps { sh 'mvn -B package' } }
    stage('Image') { steps { sh 'docker build -t acme/orders . && docker push acme/orders' } }
  }
}
"""
ANSWER = {
    "summary": "A Maven service built on Jenkins and shipped as an image.",
    "type": {
        "value": "web",
        "why": "A service.",
        "confidence": 0.8,
        "evidence": ["pom.xml"],
    },
    "language": {
        "value": "java",
        "why": "Maven.",
        "confidence": 0.9,
        "evidence": ["pom.xml"],
    },
    "ci": {
        "value": "jenkins",
        "why": "Jenkinsfile.",
        "confidence": 0.9,
        "evidence": ["Jenkinsfile"],
    },
    "deploy_targets": [
        {
            "kind": "docker",
            "why": "docker push.",
            "confidence": 0.8,
            "evidence": ["Jenkinsfile"],
        },
        {
            "kind": "helm",
            "why": "guess",
            "confidence": 0.2,
            "evidence": ["Jenkinsfile"],
        },
    ],
    "build": [
        {
            "step": "build",
            "command": "mvn -B package",
            "why": "Build stage.",
            "evidence": ["Jenkinsfile"],
        }
    ],
    "ci_jobs": [
        {
            "file": "Jenkinsfile",
            "job": "Image",
            "platform_check": "none",
            "keep": True,
            "why": "Publishing stays.",
            "evidence": ["Jenkinsfile"],
        },
        {
            "file": "Jenkinsfile",
            "job": "Build",
            "platform_check": "quality",
            "keep": True,
            "why": "?",
            "evidence": ["Jenkinsfile"],
        },
    ],
}


class AdoptionAiTest(GateCase):
    def setUp(self):
        super().setUp()
        self.project = self.client.post(
            "/api/v1/projects", json={"name": "Web"}, headers=self.h()
        ).json()
        self.app_row = self.client.post(
            f"/api/v1/projects/{self.project['id']}/apps",
            json={"url": self.url},
            headers=self.h(),
        ).json()
        self.repo_files = self.tmp_path / "orders"
        self.repo_files.mkdir()
        (self.repo_files / "Jenkinsfile").write_text(JENKINSFILE, encoding="utf-8")
        (self.repo_files / "pom.xml").write_text(
            "<project><artifactId>orders</artifactId></project>\n", encoding="utf-8"
        )
        self.fake = FakeProvider(answers=[ANSWER, ANSWER])

    def start(self):
        return self.client.post(
            f"/api/v1/projects/{self.project['id']}/apps/{self.app_row['id']}/ai/{AI_TASK}",
            json={},
            headers=self.h(),
        )

    def tasks(self) -> AiTasks:
        fake = self.fake

        class Factory(ProviderFactory):
            def for_organization(self, organization_id):
                return fake if super().for_organization(organization_id) else None

        @contextmanager
        def files(organization, app):
            yield LocalView(self.repo_files, "main")

        return AiTasks(self.app.state.db, self.app.state.sealer, None, Factory, files)

    def payload(self) -> dict:
        from app.core.db.models import App

        with self.app.state.db.session() as s:
            return payload_of(
                self.org["id"],
                s.get(App, self.app_row["id"]),
                AI_TASK,
                {},
                self.user_id,
            )

    def enable(self):
        self.client.put(
            "/api/v1/settings/ai",
            json={"enabled": True, "api_key": KEY},
            headers=self.h(),
        )

    def test_registered_with_the_install_permission(self):
        self.assertIn("adoption", task_names())
        self.assertEqual(task_spec("adoption").permission, "project.manage")

    def test_the_catalog_is_what_the_platform_accepts(self):
        known = catalog()

        self.assertIn("jenkins", known.ci)
        self.assertIn("bitbucket", known.ci)
        self.assertIn("docker", known.deploy_targets)
        self.assertIn("pypi", known.deploy_targets)
        self.assertEqual(
            known.checks, ("code-quality", "conventional-commit", "gitflow", "trivy")
        )
        self.assertIn("web", known.types)
        self.assertNotIn("empty", known.types)
        self.assertIn("kotlin", known.languages)

    def test_off_without_a_key(self):
        self.assertEqual(self.start().status_code, 409)

        with self.assertRaises(Forbidden):
            self.tasks().run(self.payload())

        self.assertEqual(self.fake.requests, [])

    def test_a_proposal_keeps_only_what_the_catalog_accepts(self):
        self.enable()
        result = self.tasks().run(self.payload())
        value = result["value"]

        self.assertEqual(
            (value["type"]["value"], value["language"]["value"], value["ci"]["value"]),
            ("web", "java", "jenkins"),
        )
        self.assertEqual([t["kind"] for t in value["deploy_targets"]], ["docker"])
        self.assertEqual([j["job"] for j in value["ci_jobs"]], ["Image"])
        self.assertEqual(
            [d["field"] for d in result["dropped"]], ["deploy_targets[1]", "ci_jobs[1]"]
        )
        self.assertIn("helm", result["dropped"][0]["reason"])
        self.assertIn("Jenkinsfile", result["evidence"])
        sent = "\n".join(i.content for i in self.fake.requests[0].inputs)
        self.assertIn("docker push", sent)

    def test_starting_needs_project_manage(self):
        from app.core.db.models import Member

        self.enable()

        with self.app.state.db.session() as s:
            s.query(Member).update({"role": "developer"})

        refused = self.start()
        self.assertEqual(refused.status_code, 403, refused.text)

    def test_started_by_an_admin_it_is_a_job(self):
        self.enable()
        started = self.start()

        self.assertEqual(started.status_code, 202, started.text)
        self.assertEqual(started.json()["task"], "adoption")
