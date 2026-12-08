# Tests outreach generation and feedback-based regeneration.

import json
from unittest.mock import Mock

from agent.nodes import generate_outreach
from agent.schemas import (
    CompanyResearch,
    Evidence,
    LeadQualification,
    OutreachEmail,
    ValidationResult
)


def create_state():
    return {
        "company_url": "https://example.com",
        "product_name": "StoreScore",
        "product_description": (
            "Analyzes AI shopping agent interactions "
            "with online retail websites."
        ),
        "research": CompanyResearch(
            company_name="Example Store",
            industry="Retail",
            description="An online retailer.",
            products_services=["Footwear"],
            potential_needs=["Improve conversion rates"],
            evidence=[
                Evidence(
                    claim="Operates an online store.",
                    source_url="https://example.com"
                )
            ]
        ),
        "qualification": LeadQualification(
            decision="qualified",
            score=85,
            reasoning="Matches the target customer profile.",
            personalization_points=["Operates an online store."]
        ),
        "retry_count": 0
    }


def mock_generation(monkeypatch):
    generator = Mock(
        return_value=OutreachEmail(
            subject="Analyze Online Shopping",
            body="Example outreach email."
        )
    )

    monkeypatch.setattr(
        "agent.nodes.invoke_structured",
        generator
    )

    return generator


def test_initial_generation(monkeypatch):
    state = create_state()
    generator = mock_generation(monkeypatch)

    result = generate_outreach(state)

    messages = generator.call_args.args[2]
    payload = json.loads(messages[1].content)

    assert "outreach" in result
    assert payload["generation_mode"] == "initial_generation"
    assert payload["previous_email"] is None
    assert payload["previous_validation_issues"] == []
    assert len(payload["company_evidence"]) == 1
    assert "company_research" not in payload
    assert "potential_needs" not in payload


def test_regeneration_uses_previous_feedback(monkeypatch):
    state = create_state()

    state["retry_count"] = 1

    state["outreach"] = OutreachEmail(
        subject="Improve Your Conversions",
        body="Our product guarantees higher conversion rates."
    )

    state["validation"] = ValidationResult(
        is_valid=False,
        issues=["Unsupported conversion guarantee."]
    )

    generator = mock_generation(monkeypatch)

    generate_outreach(state)

    messages = generator.call_args.args[2]
    payload = json.loads(messages[1].content)

    assert payload["generation_mode"] == "revision"
    assert payload["retry_count"] == 1

    assert payload["previous_email"] == (
        state["outreach"].model_dump()
    )

    assert payload["previous_validation_issues"] == [
        "Unsupported conversion guarantee."
    ]


def test_final_regeneration_mode(monkeypatch):
    state = create_state()
    state["retry_count"] = 2

    generator = mock_generation(monkeypatch)

    generate_outreach(state)

    messages = generator.call_args.args[2]
    payload = json.loads(messages[1].content)

    assert payload["generation_mode"] == "conservative_revision"
    assert payload["retry_count"] == 2