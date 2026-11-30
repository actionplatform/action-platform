"""Accounts, browser sessions, organizations, the device flow and scoped API tokens, on one database session."""

from app.services.auth.base import (
    ADMIN_TOKEN_TTL,
    AUDIENCE,
    DEVICE_INTERVAL,
    DEVICE_TTL,
    ISSUER,
    PASSWORD_MIN,
    SESSION_REFRESH_AFTER,
    SESSION_TTL,
    TOKEN_TTL,
    Identity,
    new_id,
    now,
)
from app.services.auth.google import GoogleAccounts
from app.services.auth.operators import Operators
from app.services.auth.recovery import Recovery


class AuthService(Recovery, Operators, GoogleAccounts):
    pass


__all__ = [
    "ADMIN_TOKEN_TTL",
    "AUDIENCE",
    "DEVICE_INTERVAL",
    "DEVICE_TTL",
    "ISSUER",
    "PASSWORD_MIN",
    "SESSION_REFRESH_AFTER",
    "SESSION_TTL",
    "TOKEN_TTL",
    "AuthService",
    "Identity",
    "new_id",
    "now",
]
