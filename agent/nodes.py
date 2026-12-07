# Defines the processing nodes of the LangGraph outreach workflow.

import json
import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from agent.state import OutreachState
from agent.schemas import CompanyResearch
from agent.prompts import RESEARCH_PROMPT
from tools.scraper import scrape_website
from tools.search import search_company

load_dotenv()

llm = ChatGroq(
    model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
    temperature=0
)


def research_company(state: OutreachState) -> dict:
    url = state["company_url"]
    domain = urlparse(url).hostname

    if not domain:
        raise ValueError("Invalid company website URL")

    errors = []

    try:
        website_content = scrape_website(url)
    except Exception as e:
        website_content = ""
        errors.append(f"Website extraction failed: {e}")

    try:
        query = f"site:{domain} company products services about"
        search_results = search_company(query)
    except Exception as e:
        search_results = []
        errors.append(f"Web search failed: {e}")

    if not website_content and not search_results:
        raise RuntimeError("No company information could be retrieved")

    structured_llm = llm.with_structured_output(CompanyResearch)

    research = structured_llm.invoke([
        SystemMessage(content=RESEARCH_PROMPT),
        HumanMessage(content=json.dumps({
            "company_url": url,
            "website_content": website_content,
            "search_results": search_results
        }))
    ])

    return {
        "website_content": website_content,
        "search_results": search_results,
        "research": research,
        "errors": errors
    }