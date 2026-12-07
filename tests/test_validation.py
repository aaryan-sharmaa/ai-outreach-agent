# Tests email validation using generated and intentionally invalid emails.

from agent.nodes import (
    research_company,
    qualify_lead,
    generate_outreach,
    validate_outreach
)
from agent.schemas import OutreachEmail
from agent.validators import validate_email_format


def test_email_format():
    invalid_email = OutreachEmail(
        subject="Hello",
        body="Hi [Name], buy our product."
    )

    issues = validate_email_format(invalid_email)

    assert len(issues) >= 3


def run_validation():
    state = {
        "company_url": "https://www.allbirds.com",
        "product_name": "StoreScore",
        "product_description": (
            "Helps online retailers understand how AI shopping "
            "agents experience their websites and checkout flows."
        )
    }

    state.update(research_company(state))
    state.update(qualify_lead(state))
    print("\nQualification:", state["qualification"].model_dump_json(indent=2))

    if state["qualification"].decision != "qualified":
        print("Lead is not qualified.")
        return

    state.update(generate_outreach(state))
    state.update(validate_outreach(state))

    print("Subject:", state["outreach"].subject)
    print("\nEmail:\n", state["outreach"].body)
    print("\nValidation:")
    print(state["validation"].model_dump_json(indent=2))


if __name__ == "__main__":
    run_validation()