"""AI on the hosted platform: each organization's opt-in, the provider its calls go to, the registered tasks and the job that runs one."""

from app.services.ai.factory import ProviderFactory
from app.services.ai.run import JOB_KIND, AiTasks, payload_of
from app.services.ai.settings import AiSettingsService, effective_model
from app.services.ai.tasks import (
    AiSource,
    TaskSpec,
    register_task,
    task_names,
    task_spec,
    unregister_task,
)

__all__ = [
    "JOB_KIND",
    "AiSettingsService",
    "AiSource",
    "AiTasks",
    "ProviderFactory",
    "TaskSpec",
    "effective_model",
    "payload_of",
    "register_task",
    "task_names",
    "task_spec",
    "unregister_task",
]
