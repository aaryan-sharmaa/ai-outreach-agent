# Defines and validates structured LLM outputs

from typing import Literal
from pydantic import BaseModel, Field


class Evidence(BaseModel):
    claim: str
    source_url: str


class CompanyResearch(BaseModel):
    company_name: str
    industry: str
    description: str
    products_services: list[str]
    potential_needs: list[str]
    evidence: list[Evidence]


class LeadQualification(BaseModel):
    decision: Literal[
        "qualified",
        "not_qualified",
        "insufficient_evidence"
    ]
    score: int = Field(ge=0, le=100)
    reasoning: str
    personalization_points: list[str]


class OutreachEmail(BaseModel):
    subject: str
    body: str


class ValidationResult(BaseModel):
    is_valid: bool
    issues: list[str]