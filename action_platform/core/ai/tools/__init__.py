"""The toolset an agent fixes a repository with, bound to one sandbox."""

from __future__ import annotations

from action_platform.abc.sandbox import Sandbox
from action_platform.core.ai.masking import SecretMasker
from action_platform.core.ai.tools.base import (
    Confined,
    Refused,
    Tool,
    ToolResult,
    Toolset,
)
from action_platform.core.ai.tools.commands import (
    AppCommands,
    GitDiff,
    Relock,
    RunCommand,
    app_commands,
)
from action_platform.core.ai.tools.files import (
    ListFiles,
    PatchFile,
    ReadFile,
    SearchFiles,
    WriteFile,
)
from action_platform.core.ai.tools.finish import FINISH, Finish


def fix_toolset(sandbox: Sandbox, masker: SecretMasker | None = None) -> Toolset:
    """Files of the checkout, the app's own commands, relock, diff and finish; `run_command` only when the app declares a command."""
    confined = Confined(sandbox.root, masker)
    commands = app_commands(sandbox.root)
    tools: list[Tool] = [
        ListFiles(confined),
        ReadFile(confined),
        SearchFiles(confined),
        WriteFile(confined),
        PatchFile(confined),
        Relock(sandbox, confined),
        GitDiff(sandbox),
        Finish(),
    ]

    if commands.verbs:
        tools.insert(5, RunCommand(sandbox, commands))

    return Toolset(tools)


__all__ = [
    "FINISH",
    "AppCommands",
    "Confined",
    "Finish",
    "Refused",
    "Tool",
    "ToolResult",
    "Toolset",
    "app_commands",
    "fix_toolset",
]
