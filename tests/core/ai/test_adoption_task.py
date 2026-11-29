"""The adoption task on four repositories off the standard path, a FakeProvider answering with each fixture's answer.json: what is sent, and what the platform's check keeps (expected.json)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from action_platform.core.ai import AIRunner, prompt_text
from action_platform.core.ai.tasks import AdoptionCatalog, AdoptionSource, AdoptionTask
from action_platform.core.repo_view import LocalView
from action_platform.providers.ai import FakeProvider

FIXTURES = Path(__file__).parent / "fixtures" / "adoption"
CASES = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir())
CATALOG = AdoptionCatalog(
    types=("web", "static", "worker", "job", "library", "cli"),
    languages=("go", "java", "node", "python"),
    ci=("github", "gitlab", "jenkins", "bitbucket", "none"),
    deploy_targets=("docker", "npm", "pypi", "go", "dokploy", "aws/lambda"),
    checks=("code-quality", "conventional-commit", "gitflow", "trivy"),
)


def source(case: str) -> AdoptionSource:
    return AdoptionSource(LocalView(FIXTURES / case / "repo", "main"), case, CATALOG)


def run(case: str):
    answer = (FIXTURES / case / "answer.json").read_text(encoding="utf-8")
    provider = FakeProvider(answers=[answer, answer])
    outcome = AIRunner().run(AdoptionTask(), source(case), provider)

    return outcome, provider


def test_the_cases_cover_every_ci_off_the_standard_path():
    assert CASES == ["bitbucket", "github", "gitlab", "jenkins"]


@pytest.mark.parametrize("case", CASES)
def test_the_check_keeps_what_the_platform_accepts(case: str):
    outcome, _ = run(case)
    expected = json.loads(
        (FIXTURES / case / "expected.json").read_text(encoding="utf-8")
    )

    assert outcome.value.model_dump(mode="json") == expected["value"]
    assert [d.as_dict() for d in outcome.dropped] == expected["dropped"]


@pytest.mark.parametrize("case", CASES)
def test_only_the_ci_files_manifests_and_listing_are_sent(case: str):
    _, provider = run(case)
    sent = {i.ref: i for i in provider.requests[0].inputs}

    assert "catalog" in sent and "listing" in sent
    assert not any(ref.startswith("src/") for ref in sent)
    assert json.loads(sent["catalog"].content)["platform_check"][-1] == "none"


def test_every_workflow_is_read():
    refs = [i.ref for i in AdoptionTask().collect(source("github"))]

    assert (
        ".github/workflows/ci.yml" in refs and ".github/workflows/publish.yml" in refs
    )


def test_a_secret_in_a_ci_file_is_masked_before_it_is_sent():
    _, provider = run("gitlab")
    ci = next(i for i in provider.requests[0].inputs if i.ref == ".gitlab-ci.yml")

    assert "fake-publish-token-0000" not in ci.content
    assert "NPM_TOKEN" in ci.content


def test_a_refused_part_is_fed_back_once():
    _, provider = run("jenkins")

    assert len(provider.requests) == 2
    assert (
        "deploy_targets[1]: unknown deploy target kind 'kubernetes'"
        in provider.requests[1].feedback
    )


def test_the_prompt_is_versioned_with_the_task():
    task = AdoptionTask()

    assert task.prompt_version == "v1"
    assert task.system_prompt() == prompt_text("adoption", "v1")
    assert "Cite only refs you were given" in task.system_prompt()
