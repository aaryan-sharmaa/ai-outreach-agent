# Retrieves relevant company information using Tavily web search.

from dotenv import load_dotenv
from langchain_tavily import TavilySearch

load_dotenv()


def search_company(query: str, max_results: int = 5) -> list[dict]:
    search = TavilySearch(
        max_results=max_results,
        search_depth="basic"
    )

    response = search.invoke({"query": query})

    return [
        {
            "title": result["title"],
            "url": result["url"],
            "content": result["content"]
        }
        for result in response["results"]
    ]