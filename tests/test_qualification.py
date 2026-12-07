# Tests company research and lead qualification together.

from agent.nodes import research_company, qualify_lead


state = {
    "company_url": "https://generalmachines.ai",
    "product_name": "StoreScore",
    "product_description": (
        "Helps online retailers understand how AI shopping "
        "agents experience their websites and checkout flows."
    )
}

state.update(research_company(state))
state.update(qualify_lead(state))

print(state["qualification"].model_dump_json(indent=2))