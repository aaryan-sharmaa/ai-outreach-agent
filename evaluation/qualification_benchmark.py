# Evaluates lead qualification with token budgets and incremental reporting.

import argparse
import json
from datetime import datetime
from time import perf_counter
from statistics import mean, median

from groq import RateLimitError
from langgraph.graph import StateGraph, START, END

from agent.state import OutreachState
from agent.nodes import research_company, qualify_lead
from agent.cache import load_research
from agent.metrics import MetricsCollector

from evaluation.benchmark import DATA_PATH, RESULTS_DIR


def build_qualification_graph():
    builder = StateGraph(OutreachState)

    builder.add_node("research_company", research_company)
    builder.add_node("qualify_lead", qualify_lead)

    builder.add_edge(START, "research_company")
    builder.add_edge("research_company", "qualify_lead")
    builder.add_edge("qualify_lead", END)

    return builder.compile()


def evaluate_lead(graph, lead, product):
    collector = MetricsCollector()

    record = {
        "id": lead["id"],
        "company": lead["company"],
        "expected_decision": lead["expected_decision"],
        "actual_decision": None,
        "correct": False,
        "success": False,
        "cache_hit": load_research(lead["company_url"]) is not None
    }

    start = perf_counter()

    try:
        result = graph.invoke(
            {
                "company_url": lead["company_url"],
                "product_name": product["name"],
                "product_description": product["description"]
            },
            config={"callbacks": [collector]}
        )

        qualification = result["qualification"]

        record.update({
            "actual_decision": qualification.decision,
            "correct": qualification.decision == lead["expected_decision"],
            "score": qualification.score,
            "reasoning": qualification.reasoning,
            "research": result["research"].model_dump(),
            "success": True
        })

    except Exception as error:
        record["error_type"] = type(error).__name__
        record["rate_limited"] = isinstance(error, RateLimitError)

    record["latency"] = round(perf_counter() - start, 3)
    record["metrics"] = collector.summary()

    return record


def summarize(results):
    total = len(results)
    completed = [r for r in results if r["success"]]
    correct = sum(r["correct"] for r in results)

    return {
        "attempted_cases": total,
        "completed_cases": len(completed),
        "correct_predictions": correct,
        "qualification_accuracy": round(
            correct / len(completed) * 100, 2
        ) if completed else None,
        "overall_correct_rate": round(
            correct / total * 100, 2
        ) if total else None,
        "execution_success_rate": round(
            len(completed) / total * 100, 2
        ) if total else None,
        "total_tokens": sum(
            r["metrics"]["total_tokens"] for r in results
        ),
        "average_latency": round(
            mean(r["latency"] for r in completed), 3
        ) if completed else None,
        "median_latency": round(
            median(r["latency"] for r in completed), 3
        ) if completed else None,
        "cache_hits": sum(r["cache_hit"] for r in results)
    }


def run_benchmark(budget, limit, offset, reserve):
    dataset = json.loads(
        DATA_PATH.read_text(encoding="utf-8")
    )

    graph = build_qualification_graph()
    leads = dataset["leads"][offset:offset + limit]

    RESULTS_DIR.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = RESULTS_DIR / f"qualification_{timestamp}.json"

    results = []
    stop_reason = "Selected cases completed"

    def save_report():
        report = {
            "mode": "qualification_only",
            "token_budget": budget,
            "offset": offset,
            "requested_cases": len(leads),
            "stop_reason": stop_reason,
            "summary": summarize(results),
            "results": results
        }

        output_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

    for lead in leads:
        used_tokens = summarize(results)["total_tokens"]

        if used_tokens + reserve > budget:
            stop_reason = "Token budget reserve reached"
            break

        print(f"\nEvaluating: {lead['company']}")

        product = dataset["products"][lead["product_id"]]

        record = evaluate_lead(graph, lead, product)
        results.append(record)

        used_tokens = summarize(results)["total_tokens"]

        print("Expected:", record["expected_decision"])
        print("Actual:", record["actual_decision"])
        print("Correct:", record["correct"])
        print("Cache hit:", record["cache_hit"])
        print("Latency:", record["latency"])
        print("Tokens:", record["metrics"]["total_tokens"])
        print(f"Budget used: {used_tokens:,}/{budget:,}")

        save_report()

        if record.get("rate_limited"):
            stop_reason = "Groq rate limit reached"
            break

        if (
            record["metrics"]["usage_records"]
            != record["metrics"]["llm_calls"]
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

    parser.add_argument("--budget", type=int, default=15000)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--reserve", type=int, default=7000)

    args = parser.parse_args()

    if (
        args.budget <= 0
        or args.limit <= 0
        or args.offset < 0
        or args.reserve <= 0
    ):
        parser.error("Invalid benchmark configuration.")

    run_benchmark(
        args.budget,
        args.limit,
        args.offset,
        args.reserve
    )