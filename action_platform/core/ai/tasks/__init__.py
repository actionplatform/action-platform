"""The AI tasks the library ships, each a subclass of AITask with its prompt under prompts/<name>/."""

from action_platform.core.ai.tasks.adoption import (
    AdoptionCatalog,
    AdoptionProposal,
    AdoptionSource,
    AdoptionTask,
)

__all__ = ["AdoptionCatalog", "AdoptionProposal", "AdoptionSource", "AdoptionTask"]
