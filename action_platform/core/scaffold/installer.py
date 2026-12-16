"""Install the platform in an existing repository without touching its code or deploy files."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from action_platform.core.deploy_rule import HINT, RULE, starting_triggers
from action_platform.core.exception import ActionPlatformError
from action_platform.core.files import CHANGELOG_FILE, CONFIG_FILE
from action_platform.core.flow.local.repository import Repository
from action_platform.core.manifest import toml_str
from action_platform.core.release.components import parse as parse_components
from action_platform.core.scaffold.catalog import Matrix, load_matrix
from action_platform.core.scaffold.existing import (
    CI_MARKERS,
    ci_for_remote,
    ci_in_repository,
    declared_ci,
    declared_components,
    source_host_of,
)
from action_platform.core.scaffold.language import (
    SHELL,
    detect_language,
    detect_stack,
)
from action_platform.core.scaffold.seed import Seed, changelog_style, seed
from action_platform.core.wiring import slot, wired

WORKFLOWS = ["code-quality.yml", "conventional-commit.yml", "gitflow.yml", "trivy.yml"]

CI_FILES = {
    "github": [".github/workflows/" + w for w in WORKFLOWS],
    "gitlab": [".gitlab-ci.yml"],
    "jenkins": ["Jenkinsfile"],
    "bitbucket": ["bitbucket-pipelines.yml"],
    "none": [],
}


GITATTRIBUTES_FILE = ".gitattributes"

BINARY_EXTENSIONS = (
    "png jpg jpeg gif ico webp pdf zip gz tgz jar woff woff2 ttf otf eot".split()
)

GITATTRIBUTES = "* text=auto eol=lf\n\n" + "".join(
    f"*.{ext} binary\n" for ext in BINARY_EXTENSIONS
)

JENKINS_STAGES = """library identifier: 'ci-jenkins@v1',
        retriever: modernSCM([$class: 'GitSCMSource',
                              remote: 'https://github.com/actionplatform/ci-jenkins.git'])

stage('Check') {{
    steps {{
        apSetup(language: '{language}')
        apCheck(language: '{language}')
    }}
}}
stage('Commits') {{
    when {{ changeRequest() }}
    steps {{ apConventionalCommit() }}
}}
stage('Git-flow') {{
    when {{ changeRequest() }}
    steps {{ apGitflow() }}
}}
"""

AGENTS = (
    """# AGENTS.md

Rules an AI agent (or a new contributor) follows in this repo. Added by `action-platform install`; keep it current.

[Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/): `type(scope)!: description` — `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`. One commit per concern; stage files explicitly — never `git add .`. Enforced by git hooks (`action-platform install`) and CI.

Git-flow: work on `<kind>/<code>[-slug]` started with `action-platform branch <kind> <code>`. Kinds: `feature bugfix hotfix release support chore docs refactor test ci perf`. Never commit on `main`, `master` or `develop`; `feature`/`bugfix` merge into `develop`, `release`/`hotfix` into `main` and `develop`.

Never mention AI or AI tools in commit messages, pull request or issue text, code, comments, documentation, templates or skills: no Claude, Claude Code, Codex, Gemini, ChatGPT, Copilot, no `Co-Authored-By` trailer for an AI, no "Generated with", no "AI-assisted" badge. Enforced by git hooks and CI.

`platform.toml` declares the project; `action-platform release` cuts versions from `LAST_VERSION`; `action-platform gitflow audit` audits a branch before a pull request.

"""
    + RULE
    + """
"""
)


EMPTY = "empty"

NONE = "none"

LANGUAGE_OPTIONAL = (EMPTY, "automation")

TEMPLATELESS = (SHELL,)


class InstallError(ActionPlatformError):
    """Cannot install the platform in this directory."""


@dataclass
class Plan:
    root: Path
    language: str
    type: str
    ci: str
    created: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    hooks_installed: bool = False
    hooks_preserved: list[str] = field(default_factory=list)
    hooks_skipped: str | None = None
    detected_ci: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ci_snippet: str = ""
    seeds: list[Seed] = field(default_factory=list)

    def report(self) -> dict:
        """The CI the plan settled on and what it found on the way: the CIs already in the repository, the warnings, the stages to paste into a kept Jenkinsfile."""
        return {
            "ci": self.ci,
            "detected_ci": self.detected_ci,
            "warnings": self.warnings,
            "ci_snippet": self.ci_snippet,
        }


@slot("installer")
class Installer:
    """Bring an existing repository onto the platform: platform.toml, LAST_VERSION, AGENTS.md, .gitattributes, the quality config and CI files borrowed from the closest template, the git hooks. `plan()` says what would happen; `apply()` does it."""

    def __init__(
        self,
        root: Path,
        type_: str = "web",
        language: str | None = None,
        ci: str | None = None,
        name: str | None = None,
        version: str | None = None,
    ) -> None:
        self.root = Path(root).resolve()
        self.repo = Repository(self.root)
        self.type = type_
        self.requested_language = language
        self.requested_ci = ci
        self.name = name
        self.version = version

    def plan(self) -> Plan:
        return self._run(dry_run=True)

    def apply(self) -> Plan:
        return self._run(dry_run=False)

    def _trigger_warnings(self) -> list[str]:
        """A warning for each workflow of the repository that a release or a tag push starts: a deploy begins only when the platform dispatches it."""
        folder = self.root / ".github" / "workflows"

        if not folder.is_dir():
            return []

        warnings: list[str] = []

        for path in sorted([*folder.glob("*.yml"), *folder.glob("*.yaml")]):
            found = starting_triggers(
                path.read_text(encoding="utf-8", errors="replace")
            )

            if found:
                warnings.append(f"{path.name} starts on {' and '.join(found)}: {HINT}")

        return warnings

    def _run(self, dry_run: bool) -> Plan:
        if not self.repo.exists():
            raise InstallError(f"{self.root} is not a git repository")

        detected = ci_in_repository(self.root)
        ci = self.requested_ci or declared_ci(self.root)

        if not ci and len(detected) > 1:
            raise InstallError(
                f"the repository already runs more than one CI ({', '.join(CI_MARKERS[d] for d in detected)}); "
                "pass --ci with the one the platform's checks belong to, or --ci none"
            )

        ci = ci or (detected[0] if detected else ci_for_remote(self.repo))
        language = resolve_language(self.root, self.type, self.requested_language)

        if ci not in CI_FILES:
            raise InstallError(f"unknown ci: {ci} (available: {', '.join(CI_FILES)})")

        repo, matrix = load_matrix()
        quality = self._quality_leaf(repo, matrix, language)
        source = quality or _any_leaf(repo, matrix)
        plan = Plan(
            root=self.root,
            language=language,
            type=self.type,
            ci=ci,
            detected_ci=detected,
            warnings=[
                f"{CI_MARKERS[d]} found; installing {ci} CI files runs a second CI next to it"
                for d in detected
                if d != ci and ci != "none"
            ],
        )

        plan.warnings.extend(self._trigger_warnings())

        if language and quality is None:
            plan.warnings.append(
                f"no quality config for {language}: installed without .code_quality/ and the code-quality workflow"
            )

        _write(
            plan,
            CONFIG_FILE,
            _platform_toml(
                self.repo, self.type, language, ci, self.name or self.root.name
            ),
            dry_run,
        )
        self._seed(plan, dry_run)
        _write(plan, "AGENTS.md", AGENTS, dry_run)
        _write(plan, GITATTRIBUTES_FILE, GITATTRIBUTES, dry_run)

        if quality is not None:
            _copy_tree(plan, quality / ".code_quality", ".code_quality", dry_run)

        for rel in CI_FILES[ci]:
            if quality is None and "code-quality" in rel:
                continue

            _copy_file(plan, source / rel, rel, dry_run)

        if ci == "jenkins" and (self.root / "Jenkinsfile").is_file():
            plan.ci_snippet = JENKINS_STAGES.format(language=language)

        if not dry_run:
            report = wired.gitflow(self.repo).install_hooks()
            plan.hooks_installed = bool(report)
            plan.hooks_preserved = list(report.preserved)
            plan.hooks_skipped = report.skipped

        return plan

    def _quality_leaf(self, repo: Path, matrix: Matrix, language: str) -> Path | None:
        """The template the quality config comes from, None when there is none to borrow; a requested language outside TEMPLATELESS with no template is refused."""
        if not language or self.type == EMPTY:
            return None

        found = _source_leaf(repo, matrix, language, detect_stack(self.root, language))

        if found is None and self.requested_language and language not in TEMPLATELESS:
            raise InstallError(
                f"no template with language {language!r} to borrow config from"
            )

        return found

    def _seed(self, plan: Plan, dry_run: bool) -> None:
        """LAST_VERSION of the root and of every component an existing platform.toml declares, each from its own tags, manifest or CHANGELOG."""
        for component in parse_components(declared_components(self.root)).values():
            try:
                found, warnings = seed(
                    self.repo, component, self.version if component.root else None
                )
            except ValueError as e:
                raise InstallError(str(e)) from e

            if (self.root / found.file).exists():
                plan.skipped.append(found.file)
                continue

            _write(plan, found.file, f"{found.version}\n", dry_run)
            plan.seeds.append(found)
            plan.warnings.extend(warnings)
            style = changelog_style(component.dir(self.root) / CHANGELOG_FILE)

            if style:
                plan.warnings.append(
                    f"{Path(found.file).with_name(CHANGELOG_FILE).as_posix()} starts with {style!r}; "
                    "release adds its entries above it as '## vX.Y.Z — date'"
                )


def resolve_language(root: Path, type_: str, requested: str | None) -> str:
    """The requested language (`none` as ""), else the detected one; an `empty` project is never detected."""
    if requested == NONE:
        return ""

    if requested or type_ == EMPTY:
        return requested or ""

    return detect_language(root)


def install(
    root: Path,
    type_: str = "web",
    language: str | None = None,
    ci: str | None = None,
    dry_run: bool = False,
    name: str | None = None,
    version: str | None = None,
) -> Plan:
    installer = wired.installer(
        root, type_=type_, language=language, ci=ci, name=name, version=version
    )

    return installer.plan() if dry_run else installer.apply()


def _any_leaf(repo: Path, matrix: Matrix) -> Path:
    for leaf in matrix.leaves:
        candidate = repo / leaf.directory / "{{cookiecutter.project_slug}}"

        if candidate.is_dir():
            return candidate

    raise InstallError("no template to borrow CI files from")


SAME_TOOLCHAIN = {"kotlin": "java"}


def _source_leaf(
    repo: Path, matrix: Matrix, language: str, stack: str = ""
) -> Path | None:
    for wanted in dict.fromkeys([language, SAME_TOOLCHAIN.get(language, language)]):
        found = []

        for leaf in matrix.leaves:
            candidate = repo / leaf.directory / "{{cookiecutter.project_slug}}"
            cq = candidate / ".code_quality"

            if cq.is_dir() and _language_of(repo / leaf.directory) == wanted:
                found.append((leaf, candidate))

        if found:
            return next(
                (c for leaf, c in found if stack and leaf.stack == stack), found[0][1]
            )

    return None


def _language_of(leaf_dir: Path) -> str:
    try:
        return json.loads(
            (leaf_dir / "cookiecutter.json").read_text(encoding="utf-8")
        ).get("_language", "")
    except (OSError, ValueError):
        return ""


def _platform_toml(
    repo: Repository, type_: str, language: str, ci: str, name: str | None = None
) -> str:
    kind, slug, base_url = source_host_of(repo.remote_url())
    name = name or (slug.rsplit("/", 1)[-1] if slug else repo.path.name)
    text = f"[project]\nname = {toml_str(name)}\ntype = {toml_str(type_)}\nci = {toml_str(ci)}\nlanguage = {toml_str(language)}\n"

    if slug:
        text += f"\n[source_host]\nkind = {toml_str(kind)}\nrepo = {toml_str(slug)}\n"

        if base_url:
            text += f"base_url = {toml_str(base_url)}\n"

    text += '\n[release]\nstrategy = "semver"\nchangelog = "conventional"\n'

    return text


def _write(plan: Plan, rel: str, content: str, dry_run: bool) -> None:
    target = plan.root / rel

    if target.exists():
        plan.skipped.append(rel)
        return

    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")

    plan.created.append(rel)


def _copy_file(plan: Plan, source: Path, rel: str, dry_run: bool) -> None:
    if not source.exists():
        return

    target = plan.root / rel

    if target.exists():
        plan.skipped.append(rel)
        return

    if not dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    plan.created.append(rel)


def _copy_tree(plan: Plan, source: Path, rel: str, dry_run: bool) -> None:
    if not source.is_dir():
        return

    target = plan.root / rel

    if target.exists():
        plan.skipped.append(rel + "/")
        return

    if not dry_run:
        shutil.copytree(source, target)

    plan.created.append(rel + "/")
