# Defines the processing nodes of the LangGraph outreach workflow.

import json
import os
from urllib.parse import urlparse
from concurrent.futures import ThreadPoolExecutor

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

from agent.cache import load_research, save_research
from agent.state import OutreachState
from agent.schemas import (
    CompanyResearch,
    LeadQualification,
    OutreachEmail,
    ValidationResult
)
from agent.prompts import (
    RESEARCH_PROMPT,
    QUALIFICATION_PROMPT,
    OUTREACH_PROMPT,
    VALIDATION_PROMPT
)
from agent.validators import validate_email_format
from agent.llm import invoke_structured
from agent.citations import filter_citations
from tools.scraper import scrape_website
from tools.search import search_company

load_dotenv()

def create_llm(reasoning_effort):
    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
        reasoning_effort=reasoning_effort,
        max_retries=0,
        timeout=30.0
    )


research_llm = create_llm("medium")
qualification_llm = create_llm("low")
outreach_llm = create_llm("low")
validation_llm = create_llm("medium")


def research_company(state: OutreachState) -> dict:
    url = state["company_url"]
    cached = load_research(url)

    if cached is not None:
        research = cached["research"]

        original_count = len(research.evidence)

        research.evidence = filter_citations(
            research,
            url,
            cached["website_content"],
            cached["search_results"]
        )

        removed_count = original_count - len(research.evidence)

        if removed_count:
            cached.setdefault("errors", []).append(
                f"Removed {removed_count} untraceable cached citations."
            )

        return cached
    domain = urlparse(url).hostname

    if not domain:
        raise ValueError("Invalid company website URL")

    errors = []
    website_content = ""
    search_results = []

    query = (
        f"site:{domain} company business model products "
        "services customers sales channels"
    )

    with ThreadPoolExecutor(max_workers=2) as executor:
        website_future = executor.submit(scrape_website, url)
        search_future = executor.submit(search_company, query)

        try:
            website_content = website_future.result()
        except Exception as e:
            errors.append(f"Website extraction failed: {e}")

        try:
            search_results = search_future.result()
        except Exception as e:
            errors.append(f"Web search failed: {e}")

    if not website_content and not search_results:
        raise RuntimeError("No company information could be retrieved")

    research = invoke_structured(research_llm, CompanyResearch, [
        SystemMessage(content=RESEARCH_PROMPT),
        HumanMessage(content=json.dumps({
            "company_url": url,
            "website_content": website_content,
            "search_results": search_results
        }))
    ])
    
    original_count = len(research.evidence)

    research.evidence = filter_citations(
        research,
        url,
        website_content,
        search_results
    )

    removed_count = original_count - len(research.evidence)

    if removed_count:
        errors.append(
            f"Removed {removed_count} untraceable citations."
        )

    result = {
        "website_content": website_content,
        "search_results": search_results,
        "research": research,
        "errors": errors
    }

    save_research(url, result)

    return result
    
    
def qualify_lead(state: OutreachState) -> dict:
    research = state["research"]

    qualification = invoke_structured(qualification_llm, LeadQualification, [
        SystemMessage(content=QUALIFICATION_PROMPT),
        HumanMessage(content=json.dumps({
            "product_name": state["product_name"],
            "product_description": state["product_description"],
            "company_research": research.model_dump()
        }))
    ])

    if qualification.decision != "insufficient_evidence":
        qualification.decision = (
            "qualified" if qualification.score >= 60
            else "not_qualified"
        )

    if qualification.decision != "qualified":
        qualification.personalization_points = []

    return {"qualification": qualification}


def generate_outreach(state: OutreachState) -> dict:
    research = state["research"]
    qualification = state["qualification"]

    if qualification.decision != "qualified":
        return {}

    previous_outreach = state.get("outreach")
    previous_validation = state.get("validation")
    retry_count = state.get("retry_count", 0)

    outreach = invoke_structured(
        outreach_llm,
        OutreachEmail,
        [
            SystemMessage(content=OUTREACH_PROMPT),
            HumanMessage(content=json.dumps({
                "product_name": state["product_name"],
                "product_description": state["product_description"],
                "company_name": research.company_name,
                "company_evidence": [
                    evidence.model_dump()
                    for evidence in research.evidence
                ],
                "personalization_points": (
                    qualification.personalization_points
                ),
                "retry_count": retry_count,
                "previous_email": (
                    previous_outreach.model_dump()
                    if previous_outreach is not None
                    else None
                ),
                "previous_validation_issues": (
                    previous_validation.issues
                    if previous_validation is not None
                    else []
                ),
                "generation_mode": (
                    "conservative_revision"
                    if retry_count >= 2
                    else "revision"
                    if retry_count > 0
                    else "initial_generation"
                )
            }))
        ]
    )

    return {"outreach": outreach}


def validate_outreach(state: OutreachState) -> dict:
    outreach = state["outreach"]

    issues = validate_email_format(outreach)

    if issues:
        return {
            "validation": ValidationResult(
                is_valid=False,
                issues=issues
            )
        }

    validation = invoke_structured(validation_llm, ValidationResult, [
        SystemMessage(content=VALIDATION_PROMPT),
        HumanMessage(content=json.dumps({
            "company_url": state["company_url"],
            "product_name": state["product_name"],
            "product_description": state["product_description"],
            "website_content": state.get("website_content", ""),
            "search_results": state.get("search_results", []),
            "outreach": outreach.model_dump()
        }))
    ])

    validation.is_valid = (
        validation.is_valid and not validation.issues
    )

    return {"validation": validation}