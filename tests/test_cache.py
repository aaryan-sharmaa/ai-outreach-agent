# Tests saving and loading cached company research without API calls.

from agent import cache
from agent.schemas import CompanyResearch


def test_research_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)

    url = "https://example.com"

    research = CompanyResearch(
        company_name="Example Store",
        industry="Retail",
        description="An online retailer.",
        products_services=["Footwear"],
        potential_needs=[],
        evidence=[]
    )

    result = {
        "research": research,
        "website_content": "An online footwear store.",
        "search_results": [],
        "errors": []
    }

    assert cache.load_research(url) is None

    cache.save_research(url, result)

    cached = cache.load_research(url)

    assert cached is not None
    assert cached["research"] == research
    assert cached["website_content"] == result["website_content"]