"""Importing an organization from a code host: what the host shows, what to pick, what was queued."""

from pydantic import BaseModel


class ProjectPick(BaseModel):
    number: int | str
    project_id: str | None = None


class ImportRequest(BaseModel):
    host_id: str
    organization: str
    repositories: list[str] = []
    projects: list[ProjectPick] = []
    teams: list[str] = []
    people: list[str] = []
    role: str = "developer"
    roles: dict[str, str] = {}
    people_roles: dict[str, str] = {}
    project_id: str | None = None


class ImportQueued(BaseModel):
    job: str
    poll: str


class ImportOrganization(BaseModel):
    login: str
    name: str
    kind: str
    avatar: str | None = None


class ImportOrganizations(BaseModel):
    organizations: list[ImportOrganization]
    install_url: str | None = None


class ImportRepository(BaseModel):
    full_name: str
    name: str
    description: str | None = None
    private: bool
    archived: bool
    fork: bool
    language: str | None = None
    default_branch: str
    url: str
    pushed_at: str | None = None
    imported_as: str | None = None


class ImportProject(BaseModel):
    number: int | str
    title: str
    description: str | None = None
    closed: bool
    url: str | None = None
    repositories: list[str]
    exists: bool


class ImportTeam(BaseModel):
    slug: str
    name: str
    description: str | None = None
    members: list[str]
    repositories: list[str]
    exists: bool


class ImportPerson(BaseModel):
    login: str
    name: str
    email: str | None = None
    avatar: str | None = None
    role: str = "member"
    status: str


class ImportPreview(BaseModel):
    organization: str
    host_kind: str = "github"
    repositories: list[ImportRepository]
    projects: list[ImportProject] = []
    teams: list[ImportTeam]
    people: list[ImportPerson]
    problems: list[str] = []
    limits: list[str] = []
