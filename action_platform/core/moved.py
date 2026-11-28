"""Old import paths kept for one minor version after a module moves: the old name is the new module itself, and importing it by the old name warns."""

from __future__ import annotations

import sys
import warnings
from importlib import import_module


def moved(old: str, new: str, alias: bool = True) -> None:
    """Make `old` the module `new`, warning whoever imported `old`. A package passes `alias=False` and keeps a shim per module, so its submodules never load twice."""
    warnings.warn(
        f"{old} moved to {new}; the old path goes away in the next minor release",
        DeprecationWarning,
        stacklevel=3,
    )

    if alias:
        sys.modules[old] = import_module(new)
