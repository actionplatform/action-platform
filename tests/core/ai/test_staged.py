"""The staged toolset: files read through a RepoView, writes kept in memory and never on disk, the repository boundary and secret files, and no command among the tools."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from action_platform.core.ai.tools.staged import StagedFiles, staged_toolset
from action_platform.core.repo_view import LocalView
from tests.core.ai.sandbox import repo


@pytest.fixture
def files(tmp_path: Path) -> StagedFiles:
    root = repo(
        tmp_path / "repo",
        {
            "app/main.py": "def add(a, b):\n    return a - b\n",
            "tests/test_main.py": "from app.main import add\n",
            ".env": "TOKEN=abc\n",
            "node_modules/x/index.js": "x\n",
        },
    )

    return StagedFiles(LocalView(root))


def call(files: StagedFiles, name: str, **arguments: object):
    return staged_toolset(files).call(name, json.dumps(arguments))


def test_the_toolset_has_no_command(files: StagedFiles):
    assert staged_toolset(files).names() == [
        "finish",
        "list_files",
        "patch_file",
        "read_file",
        "search",
        "write_file",
    ]


def test_listing_skips_dependency_folders_and_secret_files(files: StagedFiles):
    listed = call(files, "list_files").text.splitlines()

    assert "app/main.py" in listed
    assert ".env" not in listed
    assert not [p for p in listed if p.startswith("node_modules/")]


def test_writes_stay_in_memory(files: StagedFiles):
    on_disk = files.view.materialize() / "app/main.py"

    assert call(files, "patch_file", path="app/main.py", old="a - b", new="a + b").ok
    assert call(files, "write_file", path="app/new.py", content="X = 1\n").ok

    assert "a - b" in on_disk.read_text(encoding="utf-8")
    assert "a + b" in call(files, "read_file", path="app/main.py").text
    assert files.changed() == {
        "app/main.py": "def add(a, b):\n    return a + b\n",
        "app/new.py": "X = 1\n",
    }
    assert files.added() == frozenset({"app/new.py"})
    assert "app/new.py" in call(files, "list_files", path="app").text


def test_a_write_equal_to_the_ref_is_no_change(files: StagedFiles):
    call(files, "write_file", path="app/main.py", content=files.read("app/main.py"))

    assert files.changed() == {}


def test_search_reads_the_written_text(files: StagedFiles):
    call(files, "patch_file", path="app/main.py", old="a - b", new="a * b")

    hits = call(files, "search", pattern=r"a \* b").text

    assert hits == "app/main.py:2:     return a * b"
    assert call(files, "search", pattern="TOKEN").text == "no match"


@pytest.mark.parametrize(
    "path", ["../outside", "/etc/passwd", ".git/config", ".env", "~/x"]
)
def test_paths_outside_the_repository_or_holding_secrets_are_refused(
    files: StagedFiles, path: str
):
    read = call(files, "read_file", path=path)
    written = call(files, "write_file", path=path, content="x")

    assert not read.ok and read.text.startswith("refused:")
    assert not written.ok
    assert files.changes == {}


def test_the_tree_comes_from_the_host_when_it_answers(files: StagedFiles):
    staged = StagedFiles(files.view, tree=lambda: ["a.py", "node_modules/y.js"])

    assert staged.paths() == ["a.py"]


def test_finish_says_the_app_ci_tests_the_change(files: StagedFiles):
    finish = staged_toolset(files).tools["finish"]

    assert "CI" in finish.description
    assert finish(summary="done").ok
