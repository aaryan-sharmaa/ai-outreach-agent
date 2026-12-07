# Tests token usage and execution metrics for the outreach agent.

import json
from time import perf_counter

from agent.graph import graph
from agent.metrics import MetricsCollector


def run_metrics_test():
    collector = MetricsCollector()

    initial_state = {
        "company_url": "https://www.allbirds.com",
        "product_name": "StoreScore",
        "product_description": (
            "StoreScore is developed by General Machines "
            "for online retailers to analyze AI shopping "
            "agent experiences and checkout flows."
        ),
        "retry_count": 0
    }

    start = perf_counter()

    result = graph.invoke(
        initial_state,
        config={"callbacks": [collector]}
    )

    metrics = collector.summary()
    metrics["total_latency"] = round(
        perf_counter() - start, 2
    )
    metrics["retries"] = result.get("retry_count", 0)

    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    run_metrics_test()