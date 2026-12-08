# Tests concurrent research retrieval and independent failure recovery.

from threading import Barrier
from unittest.mock import Mock

import pytest

from agent import nodes
from agent.schemas import CompanyResearch


@pytest.fixture
def research_state(monkeypatch):
    monkeypatch.setattr(
        nodes, "load_research", lambda url: None
    )

    monkeypatch.setattr(
        nodes, "save_research", Mock()
    )

    research = CompanyResearch(
        company_name="Example Store",
        industry="Retail",
        description="An online retail store.",
        products_services=["Footwear"],
        potential_needs=[],
        evidence=[]
    )

    monkeypatch.setattr(
        nodes,
        "invoke_structured",
        Mock(return_value=research)
    )

    return {
        "company_url": "https://example.com",
        "product_name": "StoreScore",
        "product_description": "AI shopping agent analytics."
    }


def test_parallel_execution(monkeypatch, research_state):
    barrier = Barrier(2, timeout=5)

    def mock_scrape(url):
        barrier.wait()
        return "Online retail store"

    def mock_search(query):
        barrier.wait()
        return [
            {
                "title": "Example Store",
                "url": "https://example.com",
                "content": "Online retail business"
            }
        ]

    monkeypatch.setattr(nodes, "scrape_website", mock_scrape)
    monkeypatch.setattr(nodes, "search_company", mock_search)

    result = nodes.research_company(research_state)

    assert result["website_content"] == "Online retail store"
    assert len(result["search_results"]) == 1
    assert result["errors"] == []


def test_scraper_failure(monkeypatch, research_state):
    monkeypatch.setattr(
        nodes,
        "scrape_website",
        Mock(side_effect=RuntimeError("Website unavailable"))
    )

    monkeypatch.setattr(
        nodes,
        "search_company",
        Mock(return_value=[
            {
                "title": "Example Store",
                "url": "https://example.com",
                "content": "Online retailer"
            }
        ])
    )

    result = nodes.research_company(research_state)

    assert result["website_content"] == ""
    assert len(result["search_results"]) == 1
    assert len(result["errors"]) == 1


def test_search_failure(monkeypatch, research_state):
    monkeypatch.setattr(
        nodes,
        "scrape_website",
        Mock(return_value="Online retail store")
    )

    monkeypatch.setattr(
        nodes,
        "search_company",
        Mock(side_effect=RuntimeError("Search unavailable"))
    )

    result = nodes.research_company(research_state)

    assert result["website_content"] == "Online retail store"
    assert result["search_results"] == []
    assert len(result["errors"]) == 1


def test_both_retrieval_tools_fail(monkeypatch, research_state):
    monkeypatch.setattr(
        nodes,
        "scrape_website",
        Mock(side_effect=RuntimeError("Website unavailable"))
    )

    monkeypatch.setattr(
        nodes,
        "search_company",
        Mock(side_effect=RuntimeError("Search unavailable"))
    )

    with pytest.raises(
        RuntimeError,
        match="No company information could be retrieved"
    ):
        nodes.research_company(research_state)

    nodes.invoke_structured.assert_not_called()