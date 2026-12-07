# Tests the complete LangGraph outreach workflow.

from time import perf_counter

from agent.graph import graph


def run_graph():
    initial_state = {
        "company_url": "https://generalmachines.ai",
        "product_name": "StoreScore",
        "product_description": (
            "StoreScore is developed by General Machines for online "
            "retailers to understand how AI shopping agents experience "
            "their e-commerce websites and checkout flows. "
            "Its primary target customers are businesses operating "
            "online retail stores."
        ),
        "retry_count": 0
    }

    start = perf_counter()

    result = graph.invoke(initial_state)

    latency = perf_counter() - start

    print("\nCompany:", result["research"].company_name)

    print("\nQualification:")
    print(result["qualification"].model_dump_json(indent=2))

    if "outreach" in result:
        validation = result["validation"]

        print("\nValidation:")
        print(validation.model_dump_json(indent=2))

        if validation.is_valid:
            print("\nSubject:", result["outreach"].subject)
            print("\nEmail:\n", result["outreach"].body)
        else:
            print("\nNo validated email available.")
    else:
        print("\nNo outreach generated.")

    print("\nRetries:", result.get("retry_count", 0))
    print("Latency:", round(latency, 2), "seconds")
    print("Errors:", result.get("errors", []))


if __name__ == "__main__":
    run_graph()