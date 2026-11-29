"""AI on the hosted platform: each organization's opt-in, the provider its calls go to, the registered tasks and the job that runs one."""

from app.services.ai.factory import ProviderFactory
from app.services.ai.run import JOB_KIND, AiTasks, payload_of
from app.services.ai.settings import (
    CI,
    SANDBOX,
    AiSettingsService,
    effective_model,
    mode_of,
)
from app.services.ai.tasks import (
    AiSource,
    TaskSpec,
    register_task,
    task_names,
    task_spec,
    unregister_task,
)

__all__ = [
    "CI",
    "JOB_KIND",
    "SANDBOX",
    "AiSettingsService",
    "AiSource",
    "AiTasks",
    "ProviderFactory",
    "TaskSpec",
    "effective_model",
    "mode_of",
    "payload_of",
    "register_task",
    "task_names",
    "task_spec",
    "unregister_task",
]
