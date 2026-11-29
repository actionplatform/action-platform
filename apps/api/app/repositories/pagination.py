"""A statement's rows as one `Page`: the database counts them and returns only the slice asked for."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session as DbSession

from app.schemas.common import Page, page_bounds


def count(db: DbSession, stmt: Select[Any]) -> int:
    return (
        db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    )


def rows(db: DbSession, stmt: Select[Any]) -> list[Any]:
    """The statement's entities, or tuples of them when it selects several."""
    result = db.execute(stmt)

    if len(stmt.column_descriptions) == 1:
        return list(result.scalars())

    return [tuple(row) for row in result]


def paginate(db: DbSession, stmt: Select[Any], page: int | None, per: int) -> Page[Any]:
    """Page `page` of `stmt`'s rows, `per` to a page; every row on one page when `page` is None."""
    if page is None:
        everything = rows(db, stmt)

        return Page(
            items=everything, total=len(everything), page=1, per=len(everything)
        )

    page, per, offset = page_bounds(page, per)

    return Page(
        items=rows(db, stmt.offset(offset).limit(per)),
        total=count(db, stmt),
        page=page,
        per=per,
    )
