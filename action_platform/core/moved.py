"""Old import paths kept for one minor version after a module moves: the old name is the new module itself, and importing it by the old name warns."""

from __future__ import annotations

import sys
import warnings
from importlib import import_module


def moved(old: str, new: str) -> None:
    """Make `old` the module `new`, warning whoever imported `old`."""
    warnings.warn(
        f"{old} moved to {new}; the old path goes away in the next minor release",
        DeprecationWarning,
        stacklevel=3,
    )
    sys.modules[old] = import_module(new)
