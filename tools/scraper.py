# Extracts and filters relevant text from company websites.

import requests
from bs4 import BeautifulSoup


def scrape_website(url: str, max_chars: int = 6000) -> str:
    response = requests.get(
        url,
        timeout=15,
        headers={"User-Agent": "Mozilla/5.0"}
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")

    for tag in soup([
        "script", "style", "nav", "footer",
        "noscript", "header", "svg", "iframe"
    ]):
        tag.decompose()

    lines = soup.get_text(separator="\n", strip=True).splitlines()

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