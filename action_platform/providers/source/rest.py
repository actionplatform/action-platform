"""The JSON-over-HTTPS helper of the REST providers, kept at this path: the same module as `action_platform.core.rest`."""

import sys

from action_platform.core import rest

sys.modules[__name__] = rest
