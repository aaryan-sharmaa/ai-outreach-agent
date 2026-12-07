# Tests conditional routing and retry limits without external API calls.

from agent.graph import build_graph, MAX_RETRIES
from agent.schemas import (
    LeadQualification,
    OutreachEmail,
    ValidationResult
)


def mock_research(state):
    return {"errors": []}


def mock_qualification(state):
    return {
        "qualification": LeadQualification(
            decision="qualified",
            score=80,
            reasoning="Suitable online retailer.",
            personalization_points=[]
        )
    }


def mock_outreach(state):
    return {
        "outreach": OutreachEmail(
            subject="Test outreach email",
            body="This is a mock email."
        )
    }


def run_mock_graph(failures):
    attempts = []

    def mock_validation(state):
        attempts.append(1)
        is_valid = len(attempts) > failures

        return {
            "validation": ValidationResult(
                is_valid=is_valid,
                issues=[] if is_valid else ["Unsupported claim."]
            )
        }

    test_graph = build_graph(
        research_node=mock_research,
        qualification_node=mock_qualification,
        outreach_node=mock_outreach,
        validation_node=mock_validation
    )

    result = test_graph.invoke({
        "company_url": "https://example.com",
        "product_name": "StoreScore",
        "product_description": "AI shopping analytics.",
        "retry_count": 0
    })

    return result, len(attempts)


def test_no_retry():
    result, attempts = run_mock_graph(failures=0)

    assert result["validation"].is_valid
    assert result["retry_count"] == 0
    assert attempts == 1


def test_successful_retry():
    result, attempts = run_mock_graph(failures=1)

    assert result["validation"].is_valid
    assert result["retry_count"] == 1
    assert attempts == 2


def test_max_retries():
    result, attempts = run_mock_graph(failures=10)

    assert not result["validation"].is_valid
    assert result["retry_count"] == MAX_RETRIES
    assert attempts == MAX_RETRIES + 1
    assert result["errors"]