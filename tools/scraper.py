# Extracts and filters text from public company websites.

from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from tools.security import validate_public_url, UnsafeURLError


MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_REDIRECTS = 3


def fetch_website(url: str) -> bytes:
    current_url = url

    for _ in range(MAX_REDIRECTS + 1):
        validate_public_url(current_url)

        with requests.get(
            current_url,
            timeout=(5, 15),
            headers={"User-Agent": "Mozilla/5.0"},
            allow_redirects=False,
            stream=True
        ) as response:

            if response.status_code in (301, 302, 303, 307, 308):
                location = response.headers.get("Location")

                if not location:
                    raise UnsafeURLError(
                        "Redirect destination is missing."
                    )

                current_url = urljoin(current_url, location)
                continue

            response.raise_for_status()

            content_type = response.headers.get(
                "Content-Type", ""
            ).lower()

            if not any(
                allowed in content_type
                for allowed in ("text/html", "application/xhtml+xml")
            ):
                raise ValueError("Unsupported website content type.")

            content = bytearray()

            for chunk in response.iter_content(chunk_size=8192):
                if not chunk:
                    continue

                if len(content) + len(chunk) > MAX_RESPONSE_BYTES:
                    raise ValueError(
                        "Website response exceeds the size limit."
                    )

                content.extend(chunk)

            return bytes(content)

    raise UnsafeURLError("Maximum redirects exceeded.")


def scrape_website(url: str, max_chars: int = 6000) -> str:
    content = fetch_website(url)

    soup = BeautifulSoup(content, "html.parser")

    for tag in soup([
        "script", "style", "nav", "footer",
        "noscript", "header", "svg", "iframe"
    ]):
        tag.decompose()

    lines = soup.get_text(
        separator="\n",
        strip=True
    ).splitlines()

    seen = set()
    clean_lines = []

    for line in lines:
        line = " ".join(line.split())

        if not line or line in seen:
            continue

        seen.add(line)
        clean_lines.append(line)

    text = "\n".join(clean_lines)

    return text[:max_chars]