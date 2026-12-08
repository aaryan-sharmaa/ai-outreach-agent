# Tests the company research node independently.

from agent.nodes import research_company

state = {
    "company_url": "https://www.ikea.com/in/en/",
    "product_name": "StoreScore",
    "product_description": "AI shopping agent experience analysis."
}

result = research_company(state)

print(result["research"].model_dump_json(indent=2))
print("\nErrors:", result["errors"])