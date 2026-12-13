"""Selects the test files a diff can affect, or ALL when it cannot prove a smaller set suffices."""

from __future__ import annotations

import argparse
import ast
import subprocess
import sys
from pathlib import Path, PurePosixPath

ALL = "ALL"
IGNORED_PREFIXES = ("docs/", "apps/web/")
LOADER_NAMES = {"importlib", "import_module", "entry_points", "__import__"}


def module_name(rel: PurePosixPath) -> str:
    parts = list(rel.with_suffix("").parts)

    if parts[-1] == "__init__":
        parts.pop()

    return ".".join(parts)


def discover(repo: Path, root: str, package: str) -> dict[str, str]:
    base = repo / root
    modules: dict[str, str] = {}

    for sub in (package, "tests"):
        for source in sorted((base / sub).rglob("*.py")):
            rel = PurePosixPath(source.relative_to(base).as_posix())
            modules[module_name(rel)] = source.relative_to(repo).as_posix()

    return modules


def is_test(rel: PurePosixPath) -> bool:
    return rel.parts[0] == "tests" and rel.name.startswith("test_")


def known_prefixes(name: str, known: dict[str, str]) -> set[str]:
    parts = name.split(".") if name else []

    return {
        ".".join(parts[:size])
        for size in range(1, len(parts) + 1)
        if ".".join(parts[:size]) in known
    }


def import_base(node: ast.ImportFrom, module: str, is_package: bool) -> str:
    if not node.level:
        return node.module or ""

    parts = module.split(".")
    anchor = parts if is_package else parts[:-1]
    kept = anchor[: max(0, len(anchor) - (node.level - 1))]

    return ".".join(kept + ([node.module] if node.module else []))


def targets(
    tree: ast.AST, module: str, is_package: bool, known: dict[str, str]
) -> set[str]:
    found: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found |= known_prefixes(alias.name, known)
        elif isinstance(node, ast.ImportFrom):
            base = import_base(node, module, is_package)
            found |= known_prefixes(base, known)

            for alias in node.names:
                candidate = f"{base}.{alias.name}" if base else alias.name

                if candidate in known:
                    found.add(candidate)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            name = node.value.split(":")[0]

            if name in known:
                found.add(name)

    found.discard(module)

    return found


def importers(repo: Path, modules: dict[str, str]) -> dict[str, set[str]]:
    reverse: dict[str, set[str]] = {name: set() for name in modules}

    for name, path in modules.items():
        tree = ast.parse((repo / path).read_text(encoding="utf-8"))
        is_package = PurePosixPath(path).name == "__init__.py"

        for target in targets(tree, name, is_package, modules):
            reverse[target].add(name)

    return reverse


def reach(seed: str, reverse: dict[str, set[str]]) -> set[str]:
    seen = {seed}
    pending = [seed]

    while pending:
        for parent in reverse[pending.pop()] - seen:
            seen.add(parent)
            pending.append(parent)

    return seen


def loads_by_name(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in LOADER_NAMES:
            return True

        if isinstance(node, ast.Attribute) and node.attr in LOADER_NAMES:
            return True

        if isinstance(node, ast.Import | ast.ImportFrom) and any(
            alias.name.split(".")[0] in LOADER_NAMES for alias in node.names
        ):
            return True

        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith(
            "importlib"
        ):
            return True

    return False


def dynamic(rel: PurePosixPath, package: str) -> bool:
    folders = rel.parts[:-1]

    return (
        rel.name == "conftest.py"
        or "migrations" in folders
        or "alembic" in folders
        or rel.name == "wiring.py"
        or (rel.parts[0] == package and "plugins" in folders)
        or (
            rel.name == "__init__.py"
            and len(rel.parts) >= 3
            and rel.parts[-3] == "modules"
        )
    )


def ignorable(path: str) -> bool:
    return path.endswith(".md") or path.startswith(IGNORED_PREFIXES)


def select(repo: Path, root: str, package: str, changed: list[str]) -> list[str] | None:
    modules = discover(repo, root, package)
    by_path = {path: name for name, path in modules.items()}
    base = PurePosixPath(root)
    seeds: list[str] = []

    for path in changed:
        if ignorable(path):
            continue

        if not path.endswith(".py") or path not in by_path:
            return None

        rel = PurePosixPath(path).relative_to(base)

        if dynamic(rel, package):
            return None

        if not is_test(rel) and loads_by_name(
            ast.parse((repo / path).read_text(encoding="utf-8"))
        ):
            return None

        seeds.append(by_path[path])

    try:
        reverse = importers(repo, modules)
    except SyntaxError:
        return None

    tests = {
        name
        for name, path in modules.items()
        if is_test(PurePosixPath(path).relative_to(base))
    }
    selected: set[str] = set()

    for seed in seeds:
        hit = reach(seed, reverse) & tests

        if not hit:
            return None

        selected |= hit

    if len(selected) * 2 > len(tests):
        return None

    return sorted(modules[name] for name in selected)


def git_changed(repo: Path, base: str, head: str) -> list[str]:
    out = subprocess.run(
        ["git", "diff", "--name-only", "--no-renames", f"{base}...{head}"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    return [line for line in out.splitlines() if line]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--changed", nargs="+")
    parser.add_argument("--root", default=".")
    parser.add_argument("--package", default="action_platform")
    parser.add_argument("--repo", default=".")
    args = parser.parse_args(argv)

    if not args.base and args.changed is None:
        parser.error("give --base or --changed")

    repo = Path(args.repo)
    changed = args.changed or git_changed(repo, args.base, args.head)
    chosen = select(repo, args.root, args.package, changed)

    if chosen is None:
        print(ALL)

        return 0

    for name in chosen:
        print(name)

    return 0


if __name__ == "__main__":
    sys.exit(main())
