from pathlib import Path

import pytest

from action_platform.mcp.tools.flow import worktree_of

ROOT = Path("/work/project")


@pytest.mark.parametrize("value", ["true", "True", " TRUE "])
def test_the_text_true_chooses_the_default_place(value):
    assert worktree_of(value, ROOT) is True


@pytest.mark.parametrize("value", ["false", "False"])
def test_the_text_false_means_no_worktree(value):
    assert worktree_of(value, ROOT) is False


def test_booleans_pass_through():
    assert worktree_of(True, ROOT) is True
    assert worktree_of(False, ROOT) is False
    assert worktree_of(None, ROOT) is False


def test_a_relative_path_is_taken_from_the_project():
    assert worktree_of(".worktrees/x", ROOT) == ROOT / ".worktrees/x"


def test_an_absolute_path_stays():
    assert worktree_of("/elsewhere/x", ROOT) == Path("/elsewhere/x")
