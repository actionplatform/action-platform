"""The package's layers, read from the import statements of every module: abc → core → providers → cli/mcp, never upwards."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

import action_platform

PACKAGE = Path(action_platform.__file__).parent

SHARED = (
    "action_platform.core.context",
    "action_platform.core.exception",
    "action_platform.core.flow.protection",
    "action_platform.core.language_runtime",
    "action_platform.core.observe",
    "action_platform.core.repo_view",
    "action_platform.core.rollout.operations",
    "action_platform.core.service_access.provider",
    "action_platform.core.service_access.spec",
    "action_platform.core.wiring",
    "action_platform.runtime.logging",
)

RULES = {
    "action_platform.abc": (
        "action_platform.bootstrap",
        "action_platform.cli",
        "action_platform.core",
        "action_platform.main",
        "action_platform.mcp",
        "action_platform.plugins",
        "action_platform.providers",
        "action_platform.remote",
        "action_platform.testing",
    ),
    "action_platform.core": (
        "action_platform.bootstrap",
        "action_platform.cli",
        "action_platform.main",
        "action_platform.mcp",
        "action_platform.plugins",
        "action_platform.providers",
        "action_platform.remote",
        "action_platform.testing",
    ),
    "action_platform.providers": (
        "action_platform.bootstrap",
        "action_platform.cli",
        "action_platform.main",
        "action_platform.mcp",
    ),
}


def module_name(path: Path) -> str:
    parts = list(path.relative_to(PACKAGE.parent).with_suffix("").parts)

    if parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts)


def imports(path: Path) -> list[tuple[str, int, bool]]:
    """(module imported, line, inside a function) for every import of the package in `path`."""
    name = module_name(path)
    package = name if path.name == "__init__.py" else name.rpartition(".")[0]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    nested = {
        id(node)
        for scope in ast.walk(tree)
        if isinstance(scope, ast.FunctionDef | ast.AsyncFunctionDef)
        for node in ast.walk(scope)
    }
    found = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")[: len(package.split(".")) - node.level + 1]
                target = ".".join([*base, *([node.module] if node.module else [])])
            else:
                target = node.module or ""

            targets = [target, *(f"{target}.{alias.name}" for alias in node.names)]
        elif isinstance(node, ast.Import):
            targets = [alias.name for alias in node.names]
        else:
            continue

        for target in targets:
            if target == "action_platform" or target.startswith("action_platform."):
                found.append((target, node.lineno, id(node) in nested))

    return found


def within(module: str, package: str) -> bool:
    return module == package or module.startswith(package + ".")


MODULES = sorted(PACKAGE.rglob("*.py"))


@pytest.mark.parametrize("layer", sorted(RULES))
def test_layer_imports_nothing_above_it(layer: str) -> None:
    broken = []

    for path in MODULES:
        source = module_name(path)

        if not within(source, layer):
            continue

        for target, line, _ in imports(path):
            if within(target, layer) or any(within(target, s) for s in SHARED):
                continue

            if any(within(target, forbidden) for forbidden in RULES[layer]):
                broken.append(f"{source}:{line} imports {target}")

    assert not broken, "\n".join(sorted(set(broken)))


def test_no_import_of_the_package_inside_a_function() -> None:
    nested = [
        f"{module_name(path)}:{line} imports {target}"
        for path in MODULES
        for target, line, inside in imports(path)
        if inside
    ]

    assert not nested, "\n".join(sorted(set(nested)))
