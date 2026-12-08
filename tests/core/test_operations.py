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
