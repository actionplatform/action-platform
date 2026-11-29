"""Deployment strategies: the plans the core owns and the operations a deploy target offers to run them."""

from action_platform.core.rollout.operations import (
    ALREADY_LIVE,
    APPROVAL_SKIPPED,
    FIRST_DEPLOY,
    OPERATIONS,
    STATES,
    OperationContext,
    OperationResult,
    needless,
    serves_alone,
)
from action_platform.core.rollout.strategies import (
    DEFAULT,
    SAFETY_SCHEMA,
    STEP_KINDS,
    STRATEGIES,
    StepSpec,
    Strategy,
    catalog,
    strategy,
    validate_safety,
)
from action_platform.core.rollout.support import (
    Support,
    operations_of,
    plan_for,
    strategy_check,
    support,
    supports_all,
)

__all__ = [
    "ALREADY_LIVE",
    "APPROVAL_SKIPPED",
    "DEFAULT",
    "FIRST_DEPLOY",
    "OPERATIONS",
    "OperationContext",
    "OperationResult",
    "SAFETY_SCHEMA",
    "STATES",
    "STEP_KINDS",
    "STRATEGIES",
    "StepSpec",
    "Strategy",
    "Support",
    "catalog",
    "needless",
    "operations_of",
    "plan_for",
    "serves_alone",
    "strategy",
    "strategy_check",
    "support",
    "supports_all",
    "validate_safety",
]
