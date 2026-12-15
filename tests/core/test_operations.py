"""The operation catalog: every public operation is `<resource> <verb>` and `<resource>_<verb>`, declared once."""

from __future__ import annotations

import re

import pytest

from action_platform.core.operations import (
    NESTED,
    OPERATIONS,
    READS,
    RESOURCES,
    SPEC,
    WRITES,
    Status,
    declare,
    of_resource,
    operation,
    resource_of,
    shown,
    status_of,
)

NAME = re.compile(r"^[a-z]+$")
RESOURCE = re.compile(r"^[a-z]+(_[a-z]+)*$")


SAMPLE = {"services": {"secrets": {"create": WRITES, "list": READS}}}


def test_every_operation_is_its_path_and_verb():
    for tool, op in OPERATIONS.items():
        assert tool == "_".join((*op.path, op.verb)) == op.tool
        assert op.command == " ".join((*op.path, op.verb))
        assert RESOURCE.match(op.resource)
        assert NAME.match(op.verb)


def test_every_declared_verb_is_an_operation():
    declared = {("", r, v) for r, verbs in SPEC.items() for v in verbs}
    declared |= {
        (p, r, v)
        for p, resources in NESTED.items()
        for r, verbs in resources.items()
        for v in verbs
    }

    assert declared == {(op.parent, op.resource, op.verb) for op in OPERATIONS.values()}


def test_a_nested_resource_joins_its_path():
    ops = declare({}, SAMPLE, {}, {})
    create = ops["services_secrets_create"]

    assert create.command == "services secrets create"
    assert create.tool == "services_secrets_create"
    assert create.key == "services_secrets"
    assert create.mutating
    assert not ops["services_secrets_list"].mutating


def test_a_nested_resource_keeps_its_old_names():
    ops = declare(
        {},
        SAMPLE,
        {"services_secrets_list": ("secrets list",)},
        {"services_secrets_list": ("secrets_list",)},
    )

    assert ops["services_secrets_list"].legacy_cli == ("secrets list",)
    assert ops["services_secrets_list"].legacy_mcp == ("secrets_list",)
    assert ops["services_secrets_create"].legacy_mcp == ()


def test_a_flat_and_a_nested_spec_declare_together():
    ops = declare({"scopes": {"list": READS}}, SAMPLE, {}, {})

    assert set(ops) == {
        "scopes_list",
        "services_secrets_create",
        "services_secrets_list",
    }
    assert ops["scopes_list"].command == "scopes list"
    assert ops["scopes_list"].path == ("scopes",)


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


@pytest.mark.parametrize("field", ["legacy_mcp", "legacy_cli"])
def test_an_old_name_belongs_to_one_operation(field):
    seen: dict[str, str] = {}

    for op in OPERATIONS.values():
        for name in getattr(op, field):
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


def test_a_name_belongs_to_the_longest_resource_that_starts_it():
    assert resource_of("pull_requests_merge") == "pull_requests"
    assert resource_of("apps_diagnose") == "apps"
    assert resource_of("whoami") is None
    assert resource_of("security_fix_prompt") == "security"


def test_the_resource_map_is_declared():
    assert {
        "organizations",
        "projects",
        "teams",
        "members",
        "apps",
        "branches",
        "pull_requests",
        "access",
        "security",
        "templates",
    } <= set(RESOURCES)


def test_every_old_name_resolves_to_an_existing_operation():
    for tool, op in OPERATIONS.items():
        for old in op.legacy_mcp:
            assert old != tool
            assert OPERATIONS[tool] is op


def test_the_old_names_of_the_resource_map():
    assert operation("branches", "start").legacy_mcp == ("start_branch",)
    assert operation("pull_requests", "merge").legacy_mcp == ("merge_pull_request",)
    assert operation("apps", "list").legacy_mcp == ("list_apps",)
    assert operation("organizations", "whoami").legacy_mcp == ("whoami",)
    assert operation("security", "branches").legacy_mcp == (
        "branch_protection",
        "github_branch_protection",
    )
    assert operation("apps", "cloud").legacy_mcp == ("set_cloud", "cloud_set")
    assert operation("access", "audit").legacy_mcp == ()


def test_the_internal_tools_have_no_resource_name():
    for old in ("job_status", "job_logs", "test_connection", "connection_fix_prompt"):
        assert old not in {n for op in OPERATIONS.values() for n in op.legacy_mcp}


def test_the_secrets_of_an_app_are_a_service():
    create = operation("secrets", "create", "services")

    assert create.command == "services secrets create"
    assert create.tool == "services_secrets_create"
    assert create.mutating
    assert not operation("secrets", "get", "services").mutating
    assert resource_of("services_secrets_create") == "services_secrets"
    assert resource_of("secrets_tokens") == "secrets"
    assert resource_of("services_secrets_tokens_list") == "services_secrets_tokens"
    assert {op.verb for op in of_resource("services_secrets")} == {
        "list",
        "get",
        "create",
        "update",
        "delete",
        "retry",
        "log",
    }


def test_the_secrets_of_an_app_keep_their_old_names():
    assert operation("secrets", "create", "services").legacy_mcp == ("secrets_set",)
    assert operation("secrets", "create", "services").legacy_cli == ("secrets set",)
    assert operation("secrets", "list", "services").legacy_mcp == ("secrets_list",)
    assert operation("secrets", "update", "services").legacy_mcp == ()
    assert set(SPEC["secrets"]) == {"connections"}


def test_runtime_tokens_are_a_resource_of_the_secrets_service():
    ops = {op.verb: op for op in of_resource("services_secrets_tokens")}

    assert set(ops) == {"list", "create", "delete"}
    assert ops["create"].command == "services secrets tokens create"
    assert ops["create"].tool == "services_secrets_tokens_create"
    assert ops["create"].path == ("services", "secrets", "tokens")
    assert operation("tokens", "list", "services secrets") is ops["list"]
    assert not ops["list"].mutating
    assert ops["delete"].mutating


def test_the_organization_policy_is_a_nested_resource_of_secrets():
    get = operation("policy", "get", "secrets")
    update = operation("policy", "update", "secrets")

    assert get.command == "secrets policy get"
    assert update.tool == "secrets_policy_update"
    assert not get.mutating
    assert update.mutating
    assert set(SPEC["secrets"]) == {"connections"}


def test_the_runtime_token_and_policy_names_stay_as_aliases():
    tokens = "services secrets"

    assert operation("tokens", "list", tokens).legacy_cli == ("secrets tokens",)
    assert operation("tokens", "create", tokens).legacy_cli == ("secrets issue",)
    assert operation("tokens", "delete", tokens).legacy_cli == ("secrets revoke",)
    assert operation("policy", "update", "secrets").legacy_cli == ("secrets cap",)
    assert operation("tokens", "list", tokens).legacy_mcp == ("secrets_tokens",)
    assert operation("tokens", "create", tokens).legacy_mcp == ()
    assert operation("tokens", "delete", tokens).legacy_mcp == ("secrets_revoke",)
    assert operation("policy", "get", "secrets").legacy_mcp == ("secrets_policy",)
    assert operation("policy", "update", "secrets").legacy_mcp == ("secrets_cap",)


def test_invitations_are_a_nested_resource_of_members():
    ops = {op.verb: op for op in of_resource("members_invitations")}

    assert set(ops) == {"list", "create", "delete"}
    assert ops["create"].command == "members invitations create"
    assert ops["create"].tool == "members_invitations_create"
    assert not ops["list"].mutating
    assert ops["delete"].mutating
    assert resource_of("members_invitations_list") == "members_invitations"
    assert resource_of("members_role") == "members"


def test_team_members_are_a_nested_resource_of_teams():
    ops = {op.verb: op for op in of_resource("teams_members")}

    assert set(ops) == {"add", "update", "remove"}
    assert ops["update"].command == "teams members update"
    assert all(op.mutating for op in ops.values())
    assert {op.verb for op in of_resource("teams")} == {
        "list",
        "create",
        "update",
        "delete",
    }


def test_invitations_and_team_members_keep_their_old_names():
    assert operation("invitations", "list", "members").legacy_mcp == (
        "members_invitations",
        "list_invitations",
    )
    assert operation("invitations", "create", "members").legacy_mcp == (
        "members_invite",
        "invite_member",
    )
    assert operation("invitations", "delete", "members").legacy_mcp == (
        "members_cancel",
        "cancel_invitation",
    )
    assert operation("members", "add", "teams").legacy_mcp == (
        "teams_add",
        "add_team_member",
    )
    assert operation("members", "update", "teams").legacy_mcp == (
        "teams_role",
        "set_team_member_role",
    )
    assert operation("members", "remove", "teams").legacy_mcp == (
        "teams_remove",
        "remove_team_member",
    )


def test_the_prompt_operations_read_and_keep_their_fix_names():
    for resource, old in (
        ("releases", "readiness_fix_prompt"),
        ("deployments", "deploy_fix_prompt"),
        ("pipelines", "ci_fix_prompt"),
        ("branches", "gitflow_fix_prompt"),
        ("security", "security_fix_prompt"),
    ):
        op = operation(resource, "prompt")

        assert not op.mutating
        assert op.legacy_mcp == (old, f"{resource}_fix")
        assert f"{resource}_fix" not in OPERATIONS


def test_fix_is_only_the_operation_that_changes_code():
    assert operation("pull_requests", "fix").mutating
    assert operation("pull_requests", "fix").legacy_mcp == ("fix_with_ai",)
    assert [op.tool for op in OPERATIONS.values() if op.verb == "fix"] == [
        "pull_requests_fix"
    ]


def test_a_preview_that_only_reads_is_a_read():
    assert not operation("projects", "preview").mutating
    assert not operation("organizations", "preview").mutating
    assert not operation("pull_requests", "propose").mutating


def test_a_plugin_option_is_a_nested_resource_of_plugins():
    update = operation("options", "update", "plugins")

    assert update.command == "plugins options update"
    assert update.tool == "plugins_options_update"
    assert update.mutating
    assert update.legacy_mcp == ()
