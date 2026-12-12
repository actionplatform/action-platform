"""The address a request came from, as the rate limits, the audit log and the runtime token networks see it."""

import ipaddress

from fastapi import Request

from action_platform.runtime.settings import settings


def _trusted(peer: str) -> bool:
    try:
        address = ipaddress.ip_address(peer)
    except ValueError:
        return False

    for cidr in settings.api.trusted_proxies.split(","):
        cidr = cidr.strip()

        if not cidr:
            continue

        try:
            if address in ipaddress.ip_network(cidr, strict=False):
                return True
        except ValueError:
            continue

    return False


def client_ip(request: Request) -> str:
    """The peer's address — or, when the peer is one of the trusted proxies, the address that proxy appended to X-Forwarded-For; what the client itself put in the header never counts."""
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "")

    if forwarded and _trusted(peer):
        return forwarded.rsplit(",", 1)[-1].strip() or peer

    return peer
