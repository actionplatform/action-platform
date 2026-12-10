"""`action-platform hub`: lint and publish here, search, info, install, export and yank against an in-memory hub."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from action_platform.cli.setup import app
from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages
from action_platform.plugins.installer import PipInstaller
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


@pytest.fixture
def project(monkeypatch, tmp_path):
    root = tmp_path / "checkout"
    root.mkdir()
    monkeypatch.chdir(root)

    return root


def tree(folder: Path) -> dict[str, bytes]:
    return packages.read(folder)


def test_install_is_a_dry_run_that_writes_nothing(hub, skill, project):
    published(hub, skill)

    result = run("install", "pdf", "--scope", "project")

    assert result.exit_code == 0
    assert "dry run" in result.stdout
    assert "SKILL.md" in result.stdout
    assert list(project.iterdir()) == []
    assert [c[0] for c in hub.calls if c[0] in ("download", "install")] == []


def test_install_dry_run_flag_writes_nothing(hub, skill, project):
    published(hub, skill)

    result = run("install", "pdf", "--scope", "project", "--dry-run")

    assert result.exit_code == 0
    assert list(project.iterdir()) == []


def test_install_creates_the_folder_and_the_sha256_matches(hub, skill, project):
    published(hub, skill)

    result = run("install", "pdf", "--scope", "project", "--yes")

    folder = project / ".claude" / "skills" / "pdf"
    assert result.exit_code == 0
    assert tree(folder) == skill_files()
    assert packages.sha256(packages.pack(tree(folder))) == hub.versions["i1"][0].sha256
    assert hub.calls[-1] == ("install", "i1", "claude", "1.0.0")


def test_install_for_the_user_goes_under_home(
    hub, skill, project, tmp_path, monkeypatch
):
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    published(hub, skill)

    assert run("install", "pdf", "--yes").exit_code == 0

    assert (home / ".claude" / "skills" / "pdf" / "SKILL.md").is_file()


def test_install_for_another_target_uses_its_folder(hub, skill, project):
    published(hub, skill)

    result = run("install", "pdf", "--scope", "project", "-t", "codex", "--yes")

    assert result.exit_code == 0
    assert (project / ".agents" / "skills" / "pdf" / "SKILL.md").is_file()


def test_install_refuses_an_unknown_target(hub, skill, project):
    published(hub, skill)

    result = run("install", "pdf", "--scope", "project", "-t", "nope", "--yes")

    assert result.exit_code != 0
    assert list(project.iterdir()) == []


def test_install_refuses_a_download_whose_sha256_differs(hub, skill, project):
    published(hub, skill)
    hub.tamper = True

    result = run("install", "pdf", "--scope", "project", "--yes")

    assert result.exit_code != 0
    assert list(project.iterdir()) == []
    assert not any(c[0] == "install" for c in hub.calls)


def test_install_keeps_what_is_there_unless_forced(hub, skill, project):
    published(hub, skill)
    folder = project / ".claude" / "skills" / "pdf"
    folder.mkdir(parents=True)
    (folder / "mine.txt").write_text("mine", encoding="utf-8")

    kept = run("install", "pdf", "--scope", "project", "--yes")

    assert kept.exit_code != 0
    assert (folder / "mine.txt").is_file()

    forced = run("install", "pdf", "--scope", "project", "--yes", "--force")

    assert forced.exit_code == 0
    assert not (folder / "mine.txt").exists()
    assert (folder / "SKILL.md").is_file()


def test_install_skips_a_yanked_version(hub, skill, project):
    published(hub, skill)
    (skill / "SKILL.md").write_bytes(skill_files("1.1.0")["SKILL.md"])
    published(hub, skill)
    hub.hub_yank("i1", "1.1.0")

    result = run("install", "pdf", "--scope", "project", "--yes")

    assert result.exit_code == 0
    assert hub.calls[-1] == ("install", "i1", "claude", "1.0.0")
    assert b"version: 1.0.0" in (project / ".claude/skills/pdf/SKILL.md").read_bytes()


def add_item(hub, kind: str, slug: str, files: dict[str, bytes]) -> None:
    row = hub.hub_create_item(
        {"kind": kind, "slug": slug, "name": slug, "description": "d"}
    )
    content = packages.pack(files)
    hub.hub_publish(row.id, "1.0.0", content, packages.sha256(content), [])


def test_install_a_plugin_goes_through_pip(hub, project, monkeypatch):
    manifest = {"name": "aws", "version": "1.0.0", "pypi": "apx-aws"}
    add_item(hub, "plugin", "aws", {"plugin.json": json.dumps(manifest).encode()})
    hub.versions["i1"][0].manifest = manifest
    specs: list[str] = []
    monkeypatch.setattr(PipInstaller, "install", lambda self, spec: specs.append(spec))

    dry = run("install", "aws")
    real = run("install", "aws", "--yes")

    assert "pip install apx-aws==1.0.0" in dry.stdout
    assert specs == ["apx-aws==1.0.0"]
    assert real.exit_code == 0
    assert hub.calls[-1][0] == "install"


def test_install_an_asset_needs_a_path(hub, project):
    add_item(hub, "asset", "logo", {"asset.json": b"{}", "logo.png": b"png"})

    without = run("install", "logo", "--yes")
    given = run("install", "logo", "--path", str(project / "assets" / "logo"), "--yes")

    assert without.exit_code != 0
    assert given.exit_code == 0
    assert (project / "assets" / "logo" / "logo.png").read_bytes() == b"png"


def test_export_writes_the_rendered_folder(hub, skill, project):
    published(hub, skill)

    result = run("export", "pdf", "--target", "claude", "--out", "out")

    assert result.exit_code == 0
    assert tree(project / "out") == skill_files()
    assert not any(c[0] == "install" for c in hub.calls)


def test_export_writes_a_zip_and_defaults_the_name(hub, skill, project):
    published(hub, skill)

    zipped = run("export", "pdf", "-t", "codex", "--out", "pdf.zip")
    folder = run("export", "pdf", "-t", "codex")

    assert packages.unpack((project / "pdf.zip").read_bytes()) == skill_files()
    assert zipped.exit_code == 0
    assert folder.exit_code == 0
    assert (project / "pdf-codex" / "SKILL.md").is_file()


def test_export_refuses_a_package_that_is_not_a_skill(hub, project):
    add_item(hub, "asset", "logo", {"asset.json": b"{}"})

    assert run("export", "logo", "-t", "claude").exit_code != 0


def test_yank_is_a_dry_run_without_yes(hub, skill):
    published(hub, skill)

    result = run("yank", "pdf", "1.0.0")

    assert result.exit_code == 0
    assert "dry run" in result.stdout
    assert hub.versions["i1"][0].yanked_at is None
    assert not any(c[0] == "yank" for c in hub.calls)


def test_yank_yes_withdraws_the_version(hub, skill):
    published(hub, skill)

    result = run("yank", "pdf", "1.0.0", "--yes")

    assert result.exit_code == 0
    assert hub.calls[-1] == ("yank", "i1", "1.0.0")
    assert hub.versions["i1"][0].yanked_at is not None
    assert "yanked" in run("info", "pdf").stdout


def test_yank_of_an_unknown_version_or_a_yanked_one(hub, skill):
    published(hub, skill)

    missing = run("yank", "pdf", "9.9.9", "--yes")
    run("yank", "pdf", "1.0.0", "--yes")
    again = run("yank", "pdf", "1.0.0", "--yes")

    assert missing.exit_code != 0
    assert again.exit_code == 0
    assert "already yanked" in again.stdout
    assert [c[0] for c in hub.calls].count("yank") == 1
