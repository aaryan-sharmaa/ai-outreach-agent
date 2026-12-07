# Tests personalized email generation for qualified leads.

from agent.nodes import (
    research_company,
    qualify_lead,
    generate_outreach
)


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

print("Qualification:", state["qualification"].decision)
print("Score:", state["qualification"].score)

state.update(generate_outreach(state))

if "outreach" in state:
    print("\nSubject:", state["outreach"].subject)
    print("\nEmail:\n", state["outreach"].body)

    print("\nWord count:", len(state["outreach"].body.split()))
else:
    print("\nNo outreach generated.")