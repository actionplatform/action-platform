"""The operation catalog: every public operation is `<resource> <verb>` and `<resource>_<verb>`, declared once."""

from __future__ import annotations

import re

from action_platform.core.operations import (
    OPERATIONS,
    RESOURCES,
    SPEC,
    Status,
    of_resource,
    operation,
    shown,
    status_of,
)

NAME = re.compile(r"^[a-z]+$")


def test_every_operation_is_resource_and_verb():
    for tool, op in OPERATIONS.items():
        assert tool == f"{op.resource}_{op.verb}" == op.tool
        assert op.command == f"{op.resource} {op.verb}"
        assert NAME.match(op.resource)
        assert NAME.match(op.verb)


def test_every_declared_verb_is_an_operation():
    declared = {(r, v) for r, verbs in SPEC.items() for v in verbs}

    assert declared == {(op.resource, op.verb) for op in OPERATIONS.values()}


def test_resources_come_in_the_order_they_are_declared():
    assert tuple(SPEC) == RESOURCES
    assert {"releases", "deployments", "pipelines", "scopes"} <= set(RESOURCES)


def test_reads_do_not_mutate_and_writes_do():
    assert not operation("deployments", "logs").mutating
    assert not operation("scopes", "list").mutating
    assert operation("deployments", "rollback").mutating
    assert operation("pipelines", "cancel").mutating


def test_an_old_name_never_shadows_a_canonical_one():
    canonical = set(OPERATIONS)
    old = {name for op in OPERATIONS.values() for name in op.legacy_mcp}

    assert not canonical & old


def test_an_old_name_belongs_to_one_operation():
    seen: dict[str, str] = {}

    for op in OPERATIONS.values():
        for name in (*op.legacy_mcp, *op.legacy_cli):
            assert name not in seen, f"{name} claimed by {seen[name]} and {op.tool}"
            seen[name] = op.tool


def test_of_resource_lists_its_verbs():
    assert {op.verb for op in of_resource("scopes")} == set(SPEC["scopes"])


def test_status_is_the_one_lifecycle():
    assert [s.value for s in Status] == [
        "queued",
        "running",
        "succeeded",
        "failed",
        "canceled",
        "waiting_approval",
    ]


def test_the_words_of_deployments_and_jobs_map_to_the_lifecycle():
    assert status_of("running") is Status.RUNNING
    assert status_of("rolling_back") is Status.RUNNING
    assert status_of("success") is Status.SUCCEEDED
    assert status_of("done") is Status.SUCCEEDED
    assert status_of("failure") is Status.FAILED
    assert status_of("failed") is Status.FAILED
    assert status_of("cancelled") is Status.CANCELED


def test_a_word_without_a_clear_mapping_is_shown_as_it_is():
    assert status_of("unverified") is None
    assert shown("unverified") == "unverified"
    assert shown("success") == "succeeded"


def test_the_deployments_tools_keep_their_old_names():
    assert operation("deployments", "create").legacy_mcp == ("deploy",)
    assert operation("deployments", "list").legacy_mcp == ("list_deployments",)
    assert operation("deployments", "rollback").legacy_mcp == ("rollback",)
    assert operation("deployments", "record").legacy_mcp == ("record_deployment",)
    assert operation("deployments", "readiness").legacy_mcp == ("readiness",)


def test_the_releases_tools_keep_their_old_names():
    assert operation("releases", "create").legacy_mcp == ("release",)
    assert operation("releases", "list").legacy_mcp == ("app_releases",)
    assert operation("releases", "notes").legacy_mcp == ("release_notes",)
    assert operation("releases", "readiness").legacy_mcp == ("release_readiness",)
    assert operation("releases", "get").legacy_mcp == ()


def test_the_pipelines_tools_keep_their_old_names():
    assert operation("pipelines", "runs").legacy_mcp == ("ci_runs",)
    assert operation("pipelines", "get").legacy_mcp == ("ci_run", "get_ci_run")
    assert operation("pipelines", "logs").legacy_mcp == ("ci_log", "get_ci_run_log")
    assert operation("pipelines", "queue").legacy_mcp == ("ci_queue", "get_ci_queue")
    assert operation("pipelines", "run").legacy_mcp == ("run_ci",)
    assert operation("pipelines", "checks").legacy_mcp == ("get_ci_checks",)
    assert operation("pipelines", "list").legacy_mcp == ()


def test_the_metrics_delivery_tool_keeps_the_insights_name():
    assert operation("metrics", "delivery").legacy_mcp == ("insights",)
