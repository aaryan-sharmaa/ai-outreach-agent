# Evaluates the factual accuracy and reliability of the email validator.

import argparse
import json
from datetime import datetime
from pathlib import Path
from time import perf_counter
from statistics import mean

from groq import RateLimitError
from langchain_core.callbacks import get_usage_metadata_callback

from agent.nodes import validate_outreach
from agent.schemas import OutreachEmail
from agent.validators import validate_email_format


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "validation_cases.json"
RESULTS_DIR = BASE_DIR / "results"


def evaluate_case(dataset, case):
    outreach = OutreachEmail(
        subject=case["subject"],
        body=case["body"]
    )

    record = {
        "id": case["id"],
        "category": case["category"],
        "expected_valid": case["expected_valid"],
        "actual_valid": None,
        "correct": False,
        "success": False,
        "issues": [],
        "tokens": 0
    }

    format_issues = validate_email_format(outreach)

    if format_issues:
        record["format_issues"] = format_issues
        return record

    state = {
        "company_url": dataset["company_url"],
        "product_name": dataset["product_name"],
        "product_description": dataset["product_description"],
        "website_content": dataset["website_content"],
        "search_results": dataset["search_results"],
        "outreach": outreach
    }

    start = perf_counter()

    with get_usage_metadata_callback() as callback:
        try:
            result = validate_outreach(state)
            validation = result["validation"]

            record.update({
                "actual_valid": validation.is_valid,
                "correct": (
                    validation.is_valid == case["expected_valid"]
                ),
                "issues": validation.issues,
                "success": True
            })

        except Exception as error:
            record["error_type"] = type(error).__name__
            record["rate_limited"] = isinstance(
                error, RateLimitError
            )

    record["latency"] = round(perf_counter() - start, 3)

    record["tokens"] = sum(
        usage.get("total_tokens", 0)
        for usage in callback.usage_metadata.values()
    )

    return record


def summarize(results):
    completed = [r for r in results if r["success"]]

    tp = sum(
        not r["expected_valid"] and not r["actual_valid"]
        for r in completed
    )

    tn = sum(
        r["expected_valid"] and r["actual_valid"]
        for r in completed
    )

    fp = sum(
        r["expected_valid"] and not r["actual_valid"]
        for r in completed
    )

    fn = sum(
        not r["expected_valid"] and r["actual_valid"]
        for r in completed
    )

    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None

    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None
        and recall is not None
        and precision + recall > 0
        else 0.0 if precision == 0 and recall == 0
        else None
    )

    return {
        "attempted_cases": len(results),
        "completed_cases": len(completed),
        "correct_predictions": tp + tn,
        "accuracy": round(
            (tp + tn) / len(completed), 4
        ) if completed else None,
        "true_positives": tp,
        "true_negatives": tn,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": precision,
        "recall": recall,
        "f1_score": f1,
        "total_tokens": sum(r["tokens"] for r in results),
        "average_latency": round(
            mean(r["latency"] for r in completed), 3
        ) if completed else None
    }


def run_benchmark(limit, budget, reserve):
    dataset = json.loads(
        DATA_PATH.read_text(encoding="utf-8")
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"validation_{timestamp}.json"

    results = []
    stop_reason = "Selected cases completed"

    def save_report():
        output_path.write_text(
            json.dumps({
                "token_budget": budget,
                "stop_reason": stop_reason,
                "summary": summarize(results),
                "results": results
            }, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    for case in dataset["cases"][:limit]:
        used_tokens = sum(r["tokens"] for r in results)

        if used_tokens + reserve > budget:
            stop_reason = "Token budget reserve reached"
            break

        print(f"\nCase: {case['id']}")
        print("Category:", case["category"])

        record = evaluate_case(dataset, case)
        results.append(record)

        print("Expected valid:", record["expected_valid"])
        print("Actual valid:", record["actual_valid"])
        print("Correct:", record["correct"])
        print("Issues:", record["issues"])
        if record.get("format_issues"):
            print("Format issues:", record["format_issues"])

        if record.get("error_type"):
            print("Error type:", record["error_type"])
        print("Tokens:", record["tokens"])

        used_tokens += record["tokens"]

        print(f"Budget used: {used_tokens:,}/{budget:,}")

        save_report()

        if record.get("rate_limited"):
            stop_reason = "Groq rate limit reached"
            break

        if not record["success"] or record["tokens"] == 0:
            stop_reason = "Execution or token tracking failure"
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

    parser.add_argument("--limit", type=int, default=6)
    parser.add_argument("--budget", type=int, default=10000)
    parser.add_argument("--reserve", type=int, default=2000)

    args = parser.parse_args()

    if min(args.limit, args.budget, args.reserve) <= 0:
        parser.error("Arguments must be positive.")

    run_benchmark(
        args.limit,
        args.budget,
        args.reserve
    )