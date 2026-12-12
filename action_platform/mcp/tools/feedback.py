"""Feedback about Action Platform itself, filed from this machine as the user, with no platform server and no platform account."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.feedback import Feedback, Report, send
from action_platform.core.operations import operation
from action_platform.mcp.annotations import REACHES_OUT, tool


def register(mcp: Any) -> None:
    @tool(mcp, operation("feedback", "send"), annotations=REACHES_OUT)
    def feedback_send(
        kind: Annotated[
            Literal["bug", "friction", "idea"],
            Field(
                description="bug: a platform tool failed or answered wrongly. friction: it worked but the platform flow was confusing, slow or took too many calls. idea: a platform tool or option that is missing"
            ),
        ],
        title: Annotated[
            str, Field(description="One line naming the problem, 5 to 120 characters")
        ],
        what_happened: Annotated[
            str,
            Field(
                description="What the tool or flow did, with the answer or error it gave, quoted"
            ),
        ],
        expected: Annotated[
            str, Field(description="What should have happened instead")
        ] = "",
        tool_name: Annotated[
            str,
            Field(description="The tool involved, such as releases_create"),
        ] = "",
        steps: Annotated[
            str,
            Field(description="The calls that lead to it, in order, to reproduce it"),
        ] = "",
    ) -> Feedback:
        """Report feedback about Action Platform itself, to the people who build it: a bug in the platform, a platform tool that fails unexpectedly or refuses without a reason you can act on, a workaround the platform forces, a platform flow longer than it should be, or a capability it lacks. It is filed from this machine as the user, with the GitHub CLI when it is signed in, else with the GitHub token in the environment; with neither it answers `filed: false` and a `url` that opens the report ready to submit: hand that link to the user. Never use it for problems in the user's own project, code or apps, or for anything the platform did correctly. Describe the platform's behaviour only: no tokens, secrets, names of people, organizations, projects or apps, repository URLs or customer data; secrets and emails found are removed before anything leaves the machine. A report already open answers that issue (`duplicate`), and this machine sends only a few reports an hour."""
        return send(Report(kind, title, what_happened, expected, tool_name, steps))
