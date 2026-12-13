"""Base class for API tests: an app registry under a temporary AP_HOME and a TestClient over the built app."""

from __future__ import annotations

import atexit
import functools
import json
import shutil
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock
from urllib.parse import unquote, urlparse

from sqlalchemy import Engine, event

from action_platform.abc.ci_runner import CIRunner
from action_platform.core.exception import ProviderError
from action_platform.core.flow.local.repository import Repository
from action_platform.core.scaffold.scaffolder import Scaffolder
from action_platform.testing.fixtures import TempCase, git, platform_repo


@functools.cache
def _template_root() -> Path:
    root = Path(tempfile.mkdtemp(prefix="ap-test-template-")).resolve()
    atexit.register(shutil.rmtree, root, ignore_errors=True)

    return root


@functools.cache
def _database_template() -> Path:
    from app.core.db import Database

    probe = Database("sqlite://")
    head = probe.head_revision()
    probe.dispose()
    path = _template_root() / f"migrated-{head}.db"
    database = Database(f"sqlite:///{path}")
    database.migrate()
    database.dispose()

    return path


def migrated_url(path: Path) -> str:
    """A `sqlite:///` url for `path`, a copy of a database migrated once per process."""
    shutil.copyfile(_database_template(), path)

    return f"sqlite:///{path}"


@functools.cache
def _repo_template() -> Path:
    root = _template_root() / "repo"
    root.mkdir()

    return platform_repo(root)


def seeded_repo(root: Path) -> Path:
    """What `platform_repo(root)` builds, copied from one built once per process."""
    return Path(shutil.copytree(_repo_template(), root / "demo", symlinks=True))


try:
    from fastapi.testclient import TestClient
except ImportError:
    TestClient = None


class ServerRunner(CIRunner):
    """The runner a CI server's plugin registers, standing in for it: built from the CI host's url and credentials, answering what a test patches on it."""

    name = "jenkins"

    def __init__(self, base_url: str, token=None, username=None) -> None:
        if not base_url:
            raise ProviderError("jenkins needs a base_url")

        self.base_url = base_url.rstrip("/")
        self.token = token
        self.username = username

    def test(self) -> None:
        return None

    def runs(self, job: str, limit: int = 50):
        return []


def plug_ci_server(case: unittest.TestCase) -> None:
    patch = mock.patch(
        "action_platform.core.module.load_ci_runners",
        return_value={ServerRunner.name: ServerRunner},
    )
    patch.start()
    case.addCleanup(patch.stop)


def plug_plugins_index(case: unittest.TestCase, found: dict | None = None) -> None:
    """The plugins index the catalog reads, answered from memory: `found` is the published `index.json`, None an index nobody can reach."""
    from app.services.integrations.plugins import manager

    manager.unreadable_until = 0.0
    patch = mock.patch.object(manager.plugins_index, "get", lambda: found)
    patch.start()
    case.addCleanup(patch.stop)
    case.addCleanup(setattr, manager, "unreadable_until", 0.0)


_registrations: dict[tuple[str, str], tuple[str, str, str, str]] = {}


def _fingerprint(url: str) -> str | None:
    """The HEAD and every ref of the local repository a `file://` url names, the same for every copy of one repository."""
    if not url.startswith("file://"):
        return None

    git_dir = Path(unquote(urlparse(url).path)) / ".git"

    if not git_dir.is_dir():
        return None

    parts = [(git_dir / "HEAD").read_text()]
    packed = git_dir / "packed-refs"

    if packed.exists():
        parts.append(packed.read_text())

    for ref in sorted((git_dir / "refs").rglob("*")):
        if ref.is_file():
            parts.append(f"{ref.relative_to(git_dir)} {ref.read_text()}")

    return "\n".join(parts)


def _registration_key(url: str) -> tuple[str, str] | None:
    from action_platform.core.flow import gitflow

    found = _fingerprint(url)

    if found is None:
        return None

    rules = gitflow.current()
    names = [n for n in dir(rules) if not n.startswith("_")]
    values = [getattr(rules, n) for n in names]
    settings = [
        (n, sorted(v) if isinstance(v, set) else v)
        for n, v in zip(names, values, strict=True)
        if not callable(v)
    ]

    return found, repr(settings)


@contextmanager
def _quick_registration() -> Iterator[None]:
    """Adding an app whose repository was already added once in this process reuses that clone's branch and snapshot instead of cloning it twice again."""
    from action_platform.core.flow.local.git import UnsafeUrl, check_remote_url
    from app.repositories.workspace.registry import Entry, name_from_url
    from app.repositories.workspace.snapshots import SnapshotStore
    from app.services.projects.apps.inventory import AppInventory
    from app.services.workspace.checkout import Workspaces

    adopt = Workspaces.adopt
    snapshot = AppInventory._snapshot
    fresh: dict[str, tuple[tuple[str, str], str]] = {}
    reused: dict[str, tuple[str, str]] = {}

    def quick_adopt(self, url, name=None, require_manifest=True):
        url = url.strip()
        key = _registration_key(url) if require_manifest else None

        if key is None or self.registry.by_url(url) is not None:
            return adopt(self, url, name, require_manifest)

        if key not in _registrations:
            entry = adopt(self, url, name, require_manifest)
            fresh[entry.id] = (key, entry.default_branch)

            return entry

        try:
            check_remote_url(url)
        except UnsafeUrl:
            return adopt(self, url, name, require_manifest)

        entry = self.registry.register(
            Entry(
                id=self.registry.new_id(),
                name=name or name_from_url(url),
                url=url,
                default_branch=_registrations[key][0],
            )
        )
        reused[entry.id] = key

        return entry

    def quick_snapshot(self, id):
        store = SnapshotStore(self.registry.store.database)

        if id in reused:
            _, template_id, template_url, data = _registrations[reused.pop(id)]
            url = self.registry.get(id).url
            store.set(
                id, json.loads(data.replace(template_id, id).replace(template_url, url))
            )

            return

        snapshot(self, id)
        adopted = fresh.pop(id, None)
        found = store.get(id) if adopted is not None else None

        if found is not None:
            key, branch = adopted
            url = self.registry.get(id).url
            _registrations[key] = (branch, id, url, json.dumps(found[0]))

    with (
        mock.patch.object(Workspaces, "adopt", quick_adopt),
        mock.patch.object(AppInventory, "_snapshot", quick_snapshot),
    ):
        yield


def register_app(app, url: str) -> str:
    """Registers `url` on `app`'s registry as the platform does when an app is added, and returns its registry id."""
    from app.services.wiring import Wiring

    state = app.state

    with _quick_registration():
        return (
            Wiring(state.db, state.sealer, state.public_url).apps().add(url, None)["id"]
        )


def registered_apps(app) -> list[dict]:
    """Every app on `app`'s registry."""
    from app.services.wiring import Wiring

    state = app.state

    return Wiring(state.db, state.sealer, state.public_url).apps().list()


@unittest.skipUnless(TestClient, "fastapi is not installed")
class ApiCase(TempCase):
    """`self.client` talks to a fresh API; `self.repo` / `self.url` are a platform project reachable as file://."""

    def setUp(self):
        super().setUp()
        from app.api.app import build

        self.setenv("AP_HOME", str(self.tmp_path / "home"))
        self.setenv(
            "AP_WORKSPACES",
            str(self.tmp_path / "home" / "action-platform" / "workspaces"),
        )
        self.setenv("AP_WORKSPACE_TTL", "0")
        self.setenv("AP_ALLOW_UNAUTHENTICATED", "1")
        self.setenv("AP_ALLOW_FILE_URLS", "1")
        self.repo = seeded_repo(self.tmp_path)
        self.url = self.repo.as_uri()
        self.client = TestClient(
            build(database_url=migrated_url(self.tmp_path / "api.db"))
        )

    def add_app(self, on_main: bool = True) -> str:
        if on_main:
            git(self.repo, "checkout", "-q", "main")

        with _quick_registration():
            res = self.client.post("/api/apps", json={"url": self.url})

        assert res.status_code == 201, res.text

        return res.json()["id"]

    def fake_push(self):
        """Make `init` push into a bare repository under the temp dir instead of a code host."""
        remotes = self.tmp_path / "remotes"
        remotes.mkdir(exist_ok=True)
        self.pushed_private: list[bool] = []

        def push(path, private=False, branch="main", credentials=None):
            self.pushed_private.append(private)
            remote = remotes / f"{path.name}.git"
            git(remotes, "init", "-q", "--bare", str(remote))
            repo = Repository.init(path, branch="main")
            repo.add_all()
            repo.commit("chore: bootstrap project from action-platform")
            repo.add_remote(remote.as_uri())
            repo.push_upstream("main")

            return remote.as_uri()

        self.patch(Scaffolder, "push", staticmethod(push))

    @property
    def workspaces(self):
        return self.tmp_path / "home" / "action-platform" / "workspaces"


def seat_everywhere(s, role: str, user_id: str | None = None) -> None:
    """On session `s`: every member (or only `user_id`) becomes an organization member whose only access is `role` in a team that owns every project of their organization."""
    from app.core.db.models import Member, Project, Team, TeamMember

    query = s.query(Member)
    members = (query.filter_by(user_id=user_id) if user_id else query).all()

    if role in ("owner", "admin", "member"):
        for member in members:
            member.role = role

        s.flush()

        return

    for org in {m.organization_id for m in members}:
        team_id = f"team-{org}"

        if s.get(Team, team_id) is None:
            s.add(
                Team(id=team_id, organization_id=org, name="Everyone", slug="everyone")
            )
            s.flush()

        for project in s.query(Project).filter_by(organization_id=org):
            project.team_id = team_id

    for member in members:
        member.role = "member"
        team_id = f"team-{member.organization_id}"
        seat = (
            s.query(TeamMember)
            .filter_by(team_id=team_id, user_id=member.user_id)
            .first()
        )

        if seat is None:
            s.add(
                TeamMember(
                    id=f"{team_id}-{member.user_id}",
                    team_id=team_id,
                    user_id=member.user_id,
                    role=role,
                )
            )
        else:
            seat.role = role

    s.flush()


@contextmanager
def counted_queries(engine: Engine) -> Iterator[list[str]]:
    """The statements `engine` runs inside the block, in order, each on one line."""
    statements: list[str] = []

    def record(_conn, _cursor, statement, *_args) -> None:
        statements.append(" ".join(statement.split()))

    event.listen(engine, "before_cursor_execute", record)

    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)
