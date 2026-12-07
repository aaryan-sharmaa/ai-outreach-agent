# Evaluates agent accuracy, reliability, token usage and latency.

import json
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from time import perf_counter

from agent.graph import graph
from agent.metrics import MetricsCollector


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "leads.json"
RESULTS_DIR = BASE_DIR / "results"


def evaluate_lead(lead, product_name, product_description):
    collector = MetricsCollector()

    initial_state = {
        "company_url": lead["company_url"],
        "product_name": product_name,
        "product_description": product_description,
        "retry_count": 0
    }

    start = perf_counter()

    record = {
        "company": lead["company"],
        "company_url": lead["company_url"],
        "expected_decision": lead["expected_decision"],
        "actual_decision": None,
        "correct": False,
        "success": False
    }

    try:
        result = graph.invoke(
            initial_state,
            config={"callbacks": [collector]}
        )

        qualification = result["qualification"]
        validation = result.get("validation")

        record.update({
            "actual_decision": qualification.decision,
            "correct": qualification.decision == lead["expected_decision"],
            "score": qualification.score,
            "reasoning": qualification.reasoning,
            "success": True,
            "retries": result.get("retry_count", 0),
            "validation_passed": (
                validation.is_valid if validation else None
            ),
            "research": result["research"].model_dump(),
            "website_content": result.get("website_content", ""),
            "search_results": result.get("search_results", []),
            "outreach": (
                result["outreach"].model_dump()
                if "outreach" in result else None
            )
        })

    except Exception as error:
        record["error_type"] = type(error).__name__

    record["latency"] = round(perf_counter() - start, 3)
    record["metrics"] = collector.summary()

    return record


def run_benchmark():
    dataset = json.loads(DATA_PATH.read_text(encoding="utf-8"))

    results = []

    for lead in dataset["leads"]:
        print(f"\nEvaluating: {lead['company']}")

        product = dataset["products"][lead["product_id"]]

        record = evaluate_lead(
            lead,
            product["name"],
            product["description"]
        )

        record["product_id"] = lead["product_id"]

        results.append(record)

        print("Expected:", record["expected_decision"])
        print("Actual:", record["actual_decision"])
        print("Correct:", record["correct"])
        print("Latency:", record["latency"], "seconds")
        print("Tokens:", record["metrics"]["total_tokens"])

    total = len(results)
    completed = [r for r in results if r["success"]]
    correct = sum(r["correct"] for r in results)

    token_records = [
        r for r in completed
        if r["metrics"]["llm_calls"] > 0
        and r["metrics"]["usage_records"]
        == r["metrics"]["llm_calls"]
    ]

    summary = {
        "total_cases": total,
        "completed_cases": len(completed),
        "correct_predictions": correct,
        "qualification_accuracy": round(
            correct / len(completed) * 100, 2
        ) if completed else None,
        "overall_correct_rate": round(correct / total * 100, 2),
        "execution_success_rate": round(
            len(completed) / total * 100, 2
        ),
        "average_latency": round(
            mean(r["latency"] for r in completed), 3
        ) if completed else None,
        "median_latency": round(
            median(r["latency"] for r in completed), 3
        ) if completed else None,
        "average_tokens": round(
            mean(r["metrics"]["total_tokens"] for r in token_records), 2
        ) if token_records else None,
        "complete_token_records": len(token_records)
    }

    RESULTS_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"benchmark_{timestamp}.json"

    report = {
        "summary": summary,
        "dataset": dataset,
        "results": results
    }

    output_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nBenchmark Summary:")
    print(json.dumps(summary, indent=2))
    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    run_benchmark()