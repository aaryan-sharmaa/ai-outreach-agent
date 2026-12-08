# Checks research citations against the retrieved source URLs.

from urllib.parse import urlsplit

from agent.schemas import CompanyResearch


def normalize_url(url: str) -> tuple:
    parts = urlsplit(url.strip())

    return (
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        parts.query
    )


def filter_citations(
    research: CompanyResearch,
    company_url: str,
    website_content: str,
    search_results: list[dict]
) -> list:

    allowed_sources = set()

    if website_content:
        allowed_sources.add(normalize_url(company_url))

    for result in search_results:
        if result.get("url") and result.get("content"):
            allowed_sources.add(
                normalize_url(result["url"])
            )

    return [
        evidence
        for evidence in research.evidence
        if normalize_url(evidence.source_url) in allowed_sources
    ]