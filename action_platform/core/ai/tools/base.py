"""What an agent may call: each tool a name, a description and a JSON schema; a call outside the allowlist, with arguments off the schema, or on a path outside the checkout is refused, never run."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from action_platform.abc.ai import AITool
from action_platform.core.ai.masking import SecretMasker

TYPES: dict[str, tuple[type, ...]] = {
    "string": (str,),
    "integer": (int,),
    "boolean": (bool,),
    "array": (list,),
    "object": (dict,),
}
NEVER_WRITTEN = (".git",)


class Refused(Exception):
    """A call the toolset will not run; the message tells the model why."""


@dataclass(frozen=True)
class ToolResult:
    ok: bool
    text: str
    headline: str = ""

    @classmethod
    def refused(cls, reason: str) -> ToolResult:
        return cls(False, f"refused: {reason}", f"refused: {reason}")


class Tool:
    name: str
    description: str
    parameters: dict[str, Any]

    def spec(self) -> AITool:
        return AITool(self.name, self.describe(), self.parameters)

    def describe(self) -> str:
        return self.description

    __call__: Callable[..., ToolResult]


def schema(
    required: Iterable[str] = (), **properties: dict[str, Any]
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties,
        "required": list(required),
        "additionalProperties": False,
    }


def check(arguments: dict[str, Any], parameters: dict[str, Any]) -> None:
    properties: dict[str, Any] = parameters.get("properties") or {}
    missing = [k for k in parameters.get("required") or [] if k not in arguments]

    if missing:
        raise Refused(f"missing argument(s): {', '.join(missing)}")

    unknown = [k for k in arguments if k not in properties]

    if unknown:
        raise Refused(f"unknown argument(s): {', '.join(unknown)}")

    for key, value in arguments.items():
        spec = properties[key]
        kind = spec.get("type")

        if kind in TYPES and (
            not isinstance(value, TYPES[kind])
            or (kind == "integer" and isinstance(value, bool))
        ):
            raise Refused(f"`{key}` must be a {kind}")

        if "enum" in spec and value not in spec["enum"]:
            raise Refused(f"`{key}` is one of {', '.join(map(str, spec['enum']))}")


class Confined:
    """Paths of the checkout at `root` as the model names them: relative, inside the checkout, never into `.git`, and a file that holds secrets by its name is neither read nor written."""

    def __init__(self, root: Path, masker: SecretMasker | None = None) -> None:
        self.root = Path(root).resolve()
        self.masker = masker or SecretMasker()

    def path(self, name: str, write: bool = False) -> Path:
        text = (name or ".").strip()
        pure = PurePosixPath(text)

        if pure.is_absolute() or text.startswith("~") or "\\" in text or "\0" in text:
            raise Refused(f"{name} is not a path relative to the checkout")

        if ".." in pure.parts:
            raise Refused(f"{name} leaves the checkout")

        full = (self.root / pure).resolve()

        if full != self.root and not full.is_relative_to(self.root):
            raise Refused(f"{name} leaves the checkout")

        parts = full.relative_to(self.root).parts

        if parts and parts[0] in NEVER_WRITTEN:
            raise Refused(f"{name} is inside .git")

        if parts and self.masker.secret_file(parts[-1]):
            raise Refused(f"{name} may hold secrets and is not opened")

        if write and full == self.root:
            raise Refused("the checkout itself is not a file")

        return full

    def relative(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix() or "."


class Toolset:
    """The allowlist an agent works with; the only way its calls reach the checkout."""

    def __init__(self, tools: Iterable[Tool]) -> None:
        self.tools = {t.name: t for t in tools}

    def names(self) -> list[str]:
        return sorted(self.tools)

    def specs(self) -> list[AITool]:
        return [t.spec() for t in self.tools.values()]

    def call(self, name: str, raw: str) -> ToolResult:
        tool = self.tools.get(name)

        if tool is None:
            return ToolResult.refused(
                f"`{name}` is not an allowed tool; the allowed tools are {', '.join(self.names())}"
            )

        try:
            arguments = json.loads(raw or "{}")
        except json.JSONDecodeError:
            return ToolResult.refused("the arguments are not JSON")

        if not isinstance(arguments, dict):
            return ToolResult.refused("the arguments are not a JSON object")

        try:
            check(arguments, tool.parameters)

            return tool(**arguments)
        except Refused as e:
            return ToolResult.refused(str(e))
        except (OSError, UnicodeError, ValueError) as e:
            return ToolResult(False, f"failed: {e}", f"failed: {type(e).__name__}")


__all__ = ["Confined", "Refused", "Tool", "ToolResult", "Toolset", "check", "schema"]
