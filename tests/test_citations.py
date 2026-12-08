# Tests citation traceability against retrieved company sources.

from agent.citations import filter_citations, normalize_url
from agent.schemas import CompanyResearch, Evidence


def create_research(evidence):
    return CompanyResearch(
        company_name="Example Store",
        industry="Retail",
        description="An online retailer.",
        products_services=["Footwear"],
        potential_needs=[],
        evidence=evidence
    )


def test_url_normalization():
    assert normalize_url(
        "https://EXAMPLE.com/"
    ) == normalize_url(
        "https://example.com"
    )


def test_valid_citations():
    research = create_research([
        Evidence(
            claim="The company sells footwear.",
            source_url="https://example.com/"
        ),
        Evidence(
            claim="The company offers delivery.",
            source_url="https://example.com/delivery"
        )
    ])

    result = filter_citations(
        research,
        "https://example.com",
        "The company sells footwear.",
        [
            {
                "url": "https://example.com/delivery",
                "content": "The company offers delivery."
            }
        ]
    )

    assert len(result) == 2


def test_untraceable_citation_removed():
    research = create_research([
        Evidence(
            claim="The company sells footwear.",
            source_url="https://example.com"
        ),
        Evidence(
            claim="The company earns $10 million annually.",
            source_url="https://example.com/financial-report"
        )
    ])

    result = filter_citations(
        research,
        "https://example.com",
        "The company sells footwear.",
        []
    )

    assert len(result) == 1
    assert result[0].claim == "The company sells footwear."


def test_empty_source_rejected():
    research = create_research([
        Evidence(
            claim="The company sells footwear.",
            source_url="https://example.com"
        )
    ])

    result = filter_citations(
        research,
        "https://example.com",
        "",
        []
    )

    assert result == []


def test_no_evidence():
    research = create_research([])

    result = filter_citations(
        research,
        "https://example.com",
        "Online retailer.",
        []
    )

    assert result == []
    

def test_cached_citations_filtered(monkeypatch):
    from agent import nodes

    research = create_research([
        Evidence(
            claim="The company sells footwear.",
            source_url="https://example.com"
        ),
        Evidence(
            claim="Unsupported revenue statistic.",
            source_url="https://example.com/revenue"
        )
    ])

    cached = {
        "research": research,
        "website_content": "The company sells footwear.",
        "search_results": [],
        "errors": []
    }

    monkeypatch.setattr(
        nodes, "load_research", lambda url: cached
    )

    def unexpected_call(*args, **kwargs):
        raise AssertionError("Unexpected external call")

    monkeypatch.setattr(
        nodes, "invoke_structured", unexpected_call
    )

    monkeypatch.setattr(
        nodes, "scrape_website", unexpected_call
    )

    monkeypatch.setattr(
        nodes, "search_company", unexpected_call
    )

    result = nodes.research_company({
        "company_url": "https://example.com"
    })

    assert len(result["research"].evidence) == 1
    assert len(result["errors"]) == 1