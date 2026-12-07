# Defines the shared state passed between LangGraph nodes.

from typing import TypedDict, NotRequired

from agent.schemas import (
    CompanyResearch,
    LeadQualification,
    OutreachEmail,
    ValidationResult
)


class OutreachState(TypedDict):
    company_url: str
    product_name: str
    product_description: str

    website_content: NotRequired[str]
    search_results: NotRequired[list[dict]]
    research: NotRequired[CompanyResearch]

    qualification: NotRequired[LeadQualification]

    outreach: NotRequired[OutreachEmail]
    validation: NotRequired[ValidationResult]

    retry_count: NotRequired[int]
    errors: NotRequired[list[str]]