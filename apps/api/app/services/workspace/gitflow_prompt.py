"""The git-flow fix prompt: what the audit of an app's branch found as one self-contained Markdown brief any coding agent can follow."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from action_platform.core.flow import gitflow
from app.core.db.models import App
from app.services.briefs import Brief, compact, fence, plural, repo_for
from app.services.workspace.snapshot import SnapshotService

COMMITS = 50
COMMIT_PROBLEM = re.compile(r"^not a conventional commit: '(?P<subject>.*)'$")


@dataclass
class Offender:
    subject: str
    sha: str | None
    age: int


class GitflowPrompt:
    def __init__(self, db, snapshot: SnapshotService) -> None:
        self.db = db
        self.snapshot = snapshot
        self.rules = gitflow.current()
        self.tools: set[str] = set()

    def build(self, registry_id: str) -> str:
        report = self.snapshot.gitflow(registry_id)
        commits = self.snapshot.commits(registry_id, COMMITS)
        detail = self.snapshot.detail(registry_id)
        app = self.db.query(App).filter(App.registry_id == registry_id).first()
        repo = repo_for(self.db, registry_id, self.rules)
        branch = report["branch"]
        name = (detail.get("project") or {}).get("name") or registry_id
        brief = Brief(f"Fix the git-flow problems of {name}", self.rules)
        bad_branch = self.rules.check_branch(branch)
        bad_commits = self._offenders(report["problems"], commits)
        other = [
            p
            for p in report["problems"]
            if not p.startswith("branch '") and not COMMIT_PROBLEM.match(p)
        ]
        protected = branch in self.rules.protected
        fixable = bool(bad_branch or bad_commits or other)

        brief.goal(*self._goal(name, branch, bad_branch, bad_commits, other, fixable))
        brief.context(*self._context(name, branch, repo.url, repo.base, report))
        brief.facts(
            "What the audit found",
            self._found(report, bad_branch, bad_commits, other),
        )

        if fixable:
            app_id = app.id if app else registry_id

            if protected:
                brief.section("On a protected branch", self._protected(branch, repo))
            else:
                if bad_commits:
                    brief.section(
                        "Reword the commits",
                        self._reword(branch, bad_branch, repo.base, bad_commits),
                    )

                if bad_branch:
                    brief.section(
                        "Rename the branch",
                        self._rename(branch, repo, bool(bad_commits)),
                    )

            self._platform(brief, app_id, branch, bool(bad_branch))
            brief.gitflow(
                issue="One issue per change; take its number for the branch name.",
                kinds=("feature", "bugfix"),
                purpose="a feature or a fix",
                example="feature/42-login-form",
                base=f"The branch starts from and its pull request targets the integration branch `{repo.base}`.",
                commit="Every commit subject on the branch follows it",
                pr="A pull request is opened only when the audit passes.",
            )
            self._verify(brief, app_id, branch, bool(bad_branch))
            self._checklist(brief, bool(bad_branch), bool(bad_commits))

        self.tools = brief.tools

        return brief.markdown()

    def _offenders(
        self, problems: list[str], commits: list[dict[str, Any]]
    ) -> list[Offender]:
        by_subject: dict[str, list[tuple[int, str]]] = {}

        for age, commit in enumerate(commits):
            by_subject.setdefault(commit["subject"], []).append((age, commit["sha"]))

        out: list[Offender] = []

        for problem in problems:
            found = COMMIT_PROBLEM.match(problem)

            if found is None:
                continue

            subject = found.group("subject")
            seen = by_subject.get(subject) or []
            age, sha = seen.pop(0) if seen else (len(commits), None)
            out.append(Offender(subject, sha, age))

        return sorted(out, key=lambda o: -o.age)

    def _goal(
        self,
        name: str,
        branch: str,
        bad_branch: str | None,
        bad_commits: list[Offender],
        other: list[str],
        fixable: bool,
    ) -> list[str]:
        if not fixable:
            return [
                f"Nothing to fix: the git-flow audit of `{branch}` in `{name}` passes. Stop here.",
                "",
            ]

        parts = []

        if bad_branch:
            parts.append("its name")

        if bad_commits:
            parts.append(plural(len(bad_commits), "commit message"))

        if other:
            parts.append(plural(len(other), "other problem"))

        return [
            f"Make branch `{branch}` of `{name}` pass the platform's git-flow audit: fix {' and '.join(parts)} without changing what the code does, then audit again.",
            "",
        ]

    def _context(
        self, name: str, branch: str, url: str, base: str, report: dict[str, Any]
    ) -> list[str]:
        return [
            "Action Platform audits git-flow on the branch an app is checked out on: the branch name against `<kind>/<code>[-slug]`, and every commit the branch has that its base does not against Conventional Commits. A branch or pull request that fails the audit cannot be merged through the platform until it passes.",
            "",
            f"- App: `{name}`. Repository: {url or 'ask the platform for the URL'}.",
            f"- Audited branch: `{branch}`. Integration branch (what it must be compared and rebased onto): `{base}`.",
            f"- Commits checked: {report['checked_commits']}.",
        ]

    def _found(
        self,
        report: dict[str, Any],
        bad_branch: str | None,
        bad_commits: list[Offender],
        other: list[str],
    ) -> list[str]:
        out = [f"The audit reports {plural(len(report['problems']), 'problem')}:", ""]

        if bad_branch:
            out.append(f"- Branch name: {bad_branch}")

        for item in bad_commits:
            where = f" (`{item.sha}`)" if item.sha else ""
            out.append(
                f"- Commit{where}: not a conventional commit: `{compact(item.subject, 120)}`"
            )

        out += [f"- {p}" for p in other]

        return out if report["problems"] else []

    def _kinds(self) -> str:
        return ", ".join(f"`{k}`" for k in sorted(self.rules.kinds))

    def _types(self) -> str:
        return ", ".join(f"`{t}`" for t in sorted(self.rules.types))

    def _suggest(self, branch: str) -> str:
        head, _, tail = branch.partition("/")
        tail = tail or head
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", tail).strip("-._") or "change"
        preferred = [k for k in ("feature", "bugfix") if k in self.rules.kinds]
        kind = (
            head.lower()
            if head.lower() in self.rules.kinds
            else (preferred[0] if preferred else sorted(self.rules.kinds)[0])
        )
        code = "" if slug[0].isdigit() else "<issue>-"
        name = f"{kind}/{code}{slug}"

        return (
            name if code or self.rules.check_branch(name) is None else f"{kind}/<issue>"
        )

    def _rename(self, branch: str, repo, reworded: bool) -> list[str]:
        new = self._suggest(branch)
        steps = [
            f"The name must be `<kind>/<code>[-slug]`: kind one of {self._kinds()}, then `/`, then a code that starts with a letter or digit (the issue number) and may continue with letters, digits, `.`, `_` or `-`. The kind is lower-case.",
            "",
            f"A name that follows the rule for `{branch}`: `{new}` (replace `<issue>` with the number of the issue this work belongs to; do not invent one, ask if you do not know it).",
            "",
            "Rename it locally, then push the new name through the platform with `action-platform push` (or the `branches_push` tool), which audits git-flow and records who pushed:",
            "",
            *fence(
                "\n".join(
                    [
                        f"git switch {branch}",
                        f"git branch -m {branch} {new}",
                        "action-platform push",
                    ]
                ),
                "sh",
            ),
            "",
            "No platform tool deletes a remote branch. Once the new one is pushed"
            + (", carrying the reworded history," if reworded else "")
            + f" and the user agreed, delete the old one with `git push origin --delete {branch}`.",
            "",
            f"A pull request that is open from `{branch}` keeps that head: the code host cannot rename the head of an open pull request, and deleting the branch can close it. Open a new pull request from `{new}` into `{repo.base}` (with the same title and body, naming the old one), close the old one with a comment that points to the new, then delete the old branch.",
        ]

        return steps

    def _reword(
        self, branch: str, bad_branch: str | None, base: str, bad: list[Offender]
    ) -> list[str]:
        new = self._suggest(branch) if bad_branch else branch
        lines = [
            f"A commit subject must be `type(scope): description` with type one of {self._types()}; the scope is optional and `!` marks a breaking change before the colon. `Merge ` and `Revert ` subjects are accepted as they are. Reword only the commits below; keep their content and order.",
            "",
            "Commits to reword, oldest first:",
            "",
        ]
        lines += [
            f"- {f'`{c.sha}` ' if c.sha else ''}`{compact(c.subject, 120)}`"
            for c in bad
        ]
        lines += [
            "",
            "Rewriting history changes the commit ids, so work only on your own branch, never on a protected branch, and with a clean working tree:",
            "",
            f"1. `git fetch origin` and `git switch {branch}`.",
            f"2. `git rebase -i origin/{base}`. The editor lists your commits oldest first, each as `pick <sha> <subject>`.",
            "3. Change `pick` to `reword` (or `r`) on each commit listed above, then save and close.",
            "4. Git stops at each of them in turn and opens its message; replace the subject with a conforming one, keep the body, save and close.",
            "5. If you cannot drive an editor, set `GIT_SEQUENCE_EDITOR` to a command that rewrites those `pick` lines to `reword` and `GIT_EDITOR` to one that writes the new message; for the latest commit only, `git commit --amend` is enough.",
            "6. `git log --format=%s origin/"
            + base
            + "..HEAD` shows the new subjects; check each against the rule.",
            "7. If the rebase goes wrong: `git rebase --abort` restores the branch as it was.",
        ]

        if bad_branch:
            lines += [
                f"8. Rename the branch as the next section says; `{new}` is a new branch on the remote, so `action-platform push` is enough.",
            ]
        else:
            lines += [
                f"8. `git push --force-with-lease origin {branch}`. The platform's push never forces, so a rewritten history goes with git, after the user agreed. Never plain `--force`: `--force-with-lease` refuses when someone else pushed to the branch meanwhile; fetch, look at what they added and rebase again.",
            ]

        return lines

    def _protected(self, branch: str, repo) -> list[str]:
        return [
            f"`{branch}` is protected: do not rename it, reword its commits or force-push it. Commits already on it stay as they are.",
            "",
            f"Start from it on a branch of your own: take the number of the issue, then work on `<kind>/<issue>-<slug>` from `{repo.base}` and open a pull request, so every new commit is checked before it lands.",
        ]

    def _platform(self, brief: Brief, app_id: str, branch: str, renamed: bool) -> None:
        steps = [
            (
                "apps_sync",
                f"fetch the platform's clone of app `{app_id}` so it sees what you pushed",
            ),
            (
                "branches_checkout",
                f"check the app out on the branch to audit (`id={app_id}`, `branch`); it refuses with uncommitted changes",
            ),
            (
                "branches_audit",
                f"audit the branch the app is checked out on (`id={app_id}`); this is the check that must pass",
            ),
            (
                "pull_requests_propose",
                "the target, title and commits of the pull request for the checked-out branch, nothing is opened",
            ),
            (
                "pull_requests_open",
                "open the pull request once the audit passes and the user approves"
                + (" (also for the renamed branch)" if renamed else ""),
            ),
        ]
        brief.platform(steps)

    def _verify(self, brief: Brief, app_id: str, branch: str, renamed: bool) -> None:
        audited = "the new branch name" if renamed else f"`{branch}`"
        brief.verification(
            f"1. Push with {brief.tool('branches_push')} (or `action-platform push`), then call {brief.tool('apps_sync')} with `id={app_id}`.",
            f"2. Call {brief.tool('branches_checkout')} with `id={app_id}` and {audited}.",
            f"3. Call {brief.tool('branches_audit')} with `id={app_id}`: it must answer `ok: true` with no problems. Fix what it still lists and repeat.",
            "4. Read `git log` once more: no commit may carry an attribution line, and the history must still hold the same changes as before.",
        )

    def _checklist(self, brief: Brief, renamed: bool, reworded: bool) -> None:
        items = []

        if renamed:
            items.append(
                "Branch renamed locally and on the remote; the old remote branch deleted; any pull request reopened from the new name."
            )

        if reworded:
            items.append(
                "Every listed commit reworded; nothing else in the history changed."
            )
            items.append(
                "Pushed with `--force-with-lease`, never on a protected branch."
            )

        items += [
            f"Re-audit with {brief.tool('branches_audit')} passes.",
            "No attribution lines, no secrets.",
        ]
        brief.checklist(*items)
