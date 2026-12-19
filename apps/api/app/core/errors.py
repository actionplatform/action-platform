"""What a service refuses, said in the domain's terms — the API boundary turns each into a status code; the worker and the tests see plain exceptions."""

from action_platform.core.exception import ActionPlatformError


class ServiceError(ActionPlatformError):
    """A refusal a caller can act on; `status` is what the API answers with, `code` a machine-readable name when a client should branch on it, `next_step` the call that moves past it."""

    status = 400
    code: str | None = None
    next_step: str | None = None
    hint: str | None = None
    retryable: bool | None = None


class Invalid(ServiceError):
    status = 400


class Unprocessable(ServiceError):
    status = 422


class Forbidden(ServiceError):
    status = 403


class PasswordChangeRequired(Forbidden):
    """The account still has the password someone else chose: only the password change and sign-out answer until it is replaced."""

    code = "password_change_required"

    def __init__(self) -> None:
        super().__init__("change the password chosen for this account before going on")


class NotFound(ServiceError):
    status = 404


class Conflict(ServiceError):
    status = 409


class ReadinessPending(Conflict):
    """A deploy to a scope of criticality medium or above whose release has no passing readiness check there yet."""

    code = "readiness_pending"


class Frozen(Conflict):
    """A deploy to a scope a freeze window holds now."""

    code = "frozen"


class AlreadyReleased(Conflict):
    """A release of a commit that already carries a version tag of the same series."""

    code = "already_released"

    def __init__(self, branch: str, tag: str, next_step: str) -> None:
        super().__init__(
            f"{branch} is already released at this commit as {tag}: nothing new to release. Next: {next_step}"
        )
        self.next_step = next_step


class Gone(ServiceError):
    status = 410


class NeedsInstall(ServiceError):
    """A repository without platform.toml: call again with an install spec."""

    status = 422
    code = "needs_install"


class Upstream(ServiceError):
    """The code host or another remote system failed."""

    status = 502


class Refused(ServiceError):
    """A refusal with the status chosen at the point of refusal — what the /api/v1 gate says before a route runs."""

    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


class CloneTimeout(ServiceError):
    """A repository the platform could not clone in time."""

    status = 504
    code = "clone_timeout"
    retryable = True
    hint = "the repository is too large or the code host is slow; retry later, or register a smaller repository"


class CloneFailed(ServiceError):
    """A clone that failed for a reason the platform did not expect."""

    status = 502
    code = "clone_failed"
    retryable = True
    hint = "retry; if it keeps failing, report it with the repository url"


class InstallFailed(ServiceError):
    """Installing the platform on a repository failed for a reason the platform did not expect."""

    status = 502
    code = "install_failed"
    retryable = True
    hint = "retry; if it keeps failing, report it with the repository url"
