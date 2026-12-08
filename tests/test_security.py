# Tests URL validation and scraper security without network requests.

from unittest.mock import MagicMock, Mock

import pytest

from tools.security import validate_public_url, UnsafeURLError
from tools.scraper import fetch_website


def mock_dns(monkeypatch, addresses):
    monkeypatch.setattr(
        "tools.security.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, "", (ip, 443))
            for ip in addresses
        ]
    )


def test_public_website_allowed(monkeypatch):
    mock_dns(monkeypatch, ["93.184.216.34"])

    validate_public_url("https://example.com")


@pytest.mark.parametrize("ip", [
    "127.0.0.1",
    "10.0.0.1",
    "192.168.1.1",
    "172.16.0.1",
    "169.254.169.254",
    "0.0.0.0",
    "::1",
    "fc00::1"
])
def test_private_addresses_blocked(monkeypatch, ip):
    mock_dns(monkeypatch, [ip])

    with pytest.raises(UnsafeURLError):
        validate_public_url("https://example.com")


@pytest.mark.parametrize("url", [
    "ftp://example.com",
    "file:///etc/passwd",
    "https://localhost",
    "https://service.internal",
    "https://user:password@example.com",
    "https://example.com:8080",
    "https://"
])
def test_invalid_urls_blocked(url):
    with pytest.raises(UnsafeURLError):
        validate_public_url(url)


def test_mixed_dns_addresses_blocked(monkeypatch):
    mock_dns(
        monkeypatch,
        ["93.184.216.34", "127.0.0.1"]
    )

    with pytest.raises(UnsafeURLError):
        validate_public_url("https://example.com")


def test_unsafe_redirect_blocked(monkeypatch):
    mock_dns(monkeypatch, ["93.184.216.34"])

    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 302
    response.headers = {
        "Location": "http://localhost/admin"
    }

    request = Mock(return_value=response)

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        request
    )

    with pytest.raises(UnsafeURLError):
        fetch_website("https://example.com")

    assert request.call_count == 1


def test_oversized_response_blocked(monkeypatch):
    mock_dns(monkeypatch, ["93.184.216.34"])

    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 200
    response.headers = {
        "Content-Type": "text/html"
    }

    response.iter_content.return_value = [
        b"x" * 80,
        b"x" * 80
    ]

    monkeypatch.setattr(
        "tools.scraper.MAX_RESPONSE_BYTES", 100
    )

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        Mock(return_value=response)
    )

    with pytest.raises(ValueError, match="size limit"):
        fetch_website("https://example.com")


def test_unsupported_content_type(monkeypatch):
    mock_dns(monkeypatch, ["93.184.216.34"])

    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 200
    response.headers = {
        "Content-Type": "application/octet-stream"
    }

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        Mock(return_value=response)
    )

    with pytest.raises(ValueError, match="content type"):
        fetch_website("https://example.com")


def test_redirect_limit(monkeypatch):
    mock_dns(monkeypatch, ["93.184.216.34"])

    response = MagicMock()
    response.__enter__.return_value = response
    response.status_code = 302
    response.headers = {"Location": "/redirect"}

    request = Mock(return_value=response)

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        request
    )

    with pytest.raises(
        UnsafeURLError, match="Maximum redirects"
    ):
        fetch_website("https://example.com")

    assert request.call_count == 4