"""GitHub SourceHost provider.

With a token it talks to the REST API (github.com or GitHub Enterprise via
`base_url`); without one it falls back to the `gh` CLI and whatever that is
logged in as.
"""

from __future__ import annotations

import base64
import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlparse

from action_platform.abc.source_host import SourceHost
from action_platform.core import archive, rest
from action_platform.core.context import (
    ChangeText,
    CheckState,
    CheckStatus,
    CommitRow,
    Context,
    IssueRef,
    MergeRef,
    PRRef,
    PullRequestReview,
    PullRequestRow,
    PullRequestState,
    ReleaseRef,
    ReleaseRow,
    RepositoryRow,
    TagRow,
)
from action_platform.core.exception import BranchProtected, ProviderError
from action_platform.core.process import resolve

REPO_NAME = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9._-]*)/[A-Za-z0-9._-]+$")
COMPARE_FILES_CAP = 300


class SourceGithub(SourceHost):
    """
    Import:
        from action_platform.providers import SourceGithub

    Example:
        SourceGithub(repo="owner/my-project", token="ghp_…")

    Args:
        repo (str): "owner/name".
        token (str | None): personal access or app token; None uses the gh CLI.
        base_url (str | None): API root for GitHub Enterprise, e.g. https://ghe.example.com/api/v3.
    """

    name = "github"

    def __init__(
        self, repo: str, token: str | None = None, base_url: str | None = None
    ) -> None:
        if repo and not REPO_NAME.match(repo):
            raise ProviderError(f"repository {repo!r} is not owner/name")

        self.repo = repo
        self.token = token
        self._gh_token: str | None = None
        self.unreadable_rules: set[str] = set()
        self.api = (base_url or "https://api.github.com").rstrip("/")
        self.web = (
            "https://github.com"
            if self.api == "https://api.github.com"
            else self.api.removesuffix("/api/v3")
        )

    def _require_credentials(self) -> None:
        if not self.token and not shutil.which("gh"):
            raise ProviderError(
                "no GitHub credentials for this repository: on the platform, connect a GitHub host "
                "in Settings; on the CLI, set ACTION_PLATFORM_GITHUB_TOKEN or install https://cli.github.com"
            )

    def _bearer(self) -> str | None:
        """The configured token, else the token of the gh CLI's login for this host (`gh auth token`)."""
        if self.token:
            return self.token

        if self._gh_token is None:
            self._gh_token = ""

            if shutil.which("gh"):
                host = urlparse(self.web).hostname or "github.com"
                result = subprocess.run(
                    resolve(["gh", "auth", "token", "--hostname", host]),
                    check=False,
                    capture_output=True,
                    encoding="utf-8",
                    errors="replace",
                )

                if result.returncode == 0:
                    self._gh_token = result.stdout.strip()

        return self._gh_token or None

    def _rest(self, method: str, path: str, body: dict | None = None):
        self._require_credentials()
        token = self._bearer()

        if token is None:
            raise ProviderError(
                "no GitHub token: set ACTION_PLATFORM_GITHUB_TOKEN, or sign the gh CLI in with `gh auth login`"
            )

        return rest.call(
            method,
            f"{self.api}{path}",
            {
                "authorization": f"Bearer {token}",
                "x-github-api-version": "2022-11-28",
            },
            body,
        )

    def _rules(self, branch: str) -> tuple[list[dict], dict]:
        """The ruleset rules that apply to `branch`, and its classic protection (empty when it has none or it cannot be read)."""
        try:
            rules = self._rest(
                "GET", f"/repos/{self.repo}/rules/branches/{quote(branch)}"
            )
        except ProviderError as e:
            if not _rules_unavailable(str(e)):
                raise

            self.unreadable_rules.add(branch)
            rules = []

        try:
            classic = self._rest(
                "GET", f"/repos/{self.repo}/branches/{quote(branch)}/protection"
            )
        except ProviderError:
            classic = {}

        return list(rules or []), classic or {}

    def merge_rules(self, branch: str) -> list[str]:
        rules, classic = self._rules(branch)
        missing: list[str] = []
        reviews = [
            int((r.get("parameters") or {}).get("required_approving_review_count") or 0)
            for r in rules
            if r.get("type") == "pull_request"
        ]
        reviews.append(
            int(
                (classic.get("required_pull_request_reviews") or {}).get(
                    "required_approving_review_count"
                )
                or 0
            )
        )

        if max(reviews) > 0:
            missing.append(f"{max(reviews)} approving review(s)")

        if any(
            (r.get("parameters") or {}).get("require_code_owner_review")
            for r in rules
            if r.get("type") == "pull_request"
        ) or (classic.get("required_pull_request_reviews") or {}).get(
            "require_code_owner_reviews"
        ):
            missing.append("a code owner review")

        if any(r.get("type") == "merge_queue" for r in rules):
            missing.append("the merge queue")

        return missing

    def deletes_merged_heads(self) -> bool:
        repo = self._rest("GET", f"/repos/{self.repo}") or {}

        return bool(repo.get("delete_branch_on_merge"))

    def keep_merged_heads(self) -> None:
        self._rest("PATCH", f"/repos/{self.repo}", {"delete_branch_on_merge": False})

    def blocks_deletion(self, branch: str) -> bool:
        rules, classic = self._rules(branch)

        if any(r.get("type") == "deletion" for r in rules):
            return True

        return bool(classic) and not (classic.get("allow_deletions") or {}).get(
            "enabled"
        )

    def create_branch(self, branch: str, sha: str) -> bool:
        try:
            self._rest(
                "POST",
                f"/repos/{self.repo}/git/refs",
                {"ref": f"refs/heads/{branch}", "sha": sha},
            )
        except ProviderError as e:
            if "already exists" in str(e):
                return False

            raise

        return True

    def delete_branch(self, branch: str) -> None:
        try:
            self._rest("DELETE", f"/repos/{self.repo}/git/refs/heads/{quote(branch)}")
        except rest.Missing:
            return

    def _existing_pr(self, head: str) -> dict:
        owner = self.repo.split("/")[0]
        rows = self._rest(
            "GET",
            f"/repos/{self.repo}/pulls?state=open&head={owner}:{head}",
        )

        if not rows:
            raise ProviderError(f"a pull request for {head} exists but was not found")

        return rows[0]

    def _gh(self, *args: str) -> str:
        self._require_credentials()
        result = subprocess.run(
            resolve(["gh", *args, "--repo", self.repo]),
            check=False,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            raise ProviderError(f"gh failed: {result.stderr.strip()}")

        return result.stdout.strip()

    def detect(self, remote_url: str) -> bool:
        return "github.com" in remote_url or self.web in remote_url

    def create_repository(
        self, repo: str, description: str = "", private: bool = False
    ) -> str:
        owner, name = repo.split("/", 1)

        if self.token:
            body = {"name": name, "description": description, "private": private}
            me = self._rest("GET", "/user")
            path = "/user/repos" if me.get("login") == owner else f"/orgs/{owner}/repos"

            try:
                self._rest("POST", path, body)
            except ProviderError as e:
                if "not accessible by integration" in str(e):
                    raise ProviderError(
                        f"the GitHub App cannot create repositories for {owner}: install it on that "
                        "account or organization with access to all repositories, and make sure its "
                        "repository permission 'Administration' is read and write (GitHub → Settings → "
                        "Developer settings → GitHub Apps → Permissions & events)"
                    ) from e

                if "already exists" not in str(e):
                    raise

                return self._adopt_empty(repo, e)

            return f"{self.web}/{repo}.git"

        if not REPO_NAME.match(repo):
            raise ProviderError(f"repository name {repo!r} is not owner/name")

        args = ["gh", "repo", "create", "--private" if private else "--public"]

        if description:
            args += ["--description", description]

        args += ["--", repo]

        result = subprocess.run(
            resolve(args),
            check=False,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )

        if result.returncode != 0:
            failure = ProviderError(f"gh repo create failed: {result.stderr.strip()}")

            if "already exists" not in result.stderr:
                raise failure

            return self._adopt_empty(repo, failure)

        return f"https://github.com/{repo}.git"

    def is_empty(self, repo: str) -> bool:
        """True when `repo` has no branch, that is no commit yet."""
        return not self._rest("GET", f"/repos/{repo}/branches?per_page=1")

    def _adopt_empty(self, repo: str, cause: ProviderError) -> str:
        """The clone URL of an existing repository with no commits, which the first push fills; a repository with commits is refused."""
        if not self.is_empty(repo):
            raise ProviderError(
                f"{repo} already exists on GitHub and has commits: generate the app under another name "
                "or owner, or bring the existing repository in with `action-platform install` "
                "(MCP projects_install) instead"
            ) from cause

        return f"{self.web}/{repo}.git"

    def delete_repository(self, repo: str) -> None:
        try:
            self._rest("DELETE", f"/repos/{repo}")
        except ProviderError as e:
            if "→ 404" in str(e):
                return

            if "→ 403" in str(e):
                raise ProviderError(
                    f"the {self.name} token may not delete {repo}: reconnect the host so it asks for "
                    "the delete_repo scope, or delete the repository on GitHub"
                ) from e

            raise

    def create_tag(self, ctx: Context, tag: str) -> None:
        return None

    def create_release(
        self,
        ctx: Context,
        tag: str,
        notes: str,
        assets: list[Path] | None = None,
        draft: bool = False,
        prerelease: bool = False,
        name: str | None = None,
        latest: bool = True,
    ) -> ReleaseRef:
        title = name or tag

        if self.token:
            data = self._rest(
                "POST",
                f"/repos/{self.repo}/releases",
                {
                    "tag_name": tag,
                    "name": title,
                    "body": notes,
                    "draft": draft,
                    "prerelease": prerelease,
                    "make_latest": "true" if latest and not prerelease else "false",
                },
            )

            return ReleaseRef(id=str(data["id"]), tag=tag, url=data["html_url"])

        args = ["release", "create", tag, "--title", title, "--notes", notes]

        if draft:
            args.append("--draft")

        if prerelease:
            args.append("--prerelease")

        if not latest:
            args += ["--latest=false"]

        if assets:
            args.extend(str(a) for a in assets)

        url = self._gh(*args)
        view = self._gh("release", "view", tag, "--json", "url")
        data = json.loads(view)

        return ReleaseRef(id=tag, tag=tag, url=data.get("url", url))

    def open_pr(
        self,
        ctx: Context,
        base: str,
        head: str,
        title: str,
        body: str,
        draft: bool = False,
    ) -> PRRef:
        if self.token:
            try:
                data = self._rest(
                    "POST",
                    f"/repos/{self.repo}/pulls",
                    {
                        "base": base,
                        "head": head,
                        "title": title,
                        "body": body,
                        "draft": draft,
                    },
                )
            except ProviderError as e:
                if "already exists" not in str(e):
                    raise
                data = self._existing_pr(head)

            return PRRef(number=data["number"], url=data["html_url"])

        args = [
            "pr",
            "create",
            "--base",
            base,
            "--head",
            head,
            "--title",
            title,
            "--body",
            body,
        ]

        if draft:
            args.append("--draft")

        url = self._gh(*args)
        view = self._gh("pr", "view", url, "--json", "number")
        data = json.loads(view)

        return PRRef(number=data["number"], url=url)

    def open_pull_request_for(self, repo: str, head: str, base: str) -> PRRef | None:
        if self.token:
            owner = repo.split("/")[0]
            rows = self._rest(
                "GET",
                f"/repos/{repo}/pulls?state=open&head={quote(f'{owner}:{head}', safe='')}&base={quote(base, safe='')}",
            )
            found = [{"number": r["number"], "url": r["html_url"]} for r in rows or []]
        else:
            found = json.loads(
                self._gh(
                    "pr",
                    "list",
                    "--head",
                    head,
                    "--base",
                    base,
                    "--state",
                    "open",
                    "--json",
                    "number,url",
                )
                or "[]"
            )

        if not found:
            return None

        return PRRef(number=found[0]["number"], url=found[0]["url"], existing=True)

    def merged_pull_request_for(
        self, repo: str, head: str, base: str, sha: str
    ) -> PRRef | None:
        if self.token:
            owner = repo.split("/")[0]
            rows = self._rest(
                "GET",
                f"/repos/{repo}/pulls?state=closed&head={quote(f'{owner}:{head}', safe='')}&base={quote(base, safe='')}",
            )
            found = [
                {"number": r["number"], "url": r["html_url"]}
                for r in rows or []
                if r.get("merged_at") and r["head"]["sha"] == sha
            ]
        else:
            found = json.loads(
                self._gh(
                    "pr",
                    "list",
                    "--head",
                    head,
                    "--base",
                    base,
                    "--state",
                    "merged",
                    "--json",
                    "number,url,headRefOid",
                )
                or "[]"
            )
            found = [r for r in found if r.get("headRefOid") == sha]

        if not found:
            return None

        return PRRef(number=found[0]["number"], url=found[0]["url"], existing=True)

    def update_pull_request(self, repo: str, number: int, body: str) -> None:
        if self.token:
            self._rest("PATCH", f"/repos/{repo}/pulls/{number}", {"body": body})
            return

        self._gh("pr", "edit", str(number), "--body", body)

    def pull_request(self, repo: str, number: int) -> PullRequestState:
        owner, name = repo.split("/", 1)
        data = rest.call(
            "POST",
            self.graphql,
            self._read_headers(),
            {
                "query": PULL_REQUEST_QUERY,
                "variables": {"owner": owner, "name": name, "number": number},
            },
        )
        found = (((data or {}).get("data") or {}).get("repository") or {}).get(
            "pullRequest"
        )

        if not isinstance(data, dict) or data.get("errors") or not found:
            raise ProviderError(
                f"GitHub could not read pull request #{number} of {repo}: {(data or {}).get('errors')}"
            )

        nodes = (found.get("commits") or {}).get("nodes") or [{}]
        summary = (nodes[-1].get("commit") or {}).get("statusCheckRollup") or {}
        rollup = summary.get("state")

        return PullRequestState(
            number=found["number"],
            url=found["url"],
            head=found["headRefName"],
            base=found["baseRefName"],
            sha=found["headRefOid"],
            state=found["state"].lower(),
            draft=bool(found.get("isDraft")),
            checks=ROLLUP.get(rollup or ""),
            reviews=REVIEW_DECISION.get(found.get("reviewDecision") or ""),
            check_states=_check_states(summary),
            conflicts=found.get("mergeable") == "CONFLICTING",
            blocked=found.get("mergeStateStatus") == "BLOCKED",
        )

    def merge_pull_request(
        self, repo: str, number: int, method: str, sha: str
    ) -> MergeRef:
        data = self._rest(
            "PUT",
            f"/repos/{repo}/pulls/{number}/merge",
            {"merge_method": method, "sha": sha},
        )

        if not (data or {}).get("merged"):
            raise ProviderError(
                f"GitHub did not merge #{number}: {(data or {}).get('message')}"
            )

        return MergeRef(number=number, sha=data["sha"])

    def create_issue(
        self, repo: str, title: str, body: str, labels: list[str] | None = None
    ) -> IssueRef:
        data = self._rest(
            "POST",
            f"/repos/{repo}/issues",
            {"title": title, "body": body, "labels": labels or []},
        )

        return IssueRef(number=data["number"], url=data["html_url"])

    def mark_ready(self, repo: str, number: int) -> None:
        found = self._rest("GET", f"/repos/{repo}/pulls/{number}") or {}

        if not found.get("draft"):
            return

        data = rest.call(
            "POST",
            self.graphql,
            self._read_headers(),
            {"query": READY_MUTATION, "variables": {"id": found["node_id"]}},
        )

        if not isinstance(data, dict) or data.get("errors"):
            raise ProviderError(
                f"GitHub did not mark #{number} of {repo} ready for review: {(data or {}).get('errors')}"
            )

    def label_pull_request(
        self,
        repo: str,
        number: int,
        label: str,
        color: str = "",
        description: str = "",
    ) -> bool:
        try:
            self._rest(
                "POST",
                f"/repos/{repo}/labels",
                {
                    "name": label,
                    "color": color or "ededed",
                    "description": description,
                },
            )
        except ProviderError as e:
            if "→ 422" not in str(e):
                return False

        try:
            self._rest(
                "POST", f"/repos/{repo}/issues/{number}/labels", {"labels": [label]}
            )
        except ProviderError:
            return False

        return True

    def commit_files(
        self,
        branch: str,
        parent: str,
        message: str,
        files: dict[str, str],
        added: frozenset[str] = frozenset(),
        create: bool = False,
    ) -> str:
        base = self._rest("GET", f"/repos/{self.repo}/git/commits/{parent}")
        tree = self._rest(
            "POST",
            f"/repos/{self.repo}/git/trees",
            {
                "base_tree": base["tree"]["sha"],
                "tree": [
                    {"path": path, "mode": "100644", "type": "blob", "content": text}
                    for path, text in files.items()
                ],
            },
        )
        commit = self._rest(
            "POST",
            f"/repos/{self.repo}/git/commits",
            {"message": message, "tree": tree["sha"], "parents": [parent]},
        )

        try:
            if create:
                self._rest(
                    "POST",
                    f"/repos/{self.repo}/git/refs",
                    {"ref": f"refs/heads/{branch}", "sha": commit["sha"]},
                )
            else:
                self._rest(
                    "PATCH",
                    f"/repos/{self.repo}/git/refs/heads/{quote(branch)}",
                    {"sha": commit["sha"], "force": False},
                )
        except ProviderError as e:
            if _protected(str(e)):
                raise BranchProtected(
                    f"{branch} of {self.repo} is protected: {e}"
                ) from e

            raise

        return commit["sha"]

    def tag_commit(self, tag: str, sha: str, message: str) -> None:
        found = self._rest(
            "POST",
            f"/repos/{self.repo}/git/tags",
            {"tag": tag, "message": message, "object": sha, "type": "commit"},
        )
        self._rest(
            "POST",
            f"/repos/{self.repo}/git/refs",
            {"ref": f"refs/tags/{tag}", "sha": found["sha"]},
        )

    def _read_headers(self) -> dict[str, str]:
        headers = {"x-github-api-version": "2022-11-28"}

        token = self._bearer()

        if token:
            headers["authorization"] = f"Bearer {token}"

        return headers

    def releases(self, repo: str) -> list[ReleaseRow]:
        return [
            ReleaseRow(
                tag=r["tag_name"],
                name=r.get("name"),
                body=r.get("body"),
                url=r.get("html_url"),
                author=(r.get("author") or {}).get("login"),
                sha=None,
                prerelease=bool(r.get("prerelease")),
                draft=bool(r.get("draft")),
                published_at=rest.parse_utc(
                    r.get("published_at") or r.get("created_at")
                ),
                source="github",
            )
            for r in rest.get_pages(
                f"{self.api}/repos/{repo}/releases", self._read_headers()
            )
        ]

    def _described(self, path: str) -> dict | None:
        try:
            data = rest.call("GET", f"{self.api}{path}", self._read_headers())
        except rest.Missing:
            return None

        return data if isinstance(data, dict) else None

    def repository(self, repo: str) -> RepositoryRow | None:
        data = self._described(f"/repos/{repo}")

        if data is None or not data.get("full_name"):
            return None

        return RepositoryRow(
            full_name=data["full_name"],
            clone_url=data.get("clone_url")
            or f"https://github.com/{data['full_name']}.git",
            default_branch=data.get("default_branch") or "",
        )

    def change_request(self, repo: str, number: int) -> ChangeText | None:
        return _text(self._described(f"/repos/{repo}/pulls/{number}"))

    def issue(self, repo: str, number: int) -> ChangeText | None:
        return _text(self._described(f"/repos/{repo}/issues/{number}"))

    def release_of(self, repo: str, tag: str) -> ReleaseRow | None:
        r = self._described(f"/repos/{repo}/releases/tags/{quote(tag, safe='')}")

        if r is None:
            return None

        return ReleaseRow(
            tag=r["tag_name"],
            name=r.get("name"),
            body=r.get("body"),
            url=r.get("html_url"),
            author=(r.get("author") or {}).get("login"),
            sha=None,
            prerelease=bool(r.get("prerelease")),
            draft=bool(r.get("draft")),
            published_at=rest.parse_utc(r.get("published_at") or r.get("created_at")),
            source="github",
        )

    def update_release(self, repo: str, tag: str, body: str) -> None:
        found = self._rest("GET", f"/repos/{repo}/releases/tags/{quote(tag, safe='')}")
        self._rest("PATCH", f"/repos/{repo}/releases/{found['id']}", {"body": body})

    def pull_requests(
        self, repo: str, since: datetime | None = None
    ) -> list[PullRequestRow]:
        return [
            self._pull_request_row(r)
            for r in rest.get_pages(
                f"{self.api}/repos/{repo}/pulls?state=all&sort=updated&direction=desc",
                self._read_headers(),
                10,
                enough=rest.older_than(since, "updated_at"),
            )
        ]

    def open_pull_requests(self, repo: str, base: str) -> list[PullRequestRow]:
        return [
            self._pull_request_row(r)
            for r in rest.get_pages(
                f"{self.api}/repos/{repo}/pulls?state=open&base={quote(base, safe='')}",
                self._read_headers(),
                10,
            )
        ]

    @staticmethod
    def _pull_request_row(r: dict) -> PullRequestRow:
        return PullRequestRow(
            number=r["number"],
            title=r["title"],
            url=r["html_url"],
            author=(r.get("user") or {}).get("login"),
            head=r["head"]["ref"],
            base=r["base"]["ref"],
            state="merged"
            if r.get("merged_at")
            else "open"
            if r.get("state") == "open"
            else "closed",
            draft=bool(r.get("draft")),
            created_at=rest.parse_utc(r["created_at"]),
            updated_at=rest.parse_utc(r["updated_at"]),
            merged_at=rest.parse_utc(r.get("merged_at")),
            source="github",
            head_sha=r["head"].get("sha"),
        )

    def pull_request_review(
        self, repo: str, number: int, author: str | None = None
    ) -> PullRequestReview:
        commits = rest.call(
            "GET",
            f"{self.api}/repos/{repo}/pulls/{number}/commits?per_page=100",
            self._read_headers(),
        )
        reviews = [
            r
            for r in rest.get_pages(
                f"{self.api}/repos/{repo}/pulls/{number}/reviews",
                self._read_headers(),
                3,
            )
            if r.get("state") != "PENDING"
            and (r.get("user") or {}).get("login") != author
        ]

        return PullRequestReview(
            first_commit_at=rest.earliest(
                ((c.get("commit") or {}).get("author") or {}).get("date")
                for c in commits or []
            ),
            first_review_at=rest.earliest(r.get("submitted_at") for r in reviews),
            approved=any(r.get("state") == "APPROVED" for r in reviews),
        )

    def commits(
        self, repo: str, ref: str, limit: int = 50, path: str | None = None
    ) -> list[CommitRow]:
        only = f"&path={quote(path)}" if path else ""
        rows = rest.call(
            "GET",
            f"{self.api}/repos/{repo}/commits?sha={quote(ref, safe='')}&per_page={max(1, min(limit, 100))}{only}",
            self._read_headers(),
        )

        return [_commit(r) for r in rows or []][:limit]

    def compare(self, repo: str, base: str, head: str) -> list[CommitRow]:
        data = rest.call(
            "GET",
            f"{self.api}/repos/{repo}/compare/{quote(base, safe='')}...{quote(head, safe='')}",
            self._read_headers(),
        )

        return [_commit(r) for r in reversed((data or {}).get("commits") or [])]

    def changed_files(self, repo: str, base: str, head: str) -> list[str] | None:
        data = rest.call(
            "GET",
            f"{self.api}/repos/{repo}/compare/{quote(base, safe='')}...{quote(head, safe='')}",
            self._read_headers(),
        )
        files = (data or {}).get("files") or []

        if len(files) >= COMPARE_FILES_CAP:
            return None

        return [
            p
            for f in files
            for p in (f.get("filename"), f.get("previous_filename"))
            if p
        ]

    def file(self, repo: str, ref: str, path: str) -> str | None:
        try:
            data = rest.call(
                "GET",
                f"{self.api}/repos/{repo}/contents/{quote(path)}?ref={quote(ref, safe='')}",
                self._read_headers(),
            )
        except rest.Missing:
            return None

        if not isinstance(data, dict) or data.get("type") != "file":
            return None

        if not data.get("content") and data.get("size"):
            return rest.text(
                f"{self.api}/repos/{repo}/contents/{quote(path)}?ref={quote(ref, safe='')}",
                {**self._read_headers(), "accept": "application/vnd.github.raw+json"},
            )

        return base64.b64decode(data.get("content") or "").decode(errors="replace")

    def listing(self, repo: str, ref: str, path: str) -> list[str]:
        try:
            data = rest.call(
                "GET",
                f"{self.api}/repos/{repo}/contents/{quote(path.strip('/'))}?ref={quote(ref, safe='')}",
                self._read_headers(),
            )
        except rest.Missing:
            return []

        if not isinstance(data, list):
            return []

        return [r["path"] for r in data if r.get("type") == "file" and r.get("path")]

    def tree(self, repo: str, ref: str) -> list[str] | None:
        try:
            data = rest.call(
                "GET",
                f"{self.api}/repos/{repo}/git/trees/{quote(ref, safe='')}?recursive=1",
                self._read_headers(),
            )
        except rest.Missing:
            return []

        if not isinstance(data, dict) or data.get("truncated"):
            return None

        return [
            r["path"]
            for r in data.get("tree") or []
            if r.get("type") == "blob" and r.get("path")
        ]

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        archive.fetch(
            lambda file: rest.download(
                f"{self.api}/repos/{repo}/tarball/{quote(ref, safe='')}",
                self._read_headers(),
                file,
            ),
            dest,
        )

    def tags(self, repo: str) -> list[TagRow]:
        owner, name = repo.split("/", 1)
        data = rest.call(
            "POST",
            self.graphql,
            self._read_headers(),
            {"query": TAGS_QUERY, "variables": {"owner": owner, "name": name}},
        )

        if not isinstance(data, dict) or data.get("errors"):
            raise ProviderError(
                f"GitHub could not list the tags of {repo}: {(data or {}).get('errors')}"
            )

        refs = ((data.get("data") or {}).get("repository") or {}).get("refs") or {}

        return [_tag(node) for node in refs.get("nodes") or []]

    @property
    def graphql(self) -> str:
        if self.api == "https://api.github.com":
            return "https://api.github.com/graphql"

        return f"{self.api.removesuffix('/v3')}/graphql"


READY_MUTATION = """
mutation($id: ID!) {
  markPullRequestReadyForReview(input: {pullRequestId: $id}) {
    pullRequest { isDraft }
  }
}
"""

TAGS_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    refs(refPrefix: "refs/tags/", first: 100, orderBy: {field: TAG_COMMIT_DATE, direction: DESC}) {
      nodes {
        name
        target {
          __typename
          oid
          ... on Commit { committedDate message }
          ... on Tag { message tagger { date } target { oid } }
        }
      }
    }
  }
}
"""

PULL_REQUEST_QUERY = """
query($owner: String!, $name: String!, $number: Int!) {
  repository(owner: $owner, name: $name) {
    pullRequest(number: $number) {
      number
      url
      state
      isDraft
      headRefName
      baseRefName
      headRefOid
      reviewDecision
      mergeable
      mergeStateStatus
      commits(last: 1) {
        nodes {
          commit {
            statusCheckRollup {
              state
              contexts(first: 100) {
                nodes {
                  __typename
                  ... on CheckRun { name status conclusion startedAt }
                  ... on StatusContext { context state createdAt }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""
ROLLUP: dict[str, Literal["success", "pending", "failure"]] = {
    "SUCCESS": "success",
    "PENDING": "pending",
    "EXPECTED": "pending",
    "FAILURE": "failure",
    "ERROR": "failure",
}
REVIEW_DECISION: dict[str, Literal["approved", "required", "changes_requested"]] = {
    "APPROVED": "approved",
    "REVIEW_REQUIRED": "required",
    "CHANGES_REQUESTED": "changes_requested",
}


CHECK_RUN_WAITING: dict[str, CheckStatus] = {
    "QUEUED": "queued",
    "WAITING": "queued",
    "PENDING": "queued",
    "REQUESTED": "queued",
    "IN_PROGRESS": "running",
}
CHECK_RUN_FAILED = {
    "FAILURE",
    "TIMED_OUT",
    "STARTUP_FAILURE",
    "ACTION_REQUIRED",
    "CANCELLED",
}
STATUS_WAITING: dict[str, CheckStatus] = {"EXPECTED": "queued", "PENDING": "running"}
STATUS_FAILED = {"FAILURE", "ERROR"}


def _moment(value: str | None) -> datetime | None:
    if not value:
        return None

    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _check_states(summary: dict) -> tuple[CheckState, ...]:
    found = []

    for node in (summary.get("contexts") or {}).get("nodes") or []:
        if node.get("__typename") == "CheckRun":
            name, since = node.get("name"), _moment(node.get("startedAt"))
            status: CheckStatus | None = CHECK_RUN_WAITING.get(node.get("status") or "")

            if node.get("status") == "COMPLETED" and (
                node.get("conclusion") in CHECK_RUN_FAILED
            ):
                status = "failure"
        else:
            name, since = node.get("context"), _moment(node.get("createdAt"))
            state = node.get("state") or ""
            status = "failure" if state in STATUS_FAILED else STATUS_WAITING.get(state)

        if name and status:
            found.append(CheckState(name=name, status=status, since=since))

    return tuple(found)


def _protected(error: str) -> bool:
    text = error.lower()

    return ("→ 422" in error or "→ 409" in error or "→ 403" in error) and (
        "protected" in text or "rule violation" in text
    )


def _tag(node: dict) -> TagRow:
    target = node.get("target") or {}

    if target.get("__typename") == "Tag":
        sha = (target.get("target") or {}).get("oid") or target.get("oid") or ""
        date = (target.get("tagger") or {}).get("date")
    else:
        sha = target.get("oid") or ""
        date = target.get("committedDate")

    return TagRow(
        name=node["name"],
        sha=sha,
        date=rest.parse_utc(date),
        subject=(target.get("message") or "").split("\n", 1)[0] or None,
    )


def _commit(r: dict) -> CommitRow:
    commit = r.get("commit") or {}
    author = commit.get("author") or {}

    return CommitRow(
        sha=r["sha"],
        subject=(commit.get("message") or "").split("\n", 1)[0],
        author=author.get("name") or (r.get("author") or {}).get("login"),
        date=rest.parse_utc(author.get("date")),
        message=commit.get("message") or "",
    )


def _text(r: dict | None) -> ChangeText | None:
    if r is None or "number" not in r:
        return None

    return ChangeText(
        number=r["number"],
        title=r.get("title") or "",
        body=r.get("body") or "",
        url=r.get("html_url"),
    )


def _rules_unavailable(message: str) -> bool:
    """GitHub answers 403 "Upgrade to GitHub Pro or make this repository public" when the plan has no branch rules: nothing to read, so nothing to require."""
    return "→ 403" in message and "upgrade to github pro" in message.lower()
