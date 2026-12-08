"""Bulk adoption: a plan per app, one install pull request per repository, reruns that open nothing twice, and the state of each app."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any
from unittest import mock

from action_platform.core.context import PRRef
from action_platform.core.flow import hooks
from action_platform.core.flow.workflow import GitFlow
from action_platform.testing.fixtures import git, template_repo
from app.core.db.models import RegistryEntry
from tests.support import seat_everywhere
from tests.test_access import GateCase
from tests.test_briefs import ToolsExist

ARCHIVED = """#!/bin/sh
echo "This repository was archived so it is read-only." >&2
exit 1
"""


def remote(root: Path, name: str, files: dict[str, str], tag: str = "") -> Path:
    bare = root / "remotes" / f"{name}.git"
    git(root, "init", "-q", "--bare", "-b", "main", str(bare))
    work = root / "work" / name
    work.mkdir(parents=True)

    for rel, text in files.items():
        (work / rel).write_text(text, encoding="utf-8")

    git(work, "init", "-q", "-b", "main")
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "chore: init")

    if tag:
        git(work, "tag", tag)

    git(work, "remote", "add", "origin", bare.as_uri())
    git(work, "push", "-q", "--tags", "origin", "main")

    return bare


class AdoptionCase(ToolsExist, GateCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, RegistryEntry

        self.setenv(
            "ACTION_PLATFORM_TEMPLATES", str(template_repo(self.tmp_path / "official"))
        )
        self.project = self.client.post(
            "/api/v1/projects", json={"name": "Storefront"}, headers=self.h()
        ).json()["id"]
        self.remotes = {
            "shop": remote(
                self.tmp_path,
                "shop",
                {"pyproject.toml": '[project]\nname = "shop"\n'},
                tag="v1.4.0",
            ),
            "docs": remote(self.tmp_path, "docs", {"README.md": "docs\n"}),
            "done": remote(
                self.tmp_path,
                "done",
                {"platform.toml": '[project]\nname = "done"\n', "app.py": ""},
            ),
            "vault": remote(self.tmp_path, "vault", {"main.py": "print(1)\n"}),
        }
        hook = self.remotes["vault"] / "hooks" / "pre-receive"
        hook.write_text(ARCHIVED, encoding="utf-8")
        hook.chmod(0o755)

        with self.app.state.db.session() as s:
            for name, bare in self.remotes.items():
                s.add(
                    RegistryEntry(
                        id=f"r-{name}",
                        name=name,
                        url=bare.as_uri(),
                        default_branch="main",
                    )
                )
                s.add(
                    App(
                        id=f"a-{name}",
                        project_id=self.project,
                        registry_id=f"r-{name}",
                        name=name,
                    )
                )

        self.opened: list[str] = []

        def open_pr(flow, base=None, title=None, body=None, draft=False, config=None):
            flow.repo.push_upstream(flow.repo.branch)
            self.opened.append(flow.repo.branch)
            number = len(self.opened)

            return PRRef(number=number, url=f"https://code.example/pr/{number}")

        self.patch(GitFlow, "open_pr", open_pr)

    def install(self, **body) -> dict:
        from app.services.jobs.worker import Worker

        queued = self.client.post(
            f"/api/v1/projects/{self.project}/install", json=body, headers=self.h()
        )
        self.assertEqual(queued.status_code, 202, queued.text)
        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)
        done = self.client.get(
            f"/api/v1/jobs/{queued.json()['job']}", headers=self.h()
        ).json()
        self.assertEqual(done["status"], "done", done)

        return {r["name"]: r for r in done["result"]["apps"]} | {
            "_summary": done["result"]
        }

    def states(self) -> dict:
        res = self.client.get(
            f"/api/v1/projects/{self.project}/adoption", headers=self.h()
        )
        self.assertEqual(res.status_code, 200, res.text)

        return {r["name"]: r for r in res.json()}

    def branches(self, name: str) -> str:
        return subprocess.run(
            ["git", "ls-remote", "--heads", str(self.remotes[name])],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout


class AdoptionTest(AdoptionCase):
    def test_every_app_is_unchecked_before_a_run(self):
        self.assertEqual(
            {n: r["state"] for n, r in self.states().items()},
            {
                "shop": "unchecked",
                "docs": "unchecked",
                "done": "unchecked",
                "vault": "unchecked",
            },
        )

    def test_the_same_dry_run_asked_twice_joins_the_live_job(self):
        url = f"/api/v1/projects/{self.project}/install"
        first = self.client.post(url, json={"apps": ["a-shop"]}, headers=self.h())
        again = self.client.post(url, json={"apps": ["a-shop"]}, headers=self.h())
        other = self.client.post(url, json={"apps": ["a-docs"]}, headers=self.h())

        self.assertEqual(first.json()["job"], again.json()["job"])
        self.assertNotEqual(first.json()["job"], other.json()["job"])

    def test_a_dry_run_plans_each_app_and_pushes_nothing(self):
        result = self.install()

        shop = result["shop"]
        self.assertEqual(shop["state"], "missing")
        self.assertIn("platform.toml", shop["plan"]["created"])
        self.assertIn(".code_quality/", shop["plan"]["created"])
        self.assertEqual(shop["plan"]["language"], "python")
        self.assertEqual(shop["plan"]["ci"], "github")
        self.assertEqual(
            (shop["plan"]["version"], shop["plan"]["version_source"]),
            ("1.4.0", "tag v1.4.0"),
        )
        self.assertEqual(shop["plan"]["branch"], "chore/platform")
        self.assertEqual(result["docs"]["state"], "failed")
        self.assertTrue(result["docs"]["reason"].startswith("unknown language"))
        self.assertEqual(
            (result["done"]["state"], result["done"]["skipped"]), ("installed", True)
        )
        self.assertTrue(result["_summary"]["dry_run"])
        self.assertEqual(self.opened, [])
        self.assertNotIn("chore/platform", self.branches("shop"))

        states = self.states()
        self.assertEqual(
            {n: r["state"] for n, r in states.items()},
            {
                "shop": "missing",
                "docs": "failed",
                "done": "installed",
                "vault": "missing",
            },
        )
        self.assertEqual(states["shop"]["version"], "1.4.0")

    def test_confirm_opens_one_pull_request_per_repository_and_a_rerun_opens_none(self):
        result = self.install(dry_run=False)

        self.assertEqual(result["shop"]["state"], "pr_open")
        self.assertEqual(
            result["shop"]["pull_request"]["url"], "https://code.example/pr/1"
        )
        self.assertIn("chore/platform", self.branches("shop"))
        shown = subprocess.run(
            ["git", "show", "chore/platform:platform.toml"],
            cwd=self.remotes["shop"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout
        self.assertIn('name = "shop"', shown)
        self.assertEqual(result["vault"]["state"], "failed")
        self.assertTrue(result["vault"]["reason"].startswith("archived"))
        self.assertEqual(result["docs"]["state"], "failed")
        self.assertEqual(result["done"]["state"], "installed")
        self.assertEqual(result["_summary"]["opened"], 1)
        self.assertEqual(result["_summary"]["failed"], 2)

        with self.app.state.db.session() as s:
            self.assertEqual(s.get(RegistryEntry, "r-shop").branch, "chore/platform")
            self.assertEqual(s.get(RegistryEntry, "r-vault").branch, "")

        states = self.states()
        self.assertEqual(states["shop"]["state"], "pr_open")
        self.assertEqual(states["shop"]["pull_request"]["number"], 1)
        self.assertEqual(
            states["vault"]["reason"], "archived: the repository is read-only"
        )

        again = self.install(dry_run=False)

        self.assertEqual(
            (again["shop"]["state"], again["shop"]["skipped"]), ("pr_open", True)
        )
        self.assertEqual(again["shop"]["pull_request"]["number"], 1)
        self.assertEqual(again["_summary"]["opened"], 0)
        self.assertEqual(self.opened, ["chore/platform"])
        self.assertEqual(self.states()["shop"]["language"], "python")

    def test_a_merged_install_pull_request_reads_as_installed(self):
        from datetime import datetime

        from app.core.db.models import PullRequest

        self.install(dry_run=False, apps=["a-shop"])

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id="pr1",
                    app_id="a-shop",
                    number=1,
                    title="chore(platform): install the platform",
                    url="https://code.example/pr/1",
                    head="chore/platform",
                    base="main",
                    state="merged",
                    draft=False,
                    created_at=datetime(2026, 1, 1),
                    updated_at=datetime(2026, 1, 2),
                    source="github",
                )
            )

        self.assertEqual(self.states()["shop"]["state"], "installed")

    def test_the_install_commit_and_push_never_run_the_repository_hooks(self):
        self.patch(hooks, "shim", lambda _name, _python=None: "#!/bin/sh\nexit 1\n")

        result = self.install(dry_run=False, apps=["a-shop"])

        self.assertEqual(result["shop"]["state"], "pr_open", result["shop"])
        self.assertIn("chore/platform", self.branches("shop"))

    def test_only_the_apps_named_run(self):
        result = self.install(apps=["a-docs"])

        self.assertEqual([k for k in result if not k.startswith("_")], ["docs"])
        self.assertEqual(self.states()["shop"]["state"], "unchecked")

    def test_per_app_overrides_win_over_the_global_settings(self):
        result = self.install(
            type="worker",
            language="python",
            apps=[
                {"app_id": "a-shop", "type": "library", "ci": "gitlab"},
                {"app_id": "a-docs", "language": "none"},
                "a-vault",
            ],
        )

        shop = result["shop"]["plan"]
        self.assertEqual(
            (shop["type"], shop["language"], shop["ci"]),
            ("library", "python", "gitlab"),
        )
        docs = result["docs"]["plan"]
        self.assertEqual((docs["type"], docs["language"]), ("worker", ""))
        self.assertEqual(result["vault"]["plan"]["type"], "worker")

    def test_shell_and_none_install_without_a_language_template(self):
        result = self.install(
            apps=[
                {"app_id": "a-docs", "language": "shell"},
                {"app_id": "a-vault", "language": "none"},
            ],
        )

        docs = result["docs"]["plan"]
        self.assertEqual(
            (result["docs"]["state"], docs["language"]), ("missing", "shell")
        )
        self.assertNotIn(".code_quality/", docs["created"])
        self.assertIn("platform.toml", docs["created"])
        self.assertEqual(result["vault"]["plan"]["language"], "")

    def test_automation_and_empty_need_no_language(self):
        for type in ("automation", "empty"):
            with self.subTest(type=type):
                result = self.install(apps=["a-docs"], type=type)

                plan = result["docs"]["plan"]
                self.assertEqual(result["docs"]["state"], "missing")
                self.assertEqual((plan["type"], plan["language"]), (type, ""))
                self.assertNotIn(".code_quality/", plan["created"])

    def test_empty_never_detects_a_language(self):
        from action_platform.core.scaffold import installer

        with mock.patch.object(installer, "detect_language") as detected:
            result = self.install(apps=["a-shop"], type="empty")

        detected.assert_not_called()
        plan = result["shop"]["plan"]
        self.assertEqual((plan["type"], plan["language"]), ("empty", ""))
        self.assertNotIn(".code_quality/", plan["created"])

    def test_a_list_of_ids_keeps_working(self):
        result = self.install(apps=["a-shop"], type="worker")

        self.assertEqual(result["shop"]["plan"]["type"], "worker")

    def test_an_override_with_an_unknown_ci_or_app_is_refused(self):
        url = f"/api/v1/projects/{self.project}/install"

        self.assertEqual(
            self.client.post(
                url,
                json={"apps": [{"app_id": "a-shop", "ci": "travis"}]},
                headers=self.h(),
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                url, json={"apps": [{"app_id": "nope"}]}, headers=self.h()
            ).status_code,
            404,
        )

    def test_refusals(self):
        url = f"/api/v1/projects/{self.project}/install"
        self.assertEqual(
            self.client.post(
                url, json={"apps": ["nope"]}, headers=self.h()
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(url, json={"ci": "travis"}, headers=self.h()).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(url, json={"code": "a b"}, headers=self.h()).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/projects/nope/install", json={}, headers=self.h()
            ).status_code,
            404,
        )

        with self.app.state.db.session() as s:
            seat_everywhere(s, "developer")

        self.assertEqual(
            self.client.post(url, json={}, headers=self.h()).status_code, 403
        )
        self.assertEqual(
            self.client.get(
                f"/api/v1/projects/{self.project}/adoption", headers=self.h()
            ).status_code,
            200,
        )

    def prompt(self, app: str, **query):
        return self.client.get(
            f"/api/v1/projects/{self.project}/adoption/a-{app}/prompt",
            params=query,
            headers=self.h(),
        )

    def test_the_prompt_is_the_plan_of_the_dry_run_with_the_local_install(self):
        from app.services.projects.adoption import AdoptionPrompt, plan_of

        self.install(code="platform")

        res = self.prompt("shop")

        self.assertEqual(res.status_code, 200, res.text)
        self.assertTrue(res.headers["content-type"].startswith("text/markdown"))
        text = res.text
        self.assertIn("# Install the platform on shop", text)
        self.assertIn("- `platform.toml`", text)
        self.assertIn("(from tag v1.4.0)", text)
        self.assertIn(
            "action-platform install --type web --language python --ci github --version 1.4.0 --dry-run",
            text,
        )
        self.assertIn("`chore/platform`", text)
        self.assertIn("`pull_requests_open`", text)
        self.assertIn("`branches_push`", text)
        self.assertIn("with `action-platform push`", text)
        self.assertNotIn("git push", text)

        with self.app.state.db.session() as s:
            from app.core.db.models import App, Organization, Project

            app = s.get(App, "a-shop")
            plan = plan_of(
                s, s.query(Organization).one(), s.get(Project, self.project), app
            )
            builder = AdoptionPrompt(s)
            builder.build(s.get(Project, self.project), app, plan)

        self.assertToolsExist(builder.tools)

    def test_the_prompt_answers_json_and_names_a_job(self):
        queued = self.client.post(
            f"/api/v1/projects/{self.project}/install",
            json={},
            headers=self.h(),
        ).json()["job"]
        from app.services.jobs.worker import Worker

        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)

        res = self.client.get(
            f"/api/v1/projects/{self.project}/adoption/a-shop/prompt",
            params={"job": queued},
            headers={**self.h(), "Accept": "application/json"},
        )

        self.assertEqual(res.status_code, 200, res.text)
        self.assertIn("## The platform's plan", res.json()["markdown"])

    def test_an_app_without_a_plan_reads_its_reason(self):
        self.install()

        text = self.prompt("docs").text

        self.assertIn("Nothing to install on `docs`", text)
        self.assertIn("unknown language", text)
        self.assertNotIn("action-platform install", text)

    def test_the_prompt_needs_a_finished_dry_run_and_the_install_permission(self):
        self.assertEqual(self.prompt("shop").status_code, 404)
        self.install()
        self.assertEqual(self.prompt("nope").status_code, 404)
        self.assertEqual(self.prompt("shop", job="nope").status_code, 404)
        self.assertEqual(
            self.client.get(
                "/api/v1/projects/nope/adoption/a-shop/prompt", headers=self.h()
            ).status_code,
            404,
        )

        with self.app.state.db.session() as s:
            seat_everywhere(s, "developer")

        self.assertEqual(self.prompt("shop").status_code, 403)

    def plan(self, **query):
        return self.client.get(
            f"/api/v1/projects/{self.project}/install/plan",
            params=query,
            headers=self.h(),
        )

    def test_the_latest_plan_is_read_back_by_job(self):
        from app.services.jobs.worker import Worker

        self.assertEqual(self.plan().status_code, 404)
        self.assertIn("projects_preview", self.plan().json()["detail"])
        first = self.client.post(
            f"/api/v1/projects/{self.project}/install", json={}, headers=self.h()
        ).json()["job"]
        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)
        self.install(type="library")

        latest = self.plan().json()
        apps = {r["name"]: r for r in latest["apps"]}
        self.assertEqual(latest["branch"], "chore/platform")
        self.assertEqual(apps["shop"]["plan"]["type"], "library")
        self.assertEqual(apps["docs"]["state"], "failed")
        self.assertIsNone(apps["docs"]["plan"])

        named = self.plan(job=first).json()
        self.assertEqual(named["job"], first)
        self.assertEqual(
            {r["name"]: r["plan"]["type"] for r in named["apps"] if r["plan"]},
            {"shop": "web", "vault": "web"},
        )
        self.assertEqual(self.plan(job="nope").status_code, 404)

        with self.app.state.db.session() as s:
            seat_everywhere(s, "developer")

        self.assertEqual(self.plan().status_code, 403)

    def test_mcp_starts_the_dry_run_and_reads_its_plan(self):
        import asyncio
        import io
        import urllib.error

        from action_platform.mcp.server import REMOTE_INSTRUCTIONS, MCPServer
        from action_platform.mcp.tools import remote as remote_tools
        from action_platform.remote import client
        from action_platform.remote.client import Remote
        from app.services.jobs.worker import Worker
        from tests.test_remote_tools import SERVER, Answer

        def urlopen(req, timeout=None):
            res = self.client.request(
                req.get_method(),
                req.full_url.removeprefix(SERVER),
                content=req.data,
                headers=dict(req.header_items()),
            )

            if res.status_code >= 400:
                raise urllib.error.HTTPError(
                    req.full_url,
                    res.status_code,
                    res.reason_phrase,
                    res.headers,
                    io.BytesIO(res.content),
                )

            return Answer(res.content)

        self.patch(client.destination, "urlopen", urlopen)
        server = MCPServer("action-platform", instructions=REMOTE_INSTRUCTIONS)
        remote_tools.register(
            server, Remote(SERVER, self.token("read,write,release,admin"))
        )

        def call(tool, **args):
            result = asyncio.run(server.call_tool(tool, args))
            content = result.structured_content or {}

            return content["result"] if set(content) == {"result"} else content

        queued = call(
            "projects_preview",
            project=self.project,
            apps=["r-shop", "a-docs"],
            overrides={"r-shop": {"type": "library"}},
        )
        Worker(self.app.state.db, self.app.state.secrets, "test").run(once=True)
        self.assertEqual(call("job_status", job_id=queued["job"])["status"], "done")

        plan = call("projects_plan", project=self.project)
        apps = {r["name"]: r for r in plan["apps"]}
        self.assertEqual(plan["job"], queued["job"])
        self.assertEqual(set(apps), {"shop", "docs"})
        self.assertEqual(apps["shop"]["plan"]["type"], "library")
        self.assertEqual(self.opened, [])
        self.assertNotIn("chore/platform", self.branches("shop"))

        text = call("apps_adopt", id="r-shop")
        self.assertIn("`projects_preview`", text)
        self.assertIn("`projects_plan`", text)


SITE = """# kept as written
[project]
name = "site"
type = "docs"
ci = "none"
language = "python"

[source_host]
kind = "github"
repo = "acme/site"

[release]
strategy = "semver"
changelog = "conventional"
"""


class UpdateTest(AdoptionCase):
    def setUp(self):
        super().setUp()
        from app.core.db.models import App, RegistryEntry

        self.remotes["site"] = remote(
            self.tmp_path,
            "site",
            {
                "platform.toml": SITE,
                "pyproject.toml": '[project]\nname = "site"\n',
                "LAST_VERSION": "0.3.0\n",
                "README.md": "site\n",
            },
        )

        with self.app.state.db.session() as s:
            s.add(
                RegistryEntry(
                    id="r-site",
                    name="site",
                    url=self.remotes["site"].as_uri(),
                    default_branch="main",
                )
            )
            s.add(
                App(
                    id="a-site",
                    project_id=self.project,
                    registry_id="r-site",
                    name="site",
                )
            )

    def show(self, ref: str) -> str:
        return subprocess.run(
            ["git", "show", ref],
            cwd=self.remotes["site"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        ).stdout

    def prompt(self, app: str) -> Any:
        return self.client.get(
            f"/api/v1/projects/{self.project}/adoption/a-{app}/prompt",
            headers=self.h(),
        )

    def test_a_check_reads_the_settings_and_keeps_it_installed(self):
        result = self.install(apps=["a-site"])

        site = result["site"]
        self.assertEqual((site["state"], site["skipped"]), ("installed", True))
        self.assertEqual(
            site["settings"], {"type": "docs", "language": "python", "ci": "none"}
        )
        state = self.states()["site"]
        self.assertEqual(
            (state["state"], state["type"], state["language"], state["ci"]),
            ("installed", "docs", "python", "none"),
        )

    def test_the_same_settings_or_only_defaults_change_nothing(self):
        same = self.install(
            apps=[
                {"app_id": "a-site", "type": "docs", "language": "python", "ci": "none"}
            ]
        )
        defaults = self.install(apps=[{"app_id": "a-site"}], ci=None)

        self.assertEqual(same["site"]["state"], "installed")
        self.assertEqual(defaults["site"]["state"], "installed")
        self.assertIsNone(same["site"]["plan"])

    def test_a_run_level_setting_named_explicitly_counts(self):
        result = self.install(apps=["a-site"], type="web")

        self.assertEqual(result["site"]["state"], "update")
        self.assertEqual(
            result["site"]["plan"]["changes"],
            [{"field": "type", "from": "docs", "to": "web"}],
        )

    def test_a_dry_run_plans_the_changed_settings_and_pushes_nothing(self):
        result = self.install(
            apps=[{"app_id": "a-site", "type": "web", "ci": "github"}]
        )

        site = result["site"]
        plan = site["plan"]
        self.assertEqual((site["state"], site["skipped"]), ("update", False))
        self.assertEqual(
            plan["changes"],
            [
                {"field": "type", "from": "docs", "to": "web"},
                {"field": "ci", "from": "none", "to": "github"},
            ],
        )
        self.assertEqual((plan["type"], plan["ci"]), ("web", "github"))
        self.assertIn("platform.toml", plan["kept"])
        self.assertIn(".github/workflows/code-quality.yml", plan["created"])
        self.assertNotIn("platform.toml", plan["created"])
        self.assertEqual(self.opened, [])
        self.assertNotIn("chore/platform", self.branches("site"))
        self.assertEqual(self.states()["site"]["state"], "installed")
        self.assertEqual(self.states()["site"]["type"], "docs")

        plan_read = self.client.get(
            f"/api/v1/projects/{self.project}/install/plan", headers=self.h()
        ).json()
        read = {r["name"]: r for r in plan_read["apps"]}["site"]
        self.assertEqual(read["state"], "update")
        self.assertEqual(read["settings"]["type"], "docs")

        text = self.prompt("site").text
        self.assertIn("# Update the platform settings of site", text)
        self.assertIn("- `type`: `docs` → `web`", text)
        self.assertIn("`chore(platform): update the platform settings`", text)

    def test_confirm_rewrites_only_the_changed_keys_and_opens_one_pull_request(self):
        result = self.install(
            dry_run=False,
            apps=[{"app_id": "a-site", "type": "web", "ci": "github"}],
        )

        site = result["site"]
        self.assertEqual((site["state"], site["change"]), ("pr_open", "update"))
        self.assertEqual(site["pull_request"]["number"], 1)
        self.assertEqual(self.opened, ["chore/platform"])
        self.assertEqual(
            self.show("chore/platform:platform.toml"),
            SITE.replace('type = "docs"', 'type = "web"').replace(
                'ci = "none"', 'ci = "github"'
            ),
        )
        self.assertEqual(self.show("chore/platform:README.md"), "site\n")
        self.assertEqual(self.show("chore/platform:LAST_VERSION"), "0.3.0\n")
        self.assertIn(
            "name:", self.show("chore/platform:.github/workflows/gitflow.yml")
        )
        log = self.show("chore/platform").splitlines()
        self.assertIn("    chore(platform): update the platform settings", log)

        state = self.states()["site"]
        self.assertEqual((state["state"], state["change"]), ("pr_open", "update"))
        self.assertEqual(state["pull_request"]["number"], 1)

        again = self.install(
            dry_run=False,
            apps=[{"app_id": "a-site", "type": "web", "ci": "github"}],
        )
        self.assertEqual(
            (again["site"]["state"], again["site"]["skipped"]), ("pr_open", True)
        )
        self.assertEqual(self.opened, ["chore/platform"])
        self.assertEqual(self.states()["site"]["change"], "update")

    def test_a_closed_settings_pull_request_leaves_the_app_installed(self):
        from datetime import datetime

        from app.core.db.models import PullRequest

        self.install(dry_run=False, apps=[{"app_id": "a-site", "type": "web"}])

        with self.app.state.db.session() as s:
            s.add(
                PullRequest(
                    id="pr1",
                    app_id="a-site",
                    number=1,
                    title="chore(platform): update the platform settings",
                    url="https://code.example/pr/1",
                    head="chore/platform",
                    base="main",
                    state="closed",
                    draft=False,
                    created_at=datetime(2026, 1, 1),
                    updated_at=datetime(2026, 1, 2),
                    source="github",
                )
            )

        state = self.states()["site"]
        self.assertEqual(state["state"], "installed")
        self.assertEqual(state["reason"], "settings pull request #1 was closed")

    def test_language_none_matches_the_empty_language(self):
        from app.services.projects.adoption.install import InstallOptions, changes_of

        current = {"type": "docs", "language": "", "ci": "none"}

        self.assertEqual(
            changes_of(
                current,
                InstallOptions(language="none", chosen=frozenset({"language"})),
            ),
            [],
        )
        self.assertEqual(
            changes_of(current, InstallOptions(type="web")),
            [],
        )


class ReasonTest(GateCase):
    def test_reasons_name_archived_and_permission_refusals(self):
        from app.services.projects.adoption.install import reason_of

        denied = subprocess.CalledProcessError(
            128,
            ["git", "push"],
            "",
            "remote: Permission to acme/shop.git denied to bot.\nfatal: unable to access\n",
        )

        self.assertEqual(
            reason_of(denied),
            "no permission: remote: Permission to acme/shop.git denied to bot.",
        )
        self.assertEqual(reason_of(ValueError("boom\nmore")), "boom")
