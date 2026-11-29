"""A brief answered the way the caller asks: text/markdown, or `{markdown}` when it accepts JSON."""

from fastapi import Request, Response
from pydantic import BaseModel


def brief_answer(request: Request, markdown: str, view: type[BaseModel]):
    if "application/json" in request.headers.get("accept", ""):
        return view(markdown=markdown)

    return Response(markdown, media_type="text/markdown; charset=utf-8")
