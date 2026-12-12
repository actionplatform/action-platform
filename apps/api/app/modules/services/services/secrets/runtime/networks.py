"""The networks a runtime token may be read from: written as CIDRs, kept comma-separated, checked against the client address."""

from __future__ import annotations

import ipaddress

from app.core.errors import Unprocessable

SEPARATOR = ","


def normalized(cidrs: list[str]) -> str:
    """`cidrs` in canonical form, deduplicated, kept as one string; an entry that is no network is refused."""
    networks: list[str] = []

    for cidr in cidrs:
        try:
            network = str(ipaddress.ip_network(cidr.strip(), strict=False))
        except ValueError:
            raise Unprocessable(
                f"{cidr!r} is not an IP address or CIDR network"
            ) from None

        if network not in networks:
            networks.append(network)

    return SEPARATOR.join(networks)


def listed(stored: str) -> list[str]:
    return [cidr for cidr in stored.split(SEPARATOR) if cidr]


def admits(stored: str, address: str) -> bool:
    """Whether `address` falls in one of the stored networks; no network admits every address, an unparsable address none."""
    networks = listed(stored)

    if not networks:
        return True

    try:
        client = ipaddress.ip_address(address)
    except ValueError:
        return False

    return any(client in ipaddress.ip_network(cidr) for cidr in networks)
