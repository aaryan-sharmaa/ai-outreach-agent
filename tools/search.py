# Retrieves and filters company information using Tavily web search.

from dotenv import load_dotenv
from langchain_tavily import TavilySearch

load_dotenv()


def search_company(
    query: str,
    max_results: int = 5,
    max_content_chars: int = 800
) -> list[dict]:

    search = TavilySearch(
        max_results=max_results,
        search_depth="basic"
    )

    response = search.invoke({"query": query})

    results = []
    seen_urls = set()

    for result in response["results"]:
        url = result["url"]

        if url in seen_urls:
            continue

        seen_urls.add(url)

        content = " ".join(result["content"].split())

        results.append({
            "title": result["title"],
            "url": url,
            "content": content[:max_content_chars]
        })

    return results