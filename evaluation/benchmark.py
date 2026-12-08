# Evaluates full workflow accuracy, reliability, token usage and latency.

import argparse
import json
from datetime import datetime
from pathlib import Path
from statistics import mean, median
from contextlib import nullcontext
from time import perf_counter
from math import ceil

from groq import RateLimitError

from agent.graph import graph
from agent.metrics import MetricsCollector
from agent.cache import load_research
from agent.budget import token_budget, TokenBudgetExceeded


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "leads.json"
RESULTS_DIR = BASE_DIR / "results"


def evaluate_lead(
    lead,
    product_name,
    product_description,
    budget=None
):
    collector = MetricsCollector()

    initial_state = {
        "company_url": lead["company_url"],
        "product_name": product_name,
        "product_description": product_description,
        "retry_count": 0
    }

    record = {
        "id": lead["id"],
        "company": lead["company"],
        "company_url": lead["company_url"],
        "product_id": lead["product_id"],
        "expected_decision": lead["expected_decision"],
        "actual_decision": None,
        "correct": False,
        "success": False,
        "cache_hit": load_research(
            lead["company_url"]
        ) is not None
    }

    start = perf_counter()

    result = initial_state.copy()

    budget_context = (
        token_budget(collector, budget, reserve=3000)
        if budget is not None
        else nullcontext()
    )

    try:
        with budget_context:
            for update in graph.stream(
                initial_state,
                config={"callbacks": [collector]},
                stream_mode="updates"
            ):
                for node_name, node_output in update.items():
                    if isinstance(node_output, dict):
                        result.update(node_output)

        qualification = result["qualification"]
        validation = result.get("validation")

        record.update({
            "actual_decision": qualification.decision,
            "correct": (
                qualification.decision
                == lead["expected_decision"]
            ),
            "score": qualification.score,
            "reasoning": qualification.reasoning,
            "success": True,
            "retries": result.get("retry_count", 0),
            "validation_passed": (
                validation.is_valid if validation else None
            ),
            "validation_issues": (
                validation.issues if validation else []
            ),
            "research": result["research"].model_dump(),
            "website_content": result.get(
                "website_content", ""
            ),
            "search_results": result.get(
                "search_results", []
            ),
            "outreach": (
                result["outreach"].model_dump()
                if "outreach" in result else None
            ),
            "errors": result.get("errors", [])
        })

    except Exception as error:
        record["error_type"] = type(error).__name__
        record["rate_limited"] = isinstance(
            error, RateLimitError
        )
        record["budget_exceeded"] = isinstance(
            error, TokenBudgetExceeded
        )

        qualification = result.get("qualification")

        if qualification is not None:
            record.update({
                "actual_decision": qualification.decision,
                "score": qualification.score,
                "reasoning": qualification.reasoning
            })

        research = result.get("research")

        if research is not None:
            record["research"] = research.model_dump()

        record["retries"] = result.get("retry_count", 0)
        record["partial_result"] = True
        record["validation_passed"] = None
        record["website_content"] = result.get(
            "website_content", ""
        )
        record["search_results"] = result.get(
            "search_results", []
        )

    record["latency"] = round(
        perf_counter() - start, 3
    )

    record["metrics"] = collector.summary()

    return record


def calculate_p95(values):
    if not values:
        return None

    ordered = sorted(values)
    index = ceil(0.95 * len(ordered)) - 1

    return round(ordered[index], 3)


def percentage(numerator, denominator):
    return round(
        numerator / denominator * 100, 2
    ) if denominator else None


def summarize(results):
    total = len(results)

    completed = [
        r for r in results if r["success"]
    ]

    correct = sum(r["correct"] for r in completed)

    token_records = [
        r for r in completed
        if r["metrics"]["usage_records"] > 0
        and r["metrics"]["usage_records"]
        + r["metrics"].get("rate_limit_errors", 0)
        == r["metrics"]["llm_calls"]
    ]
    # Qualified leads are the positive class.
    tp = sum(
        r["expected_decision"] == "qualified"
        and r["actual_decision"] == "qualified"
        for r in completed
    )

    fp = sum(
        r["expected_decision"] != "qualified"
        and r["actual_decision"] == "qualified"
        for r in completed
    )

    fn = sum(
        r["expected_decision"] == "qualified"
        and r["actual_decision"] != "qualified"
        for r in completed
    )

    tn = sum(
        r["expected_decision"] != "qualified"
        and r["actual_decision"] != "qualified"
        for r in completed
    )

    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None

    f1 = (
        2 * tp / (2 * tp + fp + fn)
        if 2 * tp + fp + fn else None
    )

    qualified = [
        r for r in completed
        if r["actual_decision"] == "qualified"
    ]

    approved = [
        r for r in qualified
        if r.get("validation_passed") is True
    ]

    expected_qualified = [
        r for r in results
        if r["expected_decision"] == "qualified"
    ]

    correctly_approved = [
        r for r in approved
        if r["expected_decision"] == "qualified"
    ]

    regenerated = [
        r for r in qualified
        if r.get("retries", 0) > 0
    ]

    latencies = [
        r["latency"] for r in completed
    ]

    return {
        "total_cases": total,
        "completed_cases": len(completed),
        "correct_predictions": correct,

        "qualification_accuracy": percentage(
            correct, len(completed)
        ),
        "overall_correct_rate": percentage(
            correct, total
        ),
        "execution_success_rate": percentage(
            len(completed), total
        ),

        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,

        "qualification_precision": (
            round(precision, 4)
            if precision is not None else None
        ),
        "qualification_recall": (
            round(recall, 4)
            if recall is not None else None
        ),
        "qualification_f1": (
            round(f1, 4)
            if f1 is not None else None
        ),

        "qualified_leads": len(qualified),
        "approved_emails": len(approved),
        "email_approval_rate": percentage(
            len(approved), len(qualified)
        ),
        "qualified_lead_delivery_rate": percentage(
            len(correctly_approved),
            len(expected_qualified)
        ),
        "first_pass_approval_rate": percentage(
            sum(r.get("retries", 0) == 0 for r in approved),
            len(qualified)
        ),
        "regeneration_rate": percentage(
            len(regenerated), len(qualified)
        ),

        "total_retries": sum(
            r.get("retries", 0) for r in completed
        ),

        "average_latency": (
            round(mean(latencies), 3)
            if latencies else None
        ),
        "median_latency": (
            round(median(latencies), 3)
            if latencies else None
        ),
        "p95_latency": calculate_p95(latencies),

        "total_tokens": sum(
            r["metrics"]["total_tokens"]
            for r in results
        ),
        "average_tokens": round(
            mean(
                r["metrics"]["total_tokens"]
                for r in token_records
            ), 2
        ) if token_records else None,

        "total_llm_calls": sum(
            r["metrics"]["llm_calls"]
            for r in results
        ),
        "complete_token_records": len(token_records),

        "cache_hits": sum(
            r["cache_hit"] for r in results
        ),
        "cache_hit_rate": percentage(
            sum(r["cache_hit"] for r in results),
            total
        )
    }


def run_benchmark(limit, offset, budget, reserve):
    dataset = json.loads(
        DATA_PATH.read_text(encoding="utf-8")
    )

    leads = dataset["leads"][offset:offset + limit]

    results = []
    stop_reason = "Selected cases completed"

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"benchmark_{timestamp}.json"

    def save_report():
        report = {
            "mode": "full_workflow",
            "token_budget": budget,
            "offset": offset,
            "requested_cases": len(leads),
            "stop_reason": stop_reason,
            "summary": summarize(results),
            "dataset": dataset,
            "results": results
        }

        output_path.write_text(
            json.dumps(
                report, indent=2, ensure_ascii=False
            ),
            encoding="utf-8"
        )

    for lead in leads:
        used_tokens = sum(
            r["metrics"]["total_tokens"] for r in results
        )

        if used_tokens + reserve > budget:
            stop_reason = "Token budget reserve reached"
            break

        print(f"\nEvaluating: {lead['company']}")

        product = dataset["products"][lead["product_id"]]

        record = evaluate_lead(
            lead,
            product["name"],
            product["description"],
            budget - used_tokens
        )

        results.append(record)

        used_tokens += record["metrics"]["total_tokens"]

        print("Expected:", record["expected_decision"])
        print("Actual:", record["actual_decision"])
        print("Correct:", record["correct"])
        print("Cache hit:", record["cache_hit"])
        print("Email approved:", record.get("validation_passed"))
        print("Retries:", record.get("retries", 0))
        print("Latency:", record["latency"], "seconds")
        print("Tokens:", record["metrics"]["total_tokens"])
        print(f"Budget used: {used_tokens:,}/{budget:,}")

        if record.get("error_type"):
            print("Error:", record["error_type"])

        save_report()
        if record.get("budget_exceeded"):
            stop_reason = "Per-call token budget reached"
            break

        if record.get("rate_limited"):
            stop_reason = "Groq rate limit reached"
            break

        metrics = record["metrics"]

        rate_limit_errors = metrics.get(
            "rate_limit_errors", 0
        )

        if (
            metrics["usage_records"] + rate_limit_errors
            != metrics["llm_calls"]
            or metrics["total_tokens"] == 0
            or metrics["failed_llm_calls"] > rate_limit_errors
        ):
            stop_reason = "Incomplete token usage information"
            break

        if used_tokens >= budget:
            stop_reason = "Token budget reached"
            break

    save_report()

    print("\nBenchmark Summary:")
    print(json.dumps(summarize(results), indent=2))
    print("\nStopped:", stop_reason)
    print("Results saved to:", output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--limit", type=int, default=2)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--budget", type=int, default=15000)
    parser.add_argument("--reserve", type=int, default=8000)

    args = parser.parse_args()

    if min(args.limit, args.budget, args.reserve) <= 0:
        parser.error("Arguments must be positive.")

    if args.offset < 0:
        parser.error("Offset cannot be negative.")

    run_benchmark(
        args.limit,
        args.offset,
        args.budget,
        args.reserve
    )