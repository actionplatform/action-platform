"""The connection fix prompt: a plugin connection's last check as one Markdown brief that says what the check saw and how to make it pass."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlsplit

from action_platform.abc import Plugin
from action_platform.core.ai.masking import MASK, redact
from action_platform.plugins import registry
from app.core.errors import NotFound
from app.services.briefs import Brief, compact, day, fence
from app.services.integrations.plugins.checks import checkable

AWS = "aws-lambda"
SECRET = re.compile(r"(?i)key|token|secret|password|credential|private")
PLACEHOLDER = re.compile(r"\{([a-z_]+)\}")
LABELS = {
    "connected": "Connected",
    "unauthorized": "Not authorized for this organization",
    "error": "Error",
    "not_configured": "Not configured",
    None: "Not tested yet",
}
FACTS = {
    "role": "Deploy role",
    "subject": "Token subject (`sub`)",
    "prefix": "Prefix tag",
    "arn": "Identity that answered",
    "url": "URL",
    "warning": "Warning",
    "version": "Version",
    "projects": "Projects",
}


HIDDEN = 4


def hidden(text: str, secrets: list[str]) -> str:
    for secret in sorted(secrets, key=len, reverse=True):
        if len(secret) >= HIDDEN:
            text = text.replace(secret, MASK)

    return redact(text)


def masked(check: dict[str, Any], secrets: list[str]) -> dict[str, Any]:
    return {
        **check,
        "detail": hidden(str(check.get("detail") or ""), secrets),
        "facts": {
            str(k): MASK if SECRET.search(str(k)) else hidden(str(v), secrets)
            for k, v in (check.get("facts") or {}).items()
        },
    }


def filled(template: str, values: dict[str, str]) -> str:
    missing = False

    def put(m: re.Match) -> str:
        nonlocal missing
        value = values.get(m.group(1), "").strip().rstrip("/")

        if not value:
            missing = True

        return value

    text = PLACEHOLDER.sub(put, template)

    return "" if missing else text


def block(text: str, lang: str) -> str:
    return "\n".join(
        "   " + line for part in fence(text, lang) for line in part.splitlines()
    )


def trust_condition(organization: str, host: str) -> str:
    return json.dumps(
        {
            f"{host}:sub": f"org:{organization}:*",
            "aws:RequestTag/action-platform:prefix": f"ap-{organization}-*",
        },
        indent=2,
    )


def plugin_of(slug: str) -> Plugin:
    for row in registry.installed().enabled():
        if row.slug == slug and checkable(row.plugin):
            return row.plugin

    raise NotFound(f"no plugin {slug!r} with a connection check in this image")


class ConnectionFixPrompt:
    def __init__(self, organization: str, issuer_url: str) -> None:
        self.organization = organization
        self.issuer = issuer_url.rstrip("/")
        self.host = urlsplit(self.issuer).netloc or "<issuer host>"
        self.tools: set[str] = set()

    def build(
        self, plugin: Plugin, check: dict[str, Any], secrets: list[str] | None = None
    ) -> str:
        name = plugin.title
        status = check.get("status")
        hide = list(secrets or [])
        detail = hidden(str(check.get("detail") or ""), hide).strip()
        facts = {
            str(k): MASK
            if SECRET.search(str(k))
            else compact(hidden(str(v), hide), 400)
            for k, v in (check.get("facts") or {}).items()
        }
        values = {
            "issuer": self.issuer,
            "organization": self.organization,
            **{k: v for k, v in facts.items() if v != MASK},
        }
        brief = Brief(f"Fix the {name} connection of {self.organization}")
        self.tools = brief.tools

        brief.goal(
            f"Make the organization's {name} connection pass its check: {brief.tool('test_connection')} with `plugin={plugin.slug}` must answer `connected`, as the plugin's card under Connect in the web app reads after **Test**.",
            "",
            "Nothing in a repository changes: the fix is in the service's own console and in the plugin's options on the platform.",
        )
        brief.context(
            f"- Organization: `{self.organization}`",
            f"- Plugin: {name} (`{plugin.slug}`)",
            f"- Status of the last check: **{LABELS.get(status, str(status))}** (`{status or 'never checked'}`)",
            f"- Checked: {day(check.get('checked_at'))}",
        )

        if detail:
            brief.facts("What the check answered", fence(compact(detail, 1200)))

        brief.facts(
            "What the check reported",
            [f"- {FACTS.get(k, f'`{k}`')}: `{v}`" for k, v in facts.items()],
        )
        brief.facts("Options of the connection", self._options(plugin, values))
        brief.section("How to fix it", self._steps(plugin, status, facts, values))
        brief.platform(
            [
                (
                    "organizations_whoami",
                    "confirm the organization and that your role can manage it (org.manage), which saving options and running the check need",
                ),
                (
                    "test_connection",
                    f"`plugin={plugin.slug}`: run the check after each fix; it answers status, detail and facts, as Test on the card does",
                ),
                (
                    "releases_readiness",
                    f"once the card reads Connected, check that a release of an app deploying through {name} can reach its scope",
                ),
            ]
        )
        brief.section(
            "Rules you must follow",
            [
                "- Never paste a secret, API key, token or credential into this chat, a commit, an issue or a log; type it only into the plugin's Configure form.",
                "- Change only what the check points at; do not touch other connections or plugins.",
                "- Do not deploy to test the connection: `test_connection` asks the service directly.",
            ],
        )
        brief.verification(
            f"- `test_connection` with `plugin={plugin.slug}` answers `connected`, and the {name} card reads Connected with no error under it.",
            f"- If it still fails, read the new answer and ask {brief.tool('connection_fix_prompt')} again: it follows the latest check.",
        )
        brief.checklist(
            "The cause in the check's answer is fixed at the service",
            "The plugin's options are saved through Configure",
            "`test_connection` answers connected",
            "No secret was written anywhere but the Configure form",
        )

        return brief.markdown()

    def _options(self, plugin: Plugin, values: dict[str, str]) -> list[str]:
        lines = []

        for o in plugin.options:
            need = "required" if o.required else "optional"
            kept = (
                "secret, stored sealed; it is never shown, type a new value to replace it"
                if o.kind == "secret"
                else o.kind
            )
            line = f"- {o.label} (`{o.key}`, {need}, {kept})"

            if o.help:
                line += f": {o.help}"

            url = filled(o.action_url, values) if o.action_url else ""

            if o.action_label:
                line += f" The form's **{o.action_label}** button opens " + (
                    f"<{url}>." if url else "the place to get it."
                )

            lines.append(line)

        return lines

    def _steps(
        self,
        plugin: Plugin,
        status: str | None,
        facts: dict[str, str],
        values: dict[str, str],
    ) -> list[str]:
        name = plugin.title
        steps: list[str] = []

        if status in (None, "not_configured"):
            required = ", ".join(o.label for o in plugin.options if o.required)
            steps.append(
                f"Open the {name} card under Connect, press **Configure** and fill {required or 'its options'}; save."
            )
        elif status == "unauthorized" and plugin.slug == AWS:
            steps += self._aws(plugin, facts, values)
        elif status == "unauthorized":
            secrets = [o for o in plugin.options if o.kind == "secret" and o.required]
            what = ", ".join(o.label for o in secrets) or "the credential"
            steps.append(
                f"The service refused the saved {what}. Create a new one in the service for this organization's account with the access the plugin needs."
            )

            for o in secrets:
                url = filled(o.action_url, values) if o.action_url else ""

                if url:
                    steps.append(f"{o.label}: {o.help or 'create it'} Open <{url}>.")
                elif o.help:
                    steps.append(f"{o.label}: {o.help}")

            steps.append(
                f"Press **Configure** on the {name} card and type the new {what}; save."
            )
        else:
            if facts.get("url"):
                steps.append(
                    f"Check that `{facts['url']}` answers from the internet over https: the platform asks it from its own servers."
                )

            if facts.get("warning"):
                steps.append(f"Fix the warning: {facts['warning']}.")

            steps.append(
                "Fix the cause the check answered above; when it names a missing or wrong option, correct it with **Configure** on the card and save."
            )

        steps.append(
            f"Run `test_connection` with `plugin={plugin.slug}`, or press **Test** on the {name} card. Saving the options also queues a check; both answer at once."
        )

        return [f"{n}. {step}" for n, step in enumerate(steps, 1)]

    def _aws(
        self, plugin: Plugin, facts: dict[str, str], values: dict[str, str]
    ) -> list[str]:
        steps = []
        names = {"role": "role", "subject": "subject", "prefix": "prefix tag"}
        seen = [f"{names[k]} `{facts[k]}`" for k in names if facts.get(k)]

        if seen:
            steps.append(
                "AWS refused the platform's identity token for "
                + ", ".join(seen)
                + ": the role's trust policy does not allow this organization."
            )

        steps.append(
            "In the deploy role's trust policy, in its `sts:AssumeRoleWithWebIdentity` and `sts:TagSession` statements, add these values to the `StringLike` conditions:\n\n"
            + block(trust_condition(self.organization, self.host), "json")
        )

        for o in plugin.options:
            command = filled(o.action_copy, values) if o.action_copy else ""
            url = filled(o.action_url, values) if o.action_url else ""

            if command:
                where = f" in <{url}>" if url else ""
                steps.append(
                    f"Or deploy the connect stack again for `{self.organization}`{where}: paste this and press Enter, then put the account ID it prints in {o.label} with **Configure**:\n\n"
                    + block(command, "sh")
                )

        return steps
