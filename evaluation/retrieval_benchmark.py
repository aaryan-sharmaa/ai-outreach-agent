# Compares sequential and parallel company research retrieval latency.

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from statistics import mean, median
from time import perf_counter
from urllib.parse import urlparse

from tools.scraper import scrape_website
from tools.search import search_company
from evaluation.benchmark import DATA_PATH, RESULTS_DIR


def measure_retrieval(url, parallel=False):
    domain = urlparse(url).hostname

    query = (
        f"site:{domain} company business model products "
        "services customers sales channels"
    )

    start = perf_counter()

    try:
        if parallel:
            with ThreadPoolExecutor(max_workers=2) as executor:
                website_future = executor.submit(scrape_website, url)
                search_future = executor.submit(search_company, query)

                website = website_future.result()
                results = search_future.result()
        else:
            website = scrape_website(url)
            results = search_company(query)

        return {
            "success": bool(website and results),
            "latency": round(perf_counter() - start, 3),
            "website_chars": len(website),
            "search_results": len(results)
        }

    except Exception as error:
        return {
            "success": False,
            "latency": round(perf_counter() - start, 3),
            "error_type": type(error).__name__
        }


def run_benchmark(limit):
    dataset = json.loads(
        DATA_PATH.read_text(encoding="utf-8")
    )

    records = []

    for index, lead in enumerate(dataset["leads"][:limit]):
        print(f"\nEvaluating: {lead['company']}")

        url = lead["company_url"]

        # Alternate execution order to reduce ordering bias.
        if index % 2 == 0:
            sequential = measure_retrieval(url)
            parallel = measure_retrieval(url, parallel=True)
        else:
            parallel = measure_retrieval(url, parallel=True)
            sequential = measure_retrieval(url)

        record = {
            "company": lead["company"],
            "sequential": sequential,
            "parallel": parallel
        }

        if sequential["success"] and parallel["success"]:
            record["latency_reduction"] = round(
                (
                    1 - parallel["latency"] / sequential["latency"]
                ) * 100, 2
            )

        records.append(record)

        print("Sequential:", sequential["latency"], "seconds")
        print("Parallel:", parallel["latency"], "seconds")
        print("Reduction:", record.get("latency_reduction", "N/A"))

    valid = [
        record for record in records
        if "latency_reduction" in record
    ]

    summary = {
        "attempted_cases": len(records),
        "valid_comparisons": len(valid)
    }

    if valid:
        sequential_avg = mean(
            r["sequential"]["latency"] for r in valid
        )

        parallel_avg = mean(
            r["parallel"]["latency"] for r in valid
        )

        summary.update({
            "average_sequential_latency": round(sequential_avg, 3),
            "average_parallel_latency": round(parallel_avg, 3),
            "latency_reduction_percent": round(
                (1 - parallel_avg / sequential_avg) * 100, 2
            ),
            "speedup": round(sequential_avg / parallel_avg, 2),
            "median_case_reduction": round(
                median(r["latency_reduction"] for r in valid), 2
            )
        })

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_path = (
        RESULTS_DIR / f"retrieval_{timestamp}.json"
    )

    output_path.write_text(
        json.dumps({
            "summary": summary,
            "results": records
        }, indent=2),
        encoding="utf-8"
    )

    print("\nBenchmark Summary:")
    print(json.dumps(summary, indent=2))
    print("Results saved to:", output_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=6)

    args = parser.parse_args()

    if args.limit <= 0:
        parser.error("Limit must be positive.")

    run_benchmark(args.limit)