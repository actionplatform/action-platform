from pydantic import BaseModel


class BriefView(BaseModel):
    markdown: str
