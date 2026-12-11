"""Feedback about Action Platform itself: a bug or a gap in the platform an agent hit while using it, filed as an issue on the platform's repository."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import Field

from action_platform.core.operations import operation
from action_platform.mcp import schemas
from action_platform.mcp.annotations import REACHES_OUT, tool
from action_platform.remote.client import Remote


def register(mcp: Any, remote: Remote) -> None:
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
    ) -> schemas.FeedbackSent:
        """Report feedback about Action Platform itself, to the people who build it: a bug in the platform, a platform tool that fails unexpectedly or refuses without a reason you can act on, a workaround the platform forces, a platform flow longer than it should be, or a capability it lacks. It becomes an issue on the platform's repository. Never use it for problems in the user's own project, code or apps, or for anything the platform did correctly. Describe the platform's behaviour only: no tokens, secrets, names of people, organizations, projects or apps, repository URLs or customer data; secrets and emails found are removed before it is filed. The same report sent twice answers the first issue (`duplicate`). A server that does not file feedback refuses, and a caller is limited to a few reports an hour."""
        return remote.feedback_send(
            {
                "kind": kind,
                "title": title,
                "what_happened": what_happened,
                "expected": expected,
                "tool": tool_name,
                "steps": steps,
            }
        )
