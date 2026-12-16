"""The hosted platform's API, one class per resource; `Remote` composes them."""

from action_platform.remote.resources.access import AccessAPI
from action_platform.remote.resources.adoption import AdoptionAPI
from action_platform.remote.resources.agents import AgentSessionsAPI
from action_platform.remote.resources.ai import AiAPI
from action_platform.remote.resources.ai_fix import AiFixAPI
from action_platform.remote.resources.approvals import ApprovalsAPI
from action_platform.remote.resources.apps import AppsAPI
from action_platform.remote.resources.base import Resource
from action_platform.remote.resources.change_runs import ChangeRunsAPI
from action_platform.remote.resources.ci import CiAPI
from action_platform.remote.resources.configuration import ConfigurationAPI
from action_platform.remote.resources.connections import ConnectionsAPI
from action_platform.remote.resources.deploy import DeployAPI
from action_platform.remote.resources.directory import DirectoryAPI
from action_platform.remote.resources.events import EventsAPI
from action_platform.remote.resources.feedback import FeedbackAPI
from action_platform.remote.resources.flow import FlowAPI
from action_platform.remote.resources.freezes import FreezesAPI
from action_platform.remote.resources.github import GithubAPI
from action_platform.remote.resources.hub import HubAPI
from action_platform.remote.resources.insights import InsightsAPI
from action_platform.remote.resources.jobs import JobsAPI
from action_platform.remote.resources.live import LiveAPI
from action_platform.remote.resources.matrix import MatrixAPI
from action_platform.remote.resources.notes import ContextAPI
from action_platform.remote.resources.observe import ObserveAPI
from action_platform.remote.resources.protection import ProtectionAPI
from action_platform.remote.resources.release_notes import ReleaseNotesAPI
from action_platform.remote.resources.secrets import SecretsAPI
from action_platform.remote.resources.security import SecurityAPI

__all__ = [
    "AccessAPI",
    "AdoptionAPI",
    "AgentSessionsAPI",
    "AiAPI",
    "AiFixAPI",
    "ApprovalsAPI",
    "AppsAPI",
    "ChangeRunsAPI",
    "CiAPI",
    "ConnectionsAPI",
    "ContextAPI",
    "ConfigurationAPI",
    "DeployAPI",
    "DirectoryAPI",
    "EventsAPI",
    "FeedbackAPI",
    "FlowAPI",
    "FreezesAPI",
    "GithubAPI",
    "HubAPI",
    "InsightsAPI",
    "JobsAPI",
    "LiveAPI",
    "MatrixAPI",
    "ObserveAPI",
    "ProtectionAPI",
    "ReleaseNotesAPI",
    "Resource",
    "SecretsAPI",
    "SecurityAPI",
]
