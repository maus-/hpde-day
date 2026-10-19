"""URL validation independent of the network transport."""

import ipaddress
from urllib.parse import urlsplit, urlunsplit


def validate_public_url(value: str) -> str:
    parts = urlsplit(value.strip())
    host = parts.hostname
    if parts.scheme not in {"https", "http"} or not host or parts.username or parts.password:
        raise ValueError("Expected a public HTTP(S) URL without credentials")
    if parts.port not in {None, 80, 443} or any(c.isspace() for c in value):
        raise ValueError("Invalid URL port or whitespace")
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local URLs are not allowed")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host:
            raise ValueError("Public hostname required") from None
    else:
        if not address.is_global:
            raise ValueError("Private addresses are not allowed")
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path or "/", parts.query, ""))
