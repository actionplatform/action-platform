"""One Markdown brief a coding agent follows: goal, context, facts, the platform's tools, the git-flow rules, verification and a checklist."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from datetime import datetime

from action_platform.core.flow import gitflow


def day(moment: datetime | None) -> str:
    return moment.strftime("%Y-%m-%d %H:%M UTC") if moment else "never"


def plural(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def compact(text: str, limit: int = 240) -> str:
    one = " ".join(text.split())

    return one if len(one) <= limit else one[: limit - 1].rstrip() + "…"


def fence(text: str, lang: str = "text") -> list[str]:
    ticks = "```"

    while ticks in text:
        ticks += "`"

    return [f"{ticks}{lang}", text.rstrip("\n"), ticks]


class Brief:
    def __init__(self, title: str, rules: gitflow.Rules | None = None) -> None:
        self.rules = rules or gitflow.current()
        self.lines: list[str] = [f"# {title}", ""]
        self.tools: set[str] = set()

    def tool(self, name: str) -> str:
        self.tools.add(name)

        return f"`{name}`"

    def section(self, heading: str, lines: Iterable[str], keep: bool = False) -> Brief:
        body = list(lines)

        if body or keep:
            self.lines += [f"## {heading}", "", *body]

            if body and body[-1] != "":
                self.lines.append("")

        return self

    def goal(self, *lines: str) -> Brief:
        return self.section("Goal", lines)

    def context(self, *lines: str) -> Brief:
        return self.section("Context", lines)

    def facts(self, heading: str, lines: Iterable[str], keep: bool = False) -> Brief:
        return self.section(heading, lines, keep)

    def platform(
        self, steps: Sequence[tuple[str, str]], heading: str = "Through the platform"
    ) -> Brief:
        lines = [
            "Act on the platform only through the tools of its `action-platform` MCP server, never its HTTP API or the code host's API directly. Before anything that leaves the machine (push, pull request, release, deploy) show the user what will happen and wait for an explicit yes; `releases_create` and `deployments_create` answer a dry run until called again with `dry_run=false`.",
            "",
        ]
        lines += [f"- {self.tool(name)}: {what}" for name, what in steps]

        return self.section(heading, lines)

    def gitflow(
        self,
        *,
        issue: str,
        kinds: Sequence[str],
        purpose: str,
        example: str,
        base: str,
        commit: str,
        pr: str,
        heading: str = "Rules you must follow",
    ) -> Brief:
        rules = self.rules
        protected = ", ".join(f"`{b}`" for b in sorted(rules.protected))
        picked = [k for k in kinds if k in rules.kinds]
        kind = " or ".join(f"`{k}`" for k in picked) or f"`{kinds[0]}`"
        types = ", ".join(sorted(rules.types))

        return self.section(
            heading,
            [
                "These are the platform's git-flow rules. They apply to every change, whatever the tool you run on.",
                "",
                f"- {issue}",
                f"- Branch name `<kind>/<issue>-<slug>` with kind {kind} for {purpose}, for example `{example}`. Allowed kinds: {', '.join(sorted(rules.kinds))}.",
                f"- {base}",
                f"- Never commit directly to {protected}. Work on your branch and open a pull request.",
                f"- Conventional Commits: `type(scope): description`, type one of {types}. {commit}; one commit per concern.",
                "- No attribution lines: no `Co-authored-by`, no `Generated with`, no tool signature in commits, PR titles or PR bodies.",
                "- Read and obey the repository's `AGENTS.md` and `CLAUDE.md` if they exist; they win over this brief where they are stricter.",
                "- Before opening the PR run the repository's lint, tests and build, using the commands its docs or CI define. Fix what your change breaks; do not skip or weaken tests.",
                f"- {pr}",
                "- Never print, log or commit secrets, tokens or `.env` files.",
            ],
        )

    def verification(self, *lines: str) -> Brief:
        return self.section("Verification", lines)

    def checklist(self, *items: str, heading: str = "Final checklist") -> Brief:
        return self.section(heading, [f"- [ ] {item}" for item in items])

    def markdown(self) -> str:
        return "\n".join(self.lines).rstrip() + "\n"
