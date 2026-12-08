# Tests website extraction and search result filtering without API calls.

from unittest.mock import Mock

from tools.scraper import scrape_website
from tools.search import search_company


def test_scraper_filters_content(monkeypatch):
    response = Mock()
    response.text = """
    <html>
        <nav>Navigation menu</nav>
        <script>Unnecessary script</script>
        <main>
            <p>Online retail store</p>
            <p>Online retail store</p>
            <p>Free delivery available</p>
        </main>
        <footer>Footer content</footer>
    </html>
    """

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        lambda *args, **kwargs: response
    )

    text = scrape_website("https://example.com")

    assert "Navigation menu" not in text
    assert "Unnecessary script" not in text
    assert "Footer content" not in text
    assert text.count("Online retail store") == 1
    assert "Free delivery available" in text


def test_scraper_content_limit(monkeypatch):
    response = Mock()
    response.text = "<p>" + "Product information " * 500 + "</p>"

    monkeypatch.setattr(
        "tools.scraper.requests.get",
        lambda *args, **kwargs: response
    )

    text = scrape_website(
        "https://example.com",
        max_chars=100
    )

    assert len(text) == 100


def test_search_filters_results(monkeypatch):
    search = Mock()

    search.invoke.return_value = {
        "results": [
            {
                "title": "Online Store",
                "url": "https://example.com",
                "content": "Retail information " * 100
            },
            {
                "title": "Duplicate",
                "url": "https://example.com",
                "content": "Duplicate result"
            },
            {
                "title": "Delivery",
                "url": "https://example.com/delivery",
                "content": "Free delivery available"
            }
        ]
    }

    monkeypatch.setattr(
        "tools.search.TavilySearch",
        lambda *args, **kwargs: search
    )

    results = search_company("example company")

    assert len(results) == 2
    assert len(results[0]["content"]) == 800
    assert results[1]["content"] == "Free delivery available"
    assert results[0]["url"] == "https://example.com"