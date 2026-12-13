"""Git-flow rules as Python — the `Rules` object over names and messages. The same rules live in ci-scripts/gitflow.sh for CI, and run in the git hooks through `core/flow/hooks.py`; `GitFlow` (workflow.py) applies them to a repository. A plugin replaces the `branches_rules` slot with a subclass to change kinds, protected branches or the commit format."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from action_platform.core.wiring import slot, wired

KINDS = {
    "feature",
    "bugfix",
    "hotfix",
    "release",
    "support",
    "chore",
    "docs",
    "refactor",
    "test",
    "ci",
    "perf",
}
TYPES = {
    "feat",
    "fix",
    "docs",
    "style",
    "refactor",
    "perf",
    "test",
    "build",
    "ci",
    "chore",
    "revert",
}
PROTECTED = {"main", "master", "develop"}
MERGE_METHODS = ("merge", "squash", "rebase")
DEFAULT_MERGE = "squash"
PROMOTION_MERGE = "merge"

BRANCH_RE = re.compile(r"^(?P<kind>[a-z]+)/[A-Za-z0-9][A-Za-z0-9._-]*$")
COMMIT_RE = re.compile(r"^(?P<type>[a-z]+)(\([a-z0-9._/-]+\))?!?: .+")
AI_RE = re.compile(
    r"claude|codex|gemini|chatgpt|copilot|openai|anthropic|generated (?:with|by)"
    r"|ai[- ]assisted|^co-authored-by:.*\bai\b",
    re.IGNORECASE | re.MULTILINE,
)
AI_RULE = (
    "never mention AI or AI tools in commit messages, pull request or issue text, "
    "code, comments, documentation, templates or skills"
)
RELEASE_RE = re.compile(r"^(chore\(release\): |chore\(platform\): |chore: bootstrap)")
SYNC_KIND = "chore"
SYNC_PREFIX = "sync-"
STABLE = ("main", "master")


@dataclass
class Missing:
    sha: str
    subject: str


@dataclass
class Report:
    branch: str
    problems: list[str] = field(default_factory=list)
    checked_commits: int = 0
    stable: str | None = None
    behind: list[Missing] = field(default_factory=list)
    hooks: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


@slot("gitflow_rules")
class Rules:
    kinds: set[str] = KINDS
    types: set[str] = TYPES
    protected: set[str] = PROTECTED
    develop_based: set[str] = {
        "feature",
        "bugfix",
        "chore",
        "docs",
        "refactor",
        "test",
        "ci",
        "perf",
    }
    main_based: set[str] = {"hotfix", "support"}
    branch_re: re.Pattern = BRANCH_RE
    commit_re: re.Pattern = COMMIT_RE
    release_re: re.Pattern = RELEASE_RE
    ai_re: re.Pattern = AI_RE

    def kind_of(self, branch: str) -> str | None:
        match = self.branch_re.match(branch)

        if match and match.group("kind") in self.kinds:
            return match.group("kind")

        return None

    def is_sync(self, branch: str) -> bool:
        """Whether `branch` is a sync branch: cut from the stable branch to bring it back into develop."""
        return self.kind_of(branch) == SYNC_KIND and branch.startswith(
            f"{SYNC_KIND}/{SYNC_PREFIX}"
        )

    def sync_branch(self, stable: str, ref: str) -> str:
        code = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{SYNC_PREFIX}{stable}-{ref}").strip(
            "-."
        )

        return f"{SYNC_KIND}/{code}"

    def check_branch(self, branch: str) -> str | None:
        if branch in self.protected or self.kind_of(branch):
            return None

        return (
            f"branch '{branch}' is not git-flow: use <kind>/<code>[-slug], "
            f"kind in {', '.join(sorted(self.kinds))}"
        )

    def check_ai(self, text: str, what: str = "commit message") -> str | None:
        match = self.ai_re.search(text or "")

        if not match:
            return None

        return f"{what} mentions AI or an AI tool ('{match.group(0)}'): remove it — {AI_RULE}"

    def check_commit(self, message: str) -> str | None:
        subject = message.splitlines()[0] if message else ""
        ai = self.check_ai(message)

        if ai:
            return ai

        if subject.startswith(("Merge ", "Revert ")):
            return None

        match = self.commit_re.match(subject)

        if match and match.group("type") in self.types:
            return None

        return f"not a conventional commit: '{subject}'"

    def check_protected(self, branch: str, message: str = "") -> str | None:
        if branch not in self.protected or self.release_re.match(message):
            return None

        return (
            f"direct commits on '{branch}' are not allowed — "
            "start a branch: action-platform branch feature <code>"
        )

    def allowed_targets(self, head: str, default: str, has_develop: bool) -> set[str]:
        kind = self.kind_of(head)

        if self.is_sync(head):
            return {"develop"} if has_develop else set()

        if kind in self.develop_based:
            return {"develop"} if has_develop else {default}

        if kind in {"release", "hotfix"}:
            return {default, "develop"}

        if head == "develop":
            return {default}

        return set()

    def check_target(
        self, head: str, base: str, default: str, has_develop: bool
    ) -> str | None:
        allowed = self.allowed_targets(head, default, has_develop)

        if base in allowed:
            return None

        return f"'{head}' may not merge into '{base}' (allowed: {', '.join(sorted(allowed)) or 'none'})"

    def promotes(self, head: str) -> bool:
        return (
            head == "develop"
            or self.kind_of(head) in {"release", "hotfix"}
            or self.is_sync(head)
        )

    def merge_methods(self) -> dict[str, str]:
        """The method each branch kind (and develop) is merged with when `[gitflow.merge]` does not say."""
        return {
            kind: PROMOTION_MERGE if self.promotes(f"{kind}/x") else DEFAULT_MERGE
            for kind in sorted(self.kinds)
        } | {"develop": PROMOTION_MERGE}

    def merge_method(self, head: str, configured: dict[str, str] | None = None) -> str:
        """A sync branch is always merged with a merge commit: squashing or rebasing it would leave the stable branch's commits unreachable from develop."""
        if self.is_sync(head):
            return PROMOTION_MERGE

        methods = self.merge_methods() | (configured or {})
        key = "develop" if head == "develop" else self.kind_of(head) or ""

        return methods.get(key, DEFAULT_MERGE)


def current() -> Rules:
    return wired.gitflow_rules()


def summary() -> dict[str, Any]:
    return {
        "kinds": sorted(current().kinds),
        "protected": sorted(current().protected),
        "base": {
            "develop (or default branch when no develop)": sorted(
                current().develop_based
            ),
            "default branch (main/master)": sorted(current().main_based),
        },
        "merge_into": {
            "feature, bugfix, chore, docs, refactor, test, ci, perf": "develop (or default)",
            "release, hotfix": "main and develop",
            "develop": "main",
            "support": "nothing",
        },
        "branch_name": "<kind>/<code>[-slug], e.g. feature/42-login, hotfix/PROJ-7",
        "commit": "Conventional Commits 1.0.0: type(scope)!: description, types "
        + ", ".join(sorted(current().types)),
        "ai_references": "forbidden in commit messages and pull request text: "
        + AI_RULE
        + "; no Claude, Codex, Gemini, ChatGPT, Copilot, no AI Co-Authored-By, no 'Generated with'",
        "exceptions_on_protected": [
            "chore(release): X.Y.Z",
            "chore: bootstrap ...",
        ],
    }


def kind_of(branch: str) -> str | None:
    return current().kind_of(branch)


def check_branch(branch: str) -> str | None:
    return current().check_branch(branch)


def is_sync(branch: str) -> bool:
    return current().is_sync(branch)


def sync_branch(stable: str, ref: str) -> str:
    return current().sync_branch(stable, ref)


def check_commit(message: str) -> str | None:
    return current().check_commit(message)


def check_ai(text: str, what: str = "commit message") -> str | None:
    return current().check_ai(text, what)


def check_protected(branch: str, message: str = "") -> str | None:
    return current().check_protected(branch, message)


def allowed_targets(head: str, default: str, has_develop: bool) -> set[str]:
    return current().allowed_targets(head, default, has_develop)


def check_target(head: str, base: str, default: str, has_develop: bool) -> str | None:
    return current().check_target(head, base, default, has_develop)


def merge_method(head: str, configured: dict[str, str] | None = None) -> str:
    return current().merge_method(head, configured)
