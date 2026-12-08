# Validates website destinations before external requests.

import ipaddress
import socket
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    pass


def validate_public_url(url: str) -> None:
    if not url or len(url) > 2048:
        raise UnsafeURLError("Invalid URL length.")

    if any(
        char.isspace() or ord(char) < 32
        for char in url
    ) or "\\" in url:
        raise UnsafeURLError("Invalid URL characters.")

    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port

    except ValueError as error:
        raise UnsafeURLError("Malformed URL.") from error

    if parsed.scheme not in ("http", "https"):
        raise UnsafeURLError(
            "Only HTTP and HTTPS URLs are allowed."
        )

    if not hostname:
        raise UnsafeURLError("Missing hostname.")

    if parsed.username or parsed.password:
        raise UnsafeURLError(
            "URLs containing credentials are not allowed."
        )

    expected_port = 443 if parsed.scheme == "https" else 80

    if port is not None and port != expected_port:
        raise UnsafeURLError("Non-standard ports are blocked.")

    hostname = hostname.rstrip(".").lower()

    if (
        hostname == "localhost"
        or hostname.endswith((".localhost", ".local", ".internal"))
    ):
        raise UnsafeURLError("Local destinations are blocked.")

    try:
        addresses = socket.getaddrinfo(
            hostname,
            expected_port,
            type=socket.SOCK_STREAM
        )

    except OSError as error:
        raise UnsafeURLError(
            "Unable to resolve website hostname."
        ) from error

    if not addresses:
        raise UnsafeURLError("No IP addresses found.")

    for address in addresses:
        ip = ipaddress.ip_address(address[4][0])

        if (
            not ip.is_global
            or ip.is_multicast
            or ip.is_reserved
        ):
            raise UnsafeURLError(
                "Non-public network destinations are blocked."
            )