"""GitLab SourceHost provider over the REST API v4 (gitlab.com or self-hosted via `base_url`)."""

from __future__ import annotations

import base64
import re
import urllib.parse
from datetime import datetime
from pathlib import Path

from action_platform.abc.source_host import SourceHost
from action_platform.core import archive, rest
from action_platform.core.context import (
    ChangeText,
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
    TagRow,
)
from action_platform.core.exception import BranchProtected, ProviderError

TREE_PAGES = 50


class SourceGitlab(SourceHost):
    """
    Args:
        repo (str): "group/name" (subgroups allowed: "group/sub/name").
        token (str | None): personal / project / group access token.
        base_url (str | None): instance root, e.g. https://gitlab.example.com (default https://gitlab.com).
    """

    name = "gitlab"

    def __init__(
        self, repo: str, token: str | None = None, base_url: str | None = None
    ) -> None:
        self.repo = repo
        self.token = token
        self.web = (base_url or "https://gitlab.com").rstrip("/")
        self.api = f"{self.web}/api/v4"

    def _require_credentials(self) -> None:
        if not self.token:
            raise ProviderError(
                "no GitLab credentials for this repository: on the platform, connect a GitLab host "
                "in Settings; on the CLI, set ACTION_PLATFORM_GITLAB_TOKEN"
            )

    @property
    def _id(self) -> str:
        return urllib.parse.quote(self.repo, safe="")

    def _rest(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        ok: tuple[int, ...] = (200, 201, 204),
    ):
        self._require_credentials()

        return rest.call(
            method,
            f"{self.api}{path}",
            {"authorization": f"Bearer {self.token}"},
            body,
            ok,
        )

    def detect(self, remote_url: str) -> bool:
        return "gitlab.com" in remote_url or self.web in remote_url

    def create_repository(
        self, repo: str, description: str = "", private: bool = False
    ) -> str:
        namespace, name = repo.rsplit("/", 1)
        body = {
            "name": name,
            "path": name,
            "description": description,
            "visibility": "private" if private else "public",
            "initialize_with_readme": False,
        }
        me = self._rest("GET", "/user")

        if me.get("username") != namespace:
            group = self._rest(
                "GET", f"/groups/{urllib.parse.quote(namespace, safe='')}"
            )
            body["namespace_id"] = group["id"]

        try:
            data = self._rest("POST", "/projects", body)
        except ProviderError as e:
            if "has already been taken" not in str(e):
                raise
            raise ProviderError(
                f"{repo} already exists on GitLab: generate the app under another name or owner, or add the existing repository instead"
            ) from e

        return data.get("http_url_to_repo") or f"{self.web}/{repo}.git"

    def delete_repository(self, repo: str) -> None:
        try:
            project = (
                self._rest("GET", f"/projects/{urllib.parse.quote(repo, safe='')}")
                or {}
            )
        except ProviderError as e:
            if "→ 404" not in str(e):
                raise
            return

        path = f"/projects/{project.get('id', urllib.parse.quote(repo, safe=''))}"

        if not project.get("marked_for_deletion_on"):
            try:
                self._rest("DELETE", path, ok=(200, 202, 204))
            except ProviderError as e:
                if "→ 404" in str(e):
                    return
                if "already been marked for deletion" not in str(e):
                    raise

        try:
            scheduled = self._rest("GET", path) or {}
        except ProviderError:
            return

        if scheduled.get("marked_for_deletion_on") and scheduled.get(
            "path_with_namespace"
        ):
            full_path = urllib.parse.quote(scheduled["path_with_namespace"], safe="")

            try:
                self._rest(
                    "DELETE",
                    f"{path}?permanently_remove=true&full_path={full_path}",
                    ok=(200, 202, 204),
                )
            except ProviderError:
                return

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
        if prerelease:
            notes = f"_Pre-release_\n\n{notes}"

        data = self._rest(
            "POST",
            f"/projects/{self._id}/releases",
            {"tag_name": tag, "name": name or tag, "description": notes},
        )

        return ReleaseRef(
            id=tag,
            tag=tag,
            url=data.get("_links", {}).get(
                "self", f"{self.web}/{self.repo}/-/releases/{tag}"
            ),
        )

    def open_pr(
        self,
        ctx: Context,
        base: str,
        head: str,
        title: str,
        body: str,
        draft: bool = False,
    ) -> PRRef:
        try:
            data = self._rest(
                "POST",
                f"/projects/{self._id}/merge_requests",
                {
                    "source_branch": head,
                    "target_branch": base,
                    "title": f"Draft: {title}" if draft else title,
                    "description": body,
                },
            )
        except ProviderError as e:
            if "already exists" not in str(e):
                raise
            rows = self._rest(
                "GET",
                f"/projects/{self._id}/merge_requests?state=opened&source_branch={head}",
            )
            if not rows:
                raise
            data = rows[0]

        return PRRef(number=data["iid"], url=data["web_url"])

    def open_pull_request_for(self, repo: str, head: str, base: str) -> PRRef | None:
        project = urllib.parse.quote(repo, safe="")
        rows = self._rest(
            "GET",
            f"/projects/{project}/merge_requests?state=opened"
            f"&source_branch={urllib.parse.quote(head, safe='')}"
            f"&target_branch={urllib.parse.quote(base, safe='')}",
        )

        if not rows:
            return None

        return PRRef(number=rows[0]["iid"], url=rows[0]["web_url"], existing=True)

    def merged_pull_request_for(
        self, repo: str, head: str, base: str, sha: str
    ) -> PRRef | None:
        project = urllib.parse.quote(repo, safe="")
        rows = self._rest(
            "GET",
            f"/projects/{project}/merge_requests?state=merged"
            f"&source_branch={urllib.parse.quote(head, safe='')}"
            f"&target_branch={urllib.parse.quote(base, safe='')}",
        )
        found = [r for r in rows or [] if r.get("sha") == sha]

        if not found:
            return None

        return PRRef(number=found[0]["iid"], url=found[0]["web_url"], existing=True)

    def update_pull_request(self, repo: str, number: int, body: str) -> None:
        project = urllib.parse.quote(repo, safe="")
        self._rest(
            "PUT",
            f"/projects/{project}/merge_requests/{number}",
            {"description": body},
        )

    def pull_request(self, repo: str, number: int) -> PullRequestState:
        path = f"/projects/{urllib.parse.quote(repo, safe='')}/merge_requests/{number}"
        found = self._rest("GET", path) or {}

        try:
            approvals = self._rest("GET", f"{path}/approvals") or {}
        except rest.Missing:
            approvals = {}

        return PullRequestState(
            number=found["iid"],
            url=found["web_url"],
            head=found["source_branch"],
            base=found["target_branch"],
            sha=found["sha"],
            state=MR_STATE.get(found.get("state"), "closed"),
            draft=bool(found.get("draft") or found.get("work_in_progress")),
            checks=_pipeline(found.get("head_pipeline")),
            reviews=_approvals(approvals),
        )

    def merge_pull_request(
        self, repo: str, number: int, method: str, sha: str
    ) -> MergeRef:
        if method == "rebase":
            raise ProviderError(
                "GitLab merges with the project's own merge method: set this kind to merge or squash in [gitflow.merge]"
            )

        data = (
            self._rest(
                "PUT",
                f"/projects/{urllib.parse.quote(repo, safe='')}/merge_requests/{number}/merge",
                {"sha": sha, "squash": method == "squash"},
            )
            or {}
        )

        if data.get("state") != "merged":
            raise ProviderError(
                f"GitLab did not merge !{number}: {data.get('merge_error') or data.get('state')}"
            )

        return MergeRef(
            number=number,
            sha=data.get("squash_commit_sha")
            or data.get("merge_commit_sha")
            or data.get("sha")
            or sha,
        )

    def create_issue(
        self, repo: str, title: str, body: str, labels: list[str] | None = None
    ) -> IssueRef:
        data = self._rest(
            "POST",
            f"/projects/{urllib.parse.quote(repo, safe='')}/issues",
            {"title": title, "description": body, "labels": ",".join(labels or [])},
        )

        return IssueRef(number=data["iid"], url=data["web_url"])

    def mark_ready(self, repo: str, number: int) -> None:
        path = f"/projects/{urllib.parse.quote(repo, safe='')}/merge_requests/{number}"
        found = self._rest("GET", path) or {}
        title = str(found.get("title") or "")
        ready = DRAFT_TITLE.sub("", title)

        if ready != title:
            self._rest("PUT", path, {"title": ready})

    def label_pull_request(
        self,
        repo: str,
        number: int,
        label: str,
        color: str = "",
        description: str = "",
    ) -> bool:
        project = urllib.parse.quote(repo, safe="")

        try:
            self._rest(
                "POST",
                f"/projects/{project}/labels",
                {
                    "name": label,
                    "color": f"#{color or 'ededed'}",
                    "description": description,
                },
            )
        except ProviderError as e:
            if "→ 409" not in str(e):
                return False

        try:
            self._rest(
                "PUT",
                f"/projects/{project}/merge_requests/{number}",
                {"add_labels": label},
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
        body: dict = {
            "branch": branch,
            "commit_message": message,
            "actions": [
                {
                    "action": "create" if path in added else "update",
                    "file_path": path,
                    "content": text,
                }
                for path, text in files.items()
            ],
        }

        if create:
            body["start_sha"] = parent

        try:
            data = self._rest("POST", f"/projects/{self._id}/repository/commits", body)
        except ProviderError as e:
            if "→ 403" in str(e):
                raise BranchProtected(
                    f"{branch} of {self.repo} is protected: {e}"
                ) from e

            raise

        return data["id"]

    def tag_commit(self, tag: str, sha: str, message: str) -> None:
        self._rest(
            "POST",
            f"/projects/{self._id}/repository/tags",
            {"tag_name": tag, "ref": sha, "message": message},
        )

    def merge_rules(self, branch: str) -> list[str]:
        try:
            rules = self._rest("GET", f"/projects/{self._id}/approval_rules")
        except ProviderError:
            rules = []

        needed = sum(
            int(r.get("approvals_required") or 0)
            for r in rules or []
            if not r.get("protected_branches")
            or any(b.get("name") == branch for b in r["protected_branches"])
        )

        return [f"{needed} approval(s)"] if needed else []

    def create_branch(self, branch: str, sha: str) -> bool:
        try:
            self._rest(
                "POST",
                f"/projects/{self._id}/repository/branches",
                {"branch": branch, "ref": sha},
            )
        except ProviderError as e:
            if "already exists" in str(e):
                return False

            raise

        return True

    def delete_branch(self, branch: str) -> None:
        name = urllib.parse.quote(branch, safe="")

        try:
            self._rest("DELETE", f"/projects/{self._id}/repository/branches/{name}")
        except rest.Missing:
            return

    def releases(self, repo: str) -> list[ReleaseRow]:
        headers = {"authorization": f"Bearer {self.token}"} if self.token else {}

        return [
            ReleaseRow(
                tag=r["tag_name"],
                name=r.get("name"),
                body=r.get("description"),
                url=((r.get("_links") or {}).get("self"))
                or f"{self.web}/{repo}/-/releases/{r['tag_name']}",
                author=(r.get("author") or {}).get("username"),
                sha=((r.get("commit") or {}).get("id") or "")[:7] or None,
                prerelease=bool(r.get("upcoming_release"))
                or bool(RC.search(r["tag_name"])),
                draft=False,
                published_at=rest.parse_utc(
                    r.get("released_at") or r.get("created_at")
                ),
                source="gitlab",
            )
            for r in rest.get_pages(
                f"{self.api}/projects/{urllib.parse.quote(repo, safe='')}/releases",
                headers,
            )
        ]

    def _described(self, path: str) -> dict | None:
        try:
            data = rest.call("GET", f"{self.api}{path}", self._read_headers())
        except rest.Missing:
            return None

        return data if isinstance(data, dict) else None

    def change_request(self, repo: str, number: int) -> ChangeText | None:
        project = urllib.parse.quote(repo, safe="")

        return _text(self._described(f"/projects/{project}/merge_requests/{number}"))

    def issue(self, repo: str, number: int) -> ChangeText | None:
        project = urllib.parse.quote(repo, safe="")

        return _text(self._described(f"/projects/{project}/issues/{number}"))

    def release_of(self, repo: str, tag: str) -> ReleaseRow | None:
        project = urllib.parse.quote(repo, safe="")
        r = self._described(
            f"/projects/{project}/releases/{urllib.parse.quote(tag, safe='')}"
        )

        if r is None:
            return None

        return ReleaseRow(
            tag=r["tag_name"],
            name=r.get("name"),
            body=r.get("description"),
            url=((r.get("_links") or {}).get("self"))
            or f"{self.web}/{repo}/-/releases/{r['tag_name']}",
            author=(r.get("author") or {}).get("username"),
            sha=((r.get("commit") or {}).get("id") or "")[:7] or None,
            prerelease=bool(r.get("upcoming_release"))
            or bool(RC.search(r["tag_name"])),
            draft=False,
            published_at=rest.parse_utc(r.get("released_at") or r.get("created_at")),
            source="gitlab",
        )

    def update_release(self, repo: str, tag: str, body: str) -> None:
        project = urllib.parse.quote(repo, safe="")
        self._rest(
            "PUT",
            f"/projects/{project}/releases/{urllib.parse.quote(tag, safe='')}",
            {"description": body},
        )

    def pull_requests(
        self, repo: str, since: datetime | None = None
    ) -> list[PullRequestRow]:
        headers = {"authorization": f"Bearer {self.token}"} if self.token else {}

        return [
            self._pull_request_row(r)
            for r in rest.get_pages(
                f"{self.api}/projects/{urllib.parse.quote(repo, safe='')}/merge_requests?state=all&order_by=updated_at",
                headers,
                10,
                enough=rest.older_than(since, "updated_at"),
            )
        ]

    def open_pull_requests(self, repo: str, base: str) -> list[PullRequestRow]:
        headers = {"authorization": f"Bearer {self.token}"} if self.token else {}

        return [
            self._pull_request_row(r)
            for r in rest.get_pages(
                f"{self.api}/projects/{urllib.parse.quote(repo, safe='')}/merge_requests?state=opened&target_branch={urllib.parse.quote(base, safe='')}",
                headers,
                10,
            )
        ]

    @staticmethod
    def _pull_request_row(r: dict) -> PullRequestRow:
        return PullRequestRow(
            number=r["iid"],
            title=r["title"],
            url=r["web_url"],
            author=(r.get("author") or {}).get("username"),
            head=r["source_branch"],
            base=r["target_branch"],
            state="merged"
            if r.get("state") == "merged"
            else "open"
            if r.get("state") == "opened"
            else "closed",
            draft=bool(r.get("draft")),
            created_at=rest.parse_utc(r["created_at"]),
            updated_at=rest.parse_utc(r["updated_at"]),
            merged_at=rest.parse_utc(r.get("merged_at")),
            source="gitlab",
            head_sha=r.get("sha"),
        )

    def pull_request_review(
        self, repo: str, number: int, author: str | None = None
    ) -> PullRequestReview:
        base = f"{self.api}/projects/{urllib.parse.quote(repo, safe='')}/merge_requests/{number}"
        headers = self._read_headers()
        commits = rest.get_pages(f"{base}/commits", headers, 3)
        notes = [
            n
            for n in rest.call(
                "GET",
                f"{base}/notes?sort=asc&order_by=created_at&per_page=100",
                headers,
            )
            or []
            if (n.get("author") or {}).get("username") != author
        ]
        approvals = rest.call("GET", f"{base}/approvals", headers) or {}

        return PullRequestReview(
            first_commit_at=rest.earliest(c.get("authored_date") for c in commits),
            first_review_at=rest.earliest(n.get("created_at") for n in notes),
            approved=any(
                ((a.get("user") or {}).get("username")) != author
                for a in approvals.get("approved_by") or []
            ),
        )

    def _read_headers(self) -> dict[str, str]:
        return {"authorization": f"Bearer {self.token}"} if self.token else {}

    def _project_api(self, repo: str) -> str:
        return f"{self.api}/projects/{urllib.parse.quote(repo, safe='')}/repository"

    def commits(
        self, repo: str, ref: str, limit: int = 50, path: str | None = None
    ) -> list[CommitRow]:
        only = f"&path={urllib.parse.quote(path)}" if path else ""
        rows = rest.call(
            "GET",
            f"{self._project_api(repo)}/commits?ref_name={urllib.parse.quote(ref, safe='')}&per_page={max(1, min(limit, 100))}{only}",
            self._read_headers(),
        )

        return [_commit(r) for r in rows or []][:limit]

    def compare(self, repo: str, base: str, head: str) -> list[CommitRow]:
        data = rest.call(
            "GET",
            f"{self._project_api(repo)}/compare?from={urllib.parse.quote(base, safe='')}&to={urllib.parse.quote(head, safe='')}",
            self._read_headers(),
        )

        return [_commit(r) for r in reversed((data or {}).get("commits") or [])]

    def changed_files(self, repo: str, base: str, head: str) -> list[str] | None:
        data = rest.call(
            "GET",
            f"{self._project_api(repo)}/compare?from={urllib.parse.quote(base, safe='')}&to={urllib.parse.quote(head, safe='')}",
            self._read_headers(),
        )
        data = data or {}

        if data.get("compare_timeout"):
            return None

        return [
            p
            for d in data.get("diffs") or []
            for p in (d.get("new_path"), d.get("old_path"))
            if p
        ]

    def file(self, repo: str, ref: str, path: str) -> str | None:
        try:
            data = rest.call(
                "GET",
                f"{self._project_api(repo)}/files/{urllib.parse.quote(path, safe='')}?ref={urllib.parse.quote(ref, safe='')}",
                self._read_headers(),
            )
        except rest.Missing:
            return None

        if not isinstance(data, dict):
            return None

        return base64.b64decode(data.get("content") or "").decode(errors="replace")

    def listing(self, repo: str, ref: str, path: str) -> list[str]:
        try:
            rows = rest.get_pages(
                f"{self._project_api(repo)}/tree?path={urllib.parse.quote(path.strip('/'), safe='')}&ref={urllib.parse.quote(ref, safe='')}",
                self._read_headers(),
            )
        except rest.Missing:
            return []

        return [r["path"] for r in rows if r.get("type") == "blob" and r.get("path")]

    def tree(self, repo: str, ref: str) -> list[str] | None:
        try:
            rows = rest.get_pages(
                f"{self._project_api(repo)}/tree?recursive=true&ref={urllib.parse.quote(ref, safe='')}",
                self._read_headers(),
                TREE_PAGES,
            )
        except rest.Missing:
            return []

        if len(rows) >= TREE_PAGES * 100:
            return None

        return [r["path"] for r in rows if r.get("type") == "blob" and r.get("path")]

    def archive(self, repo: str, ref: str, dest: Path) -> None:
        archive.fetch(
            lambda file: rest.download(
                f"{self._project_api(repo)}/archive.tar.gz?sha={urllib.parse.quote(ref, safe='')}",
                self._read_headers(),
                file,
            ),
            dest,
        )

    def tags(self, repo: str) -> list[TagRow]:
        return [
            TagRow(
                name=r["name"],
                sha=(r.get("commit") or {}).get("id") or r.get("target") or "",
                date=rest.parse_utc(
                    r.get("created_at") or (r.get("commit") or {}).get("created_at")
                ),
                subject=(
                    r.get("message") or (r.get("commit") or {}).get("title") or ""
                ).split("\n", 1)[0]
                or None,
            )
            for r in rest.get_pages(
                f"{self._project_api(repo)}/tags?order_by=updated&sort=desc",
                self._read_headers(),
                2,
            )
        ]


MR_STATE = {
    "opened": "open",
    "merged": "merged",
    "closed": "closed",
    "locked": "closed",
}
PIPELINE_FAILED = {"failed", "canceled"}
DRAFT_TITLE = re.compile(r"^\s*(?:\[draft\]|\(draft\)|draft:)\s*", re.IGNORECASE)


def _pipeline(pipeline: dict | None) -> str | None:
    status = (pipeline or {}).get("status")

    if not status:
        return None

    if status == "success":
        return "success"

    return "failure" if status in PIPELINE_FAILED else "pending"


def _approvals(approvals: dict) -> str | None:
    if (approvals.get("approvals_left") or 0) > 0:
        return "required"

    if (approvals.get("approvals_required") or 0) > 0:
        return "approved"

    return None


def _commit(r: dict) -> CommitRow:
    return CommitRow(
        sha=r["id"],
        subject=r.get("title") or (r.get("message") or "").split("\n", 1)[0],
        author=r.get("author_name"),
        date=rest.parse_utc(r.get("authored_date") or r.get("created_at")),
        message=r.get("message") or r.get("title") or "",
    )


def _text(r: dict | None) -> ChangeText | None:
    if r is None or "iid" not in r:
        return None

    return ChangeText(
        number=r["iid"],
        title=r.get("title") or "",
        body=r.get("description") or "",
        url=r.get("web_url"),
    )


RC = re.compile(r"-rc\.")
