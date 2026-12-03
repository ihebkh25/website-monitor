import asyncio
import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

# scheme -> the only port we allow, otherwise the scanner becomes a port scanner
ALLOWED = {"http": 80, "https": 443}


class UnsafeURLError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Target:
    url: str
    scheme: str
    host: str
    port: int
    ip: str  # checked ip, always connect to this one (stops dns rebinding)


def is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    # ::ffff:127.0.0.1 is localhost in disguise
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    # is_global already excludes private, loopback, link-local (169.254 = gcp metadata)
    return addr.is_global and not addr.is_multicast


async def resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    # dict.fromkeys = dedupe and keep order in O(n)
    return list(dict.fromkeys(info[4][0] for info in infos))


async def check_url(url: str) -> Target:
    url = url.strip()
    parts = urlsplit(url)
    scheme = parts.scheme.lower()

    if scheme not in ALLOWED:
        raise UnsafeURLError("only http and https are allowed")
    if parts.username or parts.password:
        raise UnsafeURLError("credentials in the url are not allowed")
    if not parts.hostname:
        raise UnsafeURLError("missing host")

    try:
        port = parts.port or ALLOWED[scheme]
    except ValueError as e:
        raise UnsafeURLError("invalid port") from e
    if port != ALLOWED[scheme]:
        raise UnsafeURLError("only the default ports 80 and 443 are allowed")

    try:
        ips = await resolve(parts.hostname, port)
    except (socket.gaierror, UnicodeError) as e:
        raise UnsafeURLError("host could not be resolved") from e

    # reject if ANY ip is internal, the attacker controls their dns order
    if not ips or not all(is_public_ip(ip) for ip in ips):
        raise UnsafeURLError("host resolves to a non-public address")

    return Target(url, scheme, parts.hostname, port, ips[0])
