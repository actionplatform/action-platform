"""Release notes for an app's users, written from what a release holds: its conventional changelog, its commits, the pull requests they name and the issues those close.

Every input gets a ref id (`commit:<sha7>`, `pr:<n>`, `issue:<n>`). A bullet the model writes cites the ref ids it comes from; `ReleaseNotesTask.validate` drops a bullet whose citations are not commits, pull requests or issues of the release, and puts back every breaking change a commit declares (`!` or a `BREAKING CHANGE:` footer) that the answer left out. `markdown` renders what is left.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from pydantic import BaseModel, Field

from action_platform.abc.ai import AIInput
from action_platform.abc.source_host import DescribesChanges, ReadsRepository
from action_platform.core.ai.evidence import ground
from action_platform.core.ai.task import AITask, Dropped, Validated
from action_platform.core.context import CommitRow
from action_platform.core.release.changelog import COMMIT_RE, undated
from action_platform.core.release.versioning import Version

NUMBER = re.compile(r"(?:\(#|Merge pull request #|See merge request \S*!)(\d+)\)?")
REFERENCES = re.compile(r"(?:\s*\(#\d+\))+\s*$")
CLOSES = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s*:?\s+#(\d+)", re.IGNORECASE
)
BREAKING = re.compile(r"^BREAKING[ -]CHANGE:\s*(?P<text>.+(?:\n(?!\S+:).+)*)", re.M)
MAX_COMMITS = 200
MAX_DESCRIBED = 40
MAX_BODY = 4000
SECTIONS = (
    ("breaking", "Breaking changes"),
    ("highlights", "Highlights"),
    ("fixes", "Fixes"),
    ("security", "Security fixes"),
    ("dependencies", "Dependency updates"),
)


class Note(BaseModel):
    text: str = Field(description="One change, in words the app's users understand.")
    refs: list[str] = Field(
        description="The ref ids of the inputs this change comes from, such as commit:1a2b3c4, pr:12 or issue:3."
    )


class BreakingNote(Note):
    migration: str = Field(
        description="What a user has to do to keep working, taken from the inputs; empty when they say nothing."
    )


class ReleaseNotes(BaseModel):
    headline: str = Field(description="One sentence on what this release is about.")
    highlights: list[Note] = Field(default_factory=list)
    breaking: list[BreakingNote] = Field(default_factory=list)
    fixes: list[Note] = Field(default_factory=list)
    security: list[Note] = Field(default_factory=list)
    dependencies: list[Note] = Field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.bullets()

    def bullets(self) -> list[Note]:
        return [
            *self.highlights,
            *self.breaking,
            *self.fixes,
            *self.security,
            *self.dependencies,
        ]


@dataclass(frozen=True)
class Ref:
    id: str
    kind: str
    title: str
    body: str = ""
    url: str | None = None

    @property
    def label(self) -> str:
        return self.id.split(":", 1)[1] if self.kind == "commit" else f"#{self.number}"

    @property
    def number(self) -> int:
        return int(self.id.split(":", 1)[1]) if self.kind != "commit" else 0


@dataclass(frozen=True)
class Breaking:
    ref: str
    text: str
    migration: str


@dataclass
class ReleaseInput:
    """What a release holds, each piece under its ref id."""

    tag: str
    changelog: str
    refs: dict[str, Ref] = field(default_factory=dict)
    breaking: list[Breaking] = field(default_factory=list)

    def by_kind(self, kind: str) -> list[Ref]:
        return [r for r in self.refs.values() if r.kind == kind]


def commit_ref(sha: str) -> str:
    return f"commit:{sha[:7]}"


def breaking_of(row: CommitRow) -> Breaking | None:
    """The breaking change a commit declares: `type!:` in its subject or a `BREAKING CHANGE:` footer; None when it declares none."""
    message = row.message or row.subject
    footer = BREAKING.search(message)
    match = COMMIT_RE.match(row.subject)

    if not footer and not (match and match.group("bang")):
        return None

    text = REFERENCES.sub("", match.group("msg") if match else row.subject)
    migration = " ".join(footer.group("text").split()) if footer else ""

    return Breaking(commit_ref(row.sha), text.strip(), migration)


TAGGED = re.compile(r"^(?P<prefix>.*?v?)(?P<version>\d+\.\d+\.\d+(?:-[\w.]+)?)$")


def _order(version: Version) -> tuple:
    return (
        version.major,
        version.minor,
        version.patch,
        version.pre is None,
        version.pre or "",
    )


def previous_tag(tags: list[str], tag: str) -> str | None:
    """The tag released before `tag` under the same prefix: the highest stable version below a stable `tag`, the highest version below a pre-release one; None for a first release."""
    match = TAGGED.match(tag)

    if not match:
        return None

    prefix = match.group("prefix")
    this = Version.parse(match.group("version"))
    below = []

    for other in tags:
        found = TAGGED.match(other)

        if not found or found.group("prefix") != prefix or other == tag:
            continue

        version = Version.parse(found.group("version"))

        if _order(version) < _order(this) and (
            this.is_prerelease or not version.is_prerelease
        ):
            below.append((_order(version), other))

    return max(below)[1] if below else None


def numbers_in(text: str) -> list[int]:
    return list(dict.fromkeys(int(n) for n in NUMBER.findall(text)))


def closed_by(text: str) -> list[int]:
    return list(dict.fromkeys(int(n) for n in CLOSES.findall(text)))


def gather(
    reader: ReadsRepository,
    repo: str,
    tag: str,
    changelog: str,
    since: str | None,
    head: str,
) -> ReleaseInput:
    """The release's commits between `since` (the previous tag; None for a first release) and `head`, with the pull requests and issues they name when the host describes them."""
    rows = (
        reader.compare(repo, since, head)
        if since
        else reader.commits(repo, head, MAX_COMMITS)
    )[:MAX_COMMITS]
    found = ReleaseInput(tag=tag, changelog=changelog)
    numbers: list[int] = []

    for row in rows:
        ref = commit_ref(row.sha)
        body = (
            (row.message or "").split("\n", 1)[1].strip()
            if "\n" in (row.message or "")
            else ""
        )
        found.refs[ref] = Ref(ref, "commit", row.subject, body[:MAX_BODY])
        broken = breaking_of(row)

        if broken:
            found.breaking.append(broken)

        numbers.extend(numbers_in(row.message or row.subject))

    if not isinstance(reader, DescribesChanges):
        return found

    issues: list[int] = []

    for number in list(dict.fromkeys(numbers))[:MAX_DESCRIBED]:
        pr = reader.change_request(repo, number)

        if pr is not None:
            found.refs[f"pr:{number}"] = Ref(
                f"pr:{number}", "pr", pr.title, pr.body[:MAX_BODY], pr.url
            )
            issues.extend(closed_by(pr.body))
        else:
            issues.append(number)

    for number in list(dict.fromkeys(issues))[:MAX_DESCRIBED]:
        if f"issue:{number}" in found.refs or f"pr:{number}" in found.refs:
            continue

        issue = reader.issue(repo, number)

        if issue is not None:
            found.refs[f"issue:{number}"] = Ref(
                f"issue:{number}",
                "issue",
                issue.title,
                issue.body[:MAX_BODY],
                issue.url,
            )

    return found


class ReleaseNotesTask(AITask[ReleaseInput, ReleaseNotes]):
    """The notes of one release: every input under its ref id; a bullet citing none of them is dropped, a declared breaking change the answer leaves out is put back."""

    name = "release_notes"
    schema = ReleaseNotes
    effort = "medium"
    max_output = 8000

    def collect(self, source: ReleaseInput) -> list[AIInput]:
        inputs = [
            AIInput(
                ref="changelog",
                name=f"conventional changelog of {source.tag}",
                kind="changelog",
                content=undated(source.changelog),
            )
        ]
        inputs += [
            AIInput(
                ref=r.id,
                name=r.title,
                kind=r.kind,
                content=f"{r.title}\n\n{r.body}" if r.body else r.title,
            )
            for r in source.refs.values()
        ]

        if source.breaking:
            inputs.append(
                AIInput(
                    ref="breaking",
                    name="breaking changes the commits declare",
                    kind="note",
                    content="\n".join(
                        f"- {b.ref}: {b.text}"
                        + (f" (migration: {b.migration})" if b.migration else "")
                        for b in source.breaking
                    ),
                )
            )

        return inputs

    def validate(
        self, out: ReleaseNotes, source: ReleaseInput
    ) -> Validated[ReleaseNotes]:
        refs = set(source.refs)
        dropped: list[Dropped] = []
        kept: dict[str, list] = {}

        for key, _ in SECTIONS:
            found = ground(
                [n for n in getattr(out, key) if n.text.strip()],
                refs,
                lambda note: note.refs,
                lambda note, cited: note.model_copy(update={"refs": cited}),
                key,
            )
            kept[key] = found.kept
            dropped += found.dropped

        cited = {r for note in kept["breaking"] for r in note.refs}

        for broken in source.breaking:
            if broken.ref not in cited:
                kept["breaking"].append(
                    BreakingNote(
                        text=broken.text, refs=[broken.ref], migration=broken.migration
                    )
                )
                dropped.append(
                    Dropped(
                        "breaking",
                        f"leaves out the breaking change {broken.ref} declares",
                    )
                )

        return Validated(ReleaseNotes(headline=out.headline.strip(), **kept), dropped)


def _cite(refs: list[str], known: dict[str, Ref]) -> str:
    labels = []

    for id in refs:
        ref = known.get(id)

        if ref is None:
            continue

        labels.append(f"[{ref.label}]({ref.url})" if ref.url else ref.label)

    return f" ({', '.join(labels)})" if labels else ""


def markdown(notes: ReleaseNotes, found: ReleaseInput) -> str:
    lines = [notes.headline, ""] if notes.headline else []

    for key, title in SECTIONS:
        items = getattr(notes, key)

        if not items:
            continue

        lines += [f"### {title}", ""]

        for note in items:
            lines.append(f"- {note.text}{_cite(note.refs, found.refs)}")

            if isinstance(note, BreakingNote) and note.migration.strip():
                lines.append(f"  - Migration: {note.migration.strip()}")

        lines.append("")

    return "\n".join(lines).rstrip() + "\n"
