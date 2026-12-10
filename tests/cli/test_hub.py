"""`action-platform hub`: lint and publish here, search, info, install, export and yank against an in-memory hub."""

from __future__ import annotations

from pathlib import Path

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages
from action_platform.remote import client
from tests.cli.hub_fake import SKILL, FakeHub, skill_files


def run(*args: str):
    return CliRunner().invoke(app, ["hub", *args])


@pytest.fixture
def hub(monkeypatch):
    found = FakeHub()
    monkeypatch.setattr(
        client.Remote, "from_credentials", classmethod(lambda cls: found)
    )

    return found


@pytest.fixture
def skill(tmp_path) -> Path:
    folder = tmp_path / "pdf"

    for name, content in skill_files().items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    return folder


def test_lint_accepts_a_good_skill_with_exit_zero(skill):
    result = run("lint", str(skill))

    assert result.exit_code == 0
    assert "score" in result.stdout
    assert "accepted" in result.stdout


def test_lint_rejects_a_broken_skill_with_a_non_zero_exit(skill):
    (skill / "SKILL.md").write_text("no frontmatter here", encoding="utf-8")

    result = run("lint", str(skill))

    assert result.exit_code == 1
    assert "rejected" in result.stdout
    assert "hard" in result.stdout


def test_lint_per_target_and_unknown_target(skill):
    ok = run("lint", str(skill), "--target", "codex")
    unknown = run("lint", str(skill), "--target", "nope")

    assert ok.exit_code == 0
    assert "codex" in ok.stdout
    assert unknown.exit_code != 0


def test_lint_a_folder_without_a_manifest_fails(tmp_path):
    (tmp_path / "notes.txt").write_text("x", encoding="utf-8")

    assert run("lint", str(tmp_path)).exit_code != 0


def test_publish_dry_run_lints_and_sends_nothing(hub, skill):
    result = run("publish", str(skill), "--dry-run")

    assert result.exit_code == 0
    assert "dry run" in result.stdout
    assert [call[0] for call in hub.calls] == ["items"]
    assert hub.items == []


def test_publish_is_a_dry_run_without_yes(hub, skill):
    run("publish", str(skill))

    assert hub.archives == {}


def test_publish_dry_run_goes_on_when_the_platform_is_unreachable(monkeypatch, skill):
    def refuse(cls):
        raise ActionPlatformError("not logged in")

    monkeypatch.setattr(client.Remote, "from_credentials", classmethod(refuse))

    result = run("publish", str(skill), "--dry-run")

    assert result.exit_code == 0
    assert "skipped" in result.stdout


def test_publish_yes_creates_the_item_and_uploads_the_zip(hub, skill):
    result = run("publish", str(skill), "--yes")

    assert result.exit_code == 0
    assert [call[0] for call in hub.calls][-2:] == ["create", "publish"]
    sent = hub.archives[("i1", "1.0.0")]
    assert packages.unpack(sent)["SKILL.md"] == SKILL.encode()
    assert hub.items[0].slug == "pdf"


def test_publish_a_rejected_package_sends_nothing(hub, skill):
    (skill / "SKILL.md").write_text("broken", encoding="utf-8")

    result = run("publish", str(skill), "--yes")

    assert result.exit_code == 1
    assert hub.archives == {}
    assert hub.items == []


def test_publish_a_version_that_is_not_greater_is_refused(hub, skill):
    run("publish", str(skill), "--yes")

    again = run("publish", str(skill), "--yes")

    assert again.exit_code != 0
    assert len(hub.archives) == 1


def test_publish_dry_run_and_yes_are_opposites(hub, skill):
    assert run("publish", str(skill), "--yes", "--dry-run").exit_code != 0


def test_publish_refuses_a_symlink(hub, skill, tmp_path):
    (skill / "link.txt").symlink_to(tmp_path)

    result = run("publish", str(skill), "--yes")

    assert result.exit_code != 0
    assert hub.archives == {}


def test_the_archive_is_the_same_for_the_same_files():
    files = skill_files()

    assert packages.pack(files) == packages.pack(dict(reversed(files.items())))
    assert packages.unpack(packages.pack(files)) == files


def published(hub, skill):
    assert run("publish", str(skill), "--yes").exit_code == 0


def test_search_lists_the_items_with_their_newest_version(hub, skill):
    published(hub, skill)

    result = run("search")

    assert result.exit_code == 0
    assert "pdf" in result.stdout
    assert "1.0.0" in result.stdout
    assert "skill" in result.stdout


def test_search_passes_the_filters_to_the_platform(hub, skill):
    published(hub, skill)

    result = run(
        "search", "-q", "pdf", "--kind", "skill", "--scope", "organization", "-t", "x"
    )

    assert hub.calls[-1] == ("items", "skill", "organization", "x", "pdf")
    assert "no items" in result.stdout


def test_info_shows_the_item_and_every_version(hub, skill):
    published(hub, skill)

    result = run("info", "pdf")

    assert result.exit_code == 0
    assert "pdf" in result.stdout
    assert "1.0.0" in result.stdout
    assert packages.sha256(hub.archives[("i1", "1.0.0")]) in result.stdout


def test_info_of_an_unknown_item_fails(hub):
    result = run("info", "ghost")

    assert result.exit_code != 0
