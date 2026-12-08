# Tests lead qualification and measures token savings from research caching.

from time import perf_counter

from agent.nodes import research_company, qualify_lead
from agent.cache import load_research
from langchain_core.callbacks import get_usage_metadata_callback


state = {
    "company_url": "https://www.ikea.com/in/en/",
    "product_name": "StoreScore",
    "product_description": (
        "StoreScore is developed by General Machines for online "
        "retailers to understand how AI shopping agents experience "
        "their websites and checkout flows. Its primary target "
        "customers are businesses operating online retail stores."
    )
}

cache_hit = load_research(state["company_url"]) is not None

start = perf_counter()

with get_usage_metadata_callback() as callback:
    state.update(research_company(state))
    state.update(qualify_lead(state))

latency = perf_counter() - start

print("\nQualification:")
print(state["qualification"].model_dump_json(indent=2))

print("\nPerformance:")
print("Cache hit:", cache_hit)
print("Latency:", round(latency, 2), "seconds")
print("Token usage:", callback.usage_metadata)