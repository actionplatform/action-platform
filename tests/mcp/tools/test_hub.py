"""The hub tools: search reads, publish and install are dry runs until `dry_run=false`, and a refusal from the platform reaches the agent as it is."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from action_platform.core.exception import ActionPlatformError
from action_platform.core.hub import package as packages
from tests.cli.hub_fake import SKILL, FakeHub, skill_files
from tests.mcp.support import HAS_MCP

pytestmark = pytest.mark.skipif(not HAS_MCP, reason="mcp is not installed")


def build(remote: Any):
    from action_platform.mcp.server import MCPServer
    from action_platform.mcp.tools import remote as remote_tools

    server = MCPServer("action-platform")
    remote_tools.register(server, remote)

    return server


def call(server, tool: str, **args: Any):
    result = asyncio.run(server.call_tool(tool, args))

    if result.structured_content:
        return result.structured_content.get("result", result.structured_content)

    return json.loads(result.content[0].text)


def failure(server, tool: str, **args: Any) -> str:
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError) as error:
        call(server, tool, **args)

    return str(error.value)


@pytest.fixture
def hub():
    return FakeHub()


@pytest.fixture
def server(hub):
    return build(hub)


@pytest.fixture
def skill(tmp_path) -> Path:
    folder = tmp_path / "pdf"

    for name, content in skill_files().items():
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)

    return folder


@pytest.fixture
def home(tmp_path) -> Path:
    return tmp_path / "installed"


def sent(hub: FakeHub) -> list[str]:
    return [c[0] for c in hub.calls if c[0] in ("create", "publish", "install")]


def published(server, skill: Path) -> None:
    call(server, "hub_publish", path=str(skill), dry_run=False)


def test_search_passes_the_filters_and_answers_the_rows(server, hub, skill):
    published(server, skill)
    hub.calls.clear()

    found = call(server, "hub_search", query="pdf", kind="skill")
    none = call(server, "hub_search", target="claude")

    assert [row["slug"] for row in found["items"]] == ["pdf"]
    assert none == {"items": []}
    assert hub.calls == [
        ("items", "skill", None, None, "pdf"),
        ("items", None, None, "claude", None),
    ]


def test_search_finds_nothing_for_another_kind(server, skill):
    published(server, skill)

    assert call(server, "hub_search", kind="plugin") == {"items": []}


def test_publish_is_a_dry_run_by_default_and_sends_nothing(server, hub, skill):
    result = call(server, "hub_publish", path=str(skill))

    assert result["dry_run"] is True
    assert result["slug"] == "pdf"
    assert result["version"] == "1.0.0"
    assert result["published"] is None
    assert result["reports"][0]["accepted"] is True
    assert sent(hub) == []
    assert hub.items == []
    assert hub.archives == {}


def test_publish_dry_run_takes_an_inline_package(server, hub):
    files = {name: data.decode() for name, data in skill_files().items()}

    result = call(server, "hub_publish", files=files)

    assert result["dry_run"] is True
    assert result["slug"] == "pdf"
    assert sent(hub) == []


def test_publish_for_real_creates_the_item_and_uploads_the_zip(server, hub, skill):
    result = call(server, "hub_publish", path=str(skill), dry_run=False)

    assert result["dry_run"] is False
    assert result["published"]["version"]["version"] == "1.0.0"
    assert sent(hub) == ["create", "publish"]
    sent_archive = hub.archives[("i1", "1.0.0")]
    assert packages.unpack(sent_archive)["SKILL.md"] == SKILL.encode()
    assert result["sha256"] == packages.sha256(sent_archive)


def test_publish_needs_exactly_one_of_path_and_files(server, hub, skill):
    both = failure(server, "hub_publish", path=str(skill), files={"SKILL.md": "x"})
    neither = failure(server, "hub_publish")

    assert "exactly one" in both
    assert "exactly one" in neither
    assert sent(hub) == []


def test_publish_refuses_an_inline_path_that_leaves_the_package(server, hub):
    message = failure(server, "hub_publish", files={"../SKILL.md": "x"})

    assert "escapes" in message
    assert sent(hub) == []


def test_publish_a_rejected_package_names_the_rules_and_sends_nothing(
    server, hub, skill
):
    (skill / "SKILL.md").write_text("broken", encoding="utf-8")

    message = failure(
        server, "hub_publish", path=str(skill), version="1.0.0", dry_run=False
    )

    assert "quality gate" in message
    assert sent(hub) == []
    assert hub.items == []


def test_publish_a_version_that_is_not_greater_is_refused(server, hub, skill):
    published(server, skill)
    hub.calls.clear()

    message = failure(server, "hub_publish", path=str(skill), dry_run=False)

    assert "must be greater than 1.0.0" in message
    assert sent(hub) == []


def test_publish_reports_a_refusal_from_the_platform_without_going_on(
    server, hub, skill
):
    def refuse(*args, **kwargs):
        raise ActionPlatformError("403: needs hub.publish")

    hub.hub_create_item = refuse

    message = failure(server, "hub_publish", path=str(skill), dry_run=False)

    assert "needs hub.publish" in message
    assert hub.archives == {}
    assert [c[0] for c in hub.calls if c[0] == "publish"] == []


def test_install_is_a_dry_run_by_default_and_writes_nothing(server, hub, skill, home):
    published(server, skill)

    result = call(server, "hub_install", item="pdf", path=str(home))

    assert result["dry_run"] is True
    assert result["installed"] is False
    assert result["destination"] == str(home)
    assert "SKILL.md" in result["plan"]["files"]
    assert not home.exists()
    assert [c[0] for c in hub.calls if c[0] in ("download", "install")] == []


def test_install_dry_run_names_the_project_folder_of_a_skill(
    server, hub, skill, tmp_path, monkeypatch
):
    published(server, skill)
    monkeypatch.chdir(tmp_path)

    result = call(server, "hub_install", item="pdf", scope="project")

    assert Path(result["destination"]).parts[-3:] == (".claude", "skills", "pdf")
    assert not (tmp_path / ".claude").exists()


def test_install_for_real_writes_the_files_and_records_the_install(
    server, hub, skill, home
):
    published(server, skill)

    result = call(server, "hub_install", item="pdf", path=str(home), dry_run=False)

    assert result["installed"] is True
    assert result["plan"]["install_id"] == "n1"
    assert packages.read(home) == skill_files()
    assert hub.calls[-1] == ("install", "i1", "claude", "1.0.0")


def test_install_refuses_a_download_whose_sha256_differs(server, hub, skill, home):
    published(server, skill)
    hub.tamper = True

    message = failure(server, "hub_install", item="pdf", path=str(home), dry_run=False)

    assert "sha256 mismatch" in message
    assert not home.exists()
    assert hub.calls[-1][0] == "download"


def test_install_keeps_what_is_there_unless_forced(server, hub, skill, home):
    published(server, skill)
    home.mkdir()
    (home / "mine.txt").write_text("mine", encoding="utf-8")

    plan = call(server, "hub_install", item="pdf", path=str(home))
    message = failure(server, "hub_install", item="pdf", path=str(home), dry_run=False)

    assert plan["exists"] is True
    assert "force=true" in message
    assert (home / "mine.txt").read_text(encoding="utf-8") == "mine"
    assert [c[0] for c in hub.calls if c[0] in ("download", "install")] == []

    call(server, "hub_install", item="pdf", path=str(home), dry_run=False, force=True)

    assert packages.read(home) == skill_files()


def test_install_of_an_unknown_item_points_at_search(server):
    assert "hub_search" in failure(server, "hub_install", item="nope")


def test_install_reports_a_refusal_from_the_platform_and_writes_nothing(
    server, hub, skill, home
):
    published(server, skill)

    def refuse(*args, **kwargs):
        raise ActionPlatformError("403: needs hub.read")

    hub.hub_preview_install = refuse

    message = failure(server, "hub_install", item="pdf", path=str(home), dry_run=False)

    assert "needs hub.read" in message
    assert not home.exists()


def test_an_asset_installs_only_where_the_caller_says(server, hub):
    item = hub.hub_create_item(
        {"kind": "asset", "slug": "logo", "name": "logo", "description": ""}
    )
    archive = packages.pack({"asset.json": b"{}"})
    hub.hub_publish(item.id, "1.0.0", archive, packages.sha256(archive))

    assert "pass `path`" in failure(server, "hub_install", item="logo")


def test_the_mutating_tools_default_to_a_dry_run_and_search_reads_only():
    server = build(FakeHub())
    tools = {t.name: t for t in asyncio.run(server.list_tools())}

    for name in ("hub_publish", "hub_install"):
        assert tools[name].input_schema["properties"]["dry_run"]["default"] is True
        assert tools[name].annotations.read_only_hint is False

    assert tools["hub_search"].annotations.read_only_hint is True
    assert tools["hub_install"].annotations.destructive_hint is True
    assert tools["hub_publish"].annotations.destructive_hint is False


def test_the_hub_toolset_keeps_the_hub_tools_and_orientation():
    from action_platform.mcp import catalog

    server = build(FakeHub())
    catalog.apply_toolsets(server, ["hub"])
    names = {t.name for t in asyncio.run(server.list_tools())}

    assert {"hub_search", "hub_publish", "hub_install"} <= names
    assert "releases_create" not in names
    assert all(catalog.domain_of(n) in ("hub", "orient") for n in names)


def test_another_toolset_leaves_the_hub_tools_out():
    from action_platform.mcp import catalog

    server = build(FakeHub())
    catalog.apply_toolsets(server, ["release"])
    names = {t.name for t in asyncio.run(server.list_tools())}

    assert not {n for n in names if n.startswith("hub_")}


def test_every_hub_tool_is_in_the_hub_domain_and_has_a_release():
    from action_platform.mcp import catalog
    from action_platform.mcp.tools.remote.since import SINCE

    for name in ("hub_search", "hub_publish", "hub_install"):
        assert catalog.domain_of(name) == "hub"
        assert name in SINCE
