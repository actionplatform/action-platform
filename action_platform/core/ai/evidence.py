"""Grounding: every item of an answer cites the inputs it came from; a citation of nothing sent is removed, an item left citing nothing is dropped."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Generic, TypeVar

from action_platform.abc.ai import AIInput
from action_platform.core.ai.task import Dropped

Item = TypeVar("Item")


@dataclass(frozen=True)
class Grounded(Generic[Item]):
    kept: list[Item]
    dropped: list[Dropped]


def refs_of(inputs: Iterable[AIInput]) -> set[str]:
    return {i.ref for i in inputs}


def ground(
    items: Sequence[Item],
    refs: set[str],
    cites: Callable[[Item], list[str]],
    recite: Callable[[Item, list[str]], Item],
    where: str,
) -> Grounded[Item]:
    """The items of `items` (at `where[i]`) that cite at least one of `refs`, each keeping only the citations that exist."""
    kept: list[Item] = []
    dropped: list[Dropped] = []

    for index, item in enumerate(items):
        cited = list(dict.fromkeys(cites(item)))
        known = [ref for ref in cited if ref in refs]

        if not known:
            reason = (
                f"cites nothing that was sent: {', '.join(cited)}"
                if cited
                else "cites no input"
            )
            dropped.append(Dropped(f"{where}[{index}]", reason))
            continue

        kept.append(item if known == cited else recite(item, known))

    return Grounded(kept, dropped)


__all__ = ["Grounded", "ground", "refs_of"]
