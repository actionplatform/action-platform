"""Where an authenticated request may go: the approved origin keeps the credential headers, a redirect anywhere else loses them, a pagination link anywhere else is refused, and — on the hosted platform — no request reaches a private or internal address the operator did not allow."""

from __future__ import annotations

import contextlib
import http.client
import ipaddress
import socket
import ssl
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from action_platform.core.exception import ProviderError
from action_platform.core.security.origin import Origin, OriginError

Network = ipaddress.IPv4Network | ipaddress.IPv6Network
Address = ipaddress.IPv4Address | ipaddress.IPv6Address

SAFE_HEADERS = frozenset({"accept", "user-agent"})


class DestinationError(ProviderError):
    pass


@dataclass(frozen=True)
class NetworkPolicy:
    """Which non-public addresses a request may reach. `enforce` False (the CLI, the MCP server) leaves the network alone; the hosted API and its workers enforce it from `AP_ALLOW_PRIVATE_NETWORKS`."""

    enforce: bool = False
    private: bool = False
    networks: tuple[Network, ...] = ()
    hosts: tuple[str, ...] = ()

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> NetworkPolicy:
        """`AP_ALLOW_PRIVATE_NETWORKS=1` admits private, loopback and unique-local ranges (never link-local, where cloud metadata lives); a comma-separated list of CIDR ranges and host names admits exactly those."""
        raw = env.get("AP_ALLOW_PRIVATE_NETWORKS", "").strip()

        if raw == "1":
            return cls(enforce=True, private=True)

        networks: list[Network] = []
        hosts: list[str] = []

        for item in (i.strip() for i in raw.split(",")):
            if not item:
                continue

            try:
                networks.append(ipaddress.ip_network(item, strict=False))
            except ValueError:
                hosts.append(item.lower().rstrip("."))

        return cls(enforce=True, networks=tuple(networks), hosts=tuple(hosts))

    def admits(self, address: Address) -> bool:
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
            address = address.ipv4_mapped

        if any(address in n for n in self.networks):
            return True

        if address.is_link_local or address.is_multicast or address.is_unspecified:
            return False

        if address.is_global:
            return True

        return self.private and (address.is_private or address.is_loopback)

    def check(self, url: str) -> None:
        """Refuse `url` when its host resolves to an address this policy does not admit."""
        if not self.enforce:
            return

        try:
            origin = Origin.of(url)
        except OriginError as e:
            raise DestinationError(str(e)) from e

        self.addresses(origin.host, origin.port)

    def addresses(self, host: str, port: int) -> list[Address]:
        """The addresses `host` resolves to, refused when any of them is one this policy does not admit."""
        found = _resolve(host, port)

        if host in self.hosts:
            return found

        for address in found:
            if not self.admits(address):
                raise DestinationError(
                    f"{host} resolves to {address}, a private or internal address; "
                    "the operator allows such destinations with AP_ALLOW_PRIVATE_NETWORKS"
                )

        return found


def _resolve(host: str, port: int) -> list[Address]:
    try:
        return [ipaddress.ip_address(host)]
    except ValueError:
        pass

    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError:
        return []

    return [ipaddress.ip_address(str(info[4][0]).split("%", 1)[0]) for info in infos]


POLICY: list[NetworkPolicy] = [NetworkPolicy()]


def guard_networks(policy: NetworkPolicy) -> None:
    """Make `policy` the process's: the hosted API and its workers call it once on start."""
    POLICY[0] = policy


def network_policy() -> NetworkPolicy:
    return POLICY[0]


def same_origin(url: str, approved: str) -> str:
    """`url` itself when it is on the origin of `approved`; a pagination link anywhere else is refused, since the credential headers would follow it."""
    origin = Origin.parse(approved)

    if origin is None:
        raise DestinationError(f"not an http(s) URL: {approved!r}")

    try:
        return origin.require(url)
    except OriginError as e:
        raise DestinationError(str(e)) from e


class Redirects(urllib.request.HTTPRedirectHandler):
    """Follows a redirect only to an address the network policy admits, and drops every header but `accept` and `user-agent` once it leaves the origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)

        if new is None:
            return None

        network_policy().check(new.full_url)

        if Origin.parse(new.full_url) != Origin.parse(req.full_url):
            new.headers = {
                k: v for k, v in new.headers.items() if k.lower() in SAFE_HEADERS
            }
            new.unredirected_hdrs = {}

        return new


def connect(
    address: tuple[str, int],
    timeout: Any,
    source_address: tuple[str, int] | None = None,
) -> socket.socket:
    """`socket.create_connection` that, under an enforcing policy, connects only to the addresses the policy admitted for this very lookup."""
    policy = network_policy()

    if not policy.enforce:
        return socket.create_connection(address, timeout, source_address)

    host, port = address
    pinned = policy.addresses(host, port)

    if not pinned:
        raise OSError(f"{host} does not resolve")

    return _first(pinned, port, timeout, source_address)


def _first(
    addresses: list[Address],
    port: int,
    timeout: Any,
    source_address: tuple[str, int] | None,
) -> socket.socket:
    *rest, last = addresses

    for address in rest:
        with contextlib.suppress(OSError):
            return socket.create_connection(
                (str(address), port), timeout, source_address
            )

    return socket.create_connection((str(last), port), timeout, source_address)


class PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class PinnedHTTPSConnection(http.client.HTTPSConnection):
    """Connects to the admitted address while TLS keeps the host name for SNI and certificate verification."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._create_connection = connect


class PinnedHTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(PinnedHTTPConnection, req)


class PinnedHTTPSHandler(urllib.request.HTTPSHandler):
    def __init__(self, context: ssl.SSLContext | None = None) -> None:
        super().__init__(context=context)
        self.context = context

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(PinnedHTTPSConnection, req, context=self.context)


OPENER = urllib.request.build_opener(Redirects, PinnedHTTPHandler, PinnedHTTPSHandler)


def urlopen(request: urllib.request.Request, timeout: float | None = None) -> Any:
    """`urllib.request.urlopen` for a request that may carry credentials: the destination is checked first and every redirect after, and the connection reaches only an address the check admitted."""
    network_policy().check(request.full_url)

    return OPENER.open(request, timeout=timeout)
