# Evaluates research citations against locally cached source content.

import json
from pathlib import Path
from datetime import datetime
from agent.citations import normalize_url


BASE_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = BASE_DIR / "cache"
RESULTS_DIR = BASE_DIR / "evaluation" / "results"

def evaluate_citations(company_url, research, website_content, search_results):
    sources = {}

    if website_content:
        sources[normalize_url(company_url)] = website_content

    for result in search_results:
        url = result.get("url", "")
        content = result.get("content", "")

        if url and content:
            sources[normalize_url(url)] = content

    records = []

    for evidence in research.get("evidence", []):
        claim = evidence["claim"]
        source_url = evidence["source_url"]

        source_found = normalize_url(source_url) in sources

        records.append({
            "claim": claim,
            "source_url": source_url,
            "source_found": source_found,
            "source_content": sources.get(
                normalize_url(source_url), ""
            )
        })

    return records


def run_benchmark():
    results = []
    seen = set()

    for path in sorted(CACHE_DIR.glob("*.json")):
        data = json.loads(
            path.read_text(encoding="utf-8")
        )

        research = data.get("research", {})
        company_url = data.get("company_url")

        if not company_url:
            continue

        citations = evaluate_citations(
            company_url,
            research,
            data.get("website_content", ""),
            data.get("search_results", [])
        )

        for citation in citations:
            key = (
                normalize_url(company_url),
                citation["claim"],
                normalize_url(citation["source_url"])
            )

            if key in seen:
                continue

            seen.add(key)

            results.append({
                "company": research.get(
                    "company_name", "unknown"
                ),
                "company_url": company_url,
                **citation
            })

    total = len(results)

    matched = sum(
        record["source_found"]
        for record in results
    )

    summary = {
        "companies_evaluated": len({
            normalize_url(r["company_url"])
            for r in results
        }),
        "total_citations": total,
        "matched_sources": matched,
        "unmatched_sources": total - matched,
        "source_match_rate": round(
            matched / total * 100, 2
        ) if total else None
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    output_path = RESULTS_DIR / f"citations_{timestamp}.json"

    output_path.write_text(
        json.dumps({
            "summary": summary,
            "results": results
        }, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    print("\nCitation Evaluation:")
    print(json.dumps(summary, indent=2))

    print("\nUnmatched citations:")

    for record in results:
        if not record["source_found"]:
            print("\nCompany:", record["company"])
            print("Claim:", record["claim"])
            print("Source:", record["source_url"])

    print("\nResults saved to:", output_path)


if __name__ == "__main__":
    run_benchmark()