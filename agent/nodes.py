# Defines the processing nodes of the LangGraph outreach workflow.

import json
import os
from urllib.parse import urlparse

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage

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
    
    
def qualify_lead(state: OutreachState) -> dict:
    research = state["research"]

    structured_llm = llm.with_structured_output(
    LeadQualification,
    method="json_mode"
    )

    qualification = structured_llm.invoke([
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

    structured_llm = llm.with_structured_output(
        OutreachEmail,
        method="json_mode"
    )

    outreach = structured_llm.invoke([
        SystemMessage(content=OUTREACH_PROMPT),
        HumanMessage(content=json.dumps({
            "product_name": state["product_name"],
            "product_description": state["product_description"],
            "company_research": research.model_dump(),
            "lead_qualification": qualification.model_dump(),
            "previous_validation_issues": (
                state["validation"].issues
                if "validation" in state
                else []
            )
        }))
    ])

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

    structured_llm = llm.with_structured_output(
        ValidationResult,
        method="json_mode"
    )

    validation = structured_llm.invoke([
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