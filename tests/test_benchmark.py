# Tests benchmark metrics and token budget safeguards without API calls.

import json
from unittest.mock import Mock

from evaluation import benchmark
from agent.schemas import CompanyResearch, LeadQualification


def create_record(
    expected="qualified",
    actual="qualified",
    success=True,
    approved=True,
    tokens=1000,
    latency=2.0,
    retries=0,
    cache_hit=False
):
    return {
        "expected_decision": expected,
        "actual_decision": actual,
        "correct": success and expected == actual,
        "success": success,
        "validation_passed": approved,
        "latency": latency,
        "retries": retries,
        "cache_hit": cache_hit,
        "metrics": {
            "total_tokens": tokens,
            "llm_calls": 1,
            "usage_records": 1,
            "failed_llm_calls": 0
        }
    }


def test_qualification_metrics():
    results = [
        create_record(),
        create_record(
            expected="not_qualified",
            actual="not_qualified",
            approved=None
        ),
        create_record(
            expected="not_qualified",
            actual="qualified"
        ),
        create_record(
            actual="not_qualified",
            approved=None
        )
    ]

    summary = benchmark.summarize(results)

    assert summary["qualification_accuracy"] == 50.0
    assert summary["true_positives"] == 1
    assert summary["true_negatives"] == 1
    assert summary["false_positives"] == 1
    assert summary["false_negatives"] == 1
    assert summary["qualification_precision"] == 0.5
    assert summary["qualification_recall"] == 0.5
    assert summary["qualification_f1"] == 0.5


def test_email_metrics():
    results = [
        create_record(),
        create_record(retries=1),
        create_record(approved=False, retries=2)
    ]

    summary = benchmark.summarize(results)

    assert summary["approved_emails"] == 2
    assert summary["email_approval_rate"] == 66.67
    assert summary["first_pass_approval_rate"] == 33.33
    assert summary["regeneration_rate"] == 66.67
    assert summary["total_retries"] == 3


def test_performance_metrics():
    results = [
        create_record(
            tokens=1000, latency=1.0, cache_hit=True
        ),
        create_record(tokens=2000, latency=3.0)
    ]

    summary = benchmark.summarize(results)

    assert summary["total_tokens"] == 3000
    assert summary["average_tokens"] == 1500
    assert summary["average_latency"] == 2.0
    assert summary["median_latency"] == 2.0
    assert summary["p95_latency"] == 3.0
    assert summary["cache_hit_rate"] == 50.0


def test_empty_benchmark():
    summary = benchmark.summarize([])

    assert summary["total_cases"] == 0
    assert summary["total_tokens"] == 0
    assert summary["qualification_accuracy"] is None
    assert summary["p95_latency"] is None


def test_token_budget_stops_execution(tmp_path, monkeypatch):
    dataset = {
        "products": {
            "test": {
                "name": "Test Product",
                "description": "Test description"
            }
        },
        "leads": [
            {
                "id": str(i),
                "company": f"Company {i}",
                "company_url": "https://example.com",
                "product_id": "test",
                "expected_decision": "qualified"
            }
            for i in range(3)
        ]
    }

    data_path = tmp_path / "leads.json"
    data_path.write_text(
        json.dumps(dataset), encoding="utf-8"
    )

    monkeypatch.setattr(
        benchmark, "DATA_PATH", data_path
    )
    monkeypatch.setattr(
        benchmark, "RESULTS_DIR", tmp_path
    )

    evaluator = Mock(
        side_effect=lambda *args: create_record(tokens=6000)
    )

    monkeypatch.setattr(
        benchmark, "evaluate_lead", evaluator
    )

    benchmark.run_benchmark(
        limit=3,
        offset=0,
        budget=10000,
        reserve=5000
    )

    assert evaluator.call_count == 1

    reports = list(tmp_path.glob("benchmark_*.json"))

    assert len(reports) == 1

    report = json.loads(
        reports[0].read_text(encoding="utf-8")
    )

    assert report["summary"]["total_tokens"] == 6000
    assert report["summary"]["total_cases"] == 1
    assert report["stop_reason"] == (
        "Token budget reserve reached"
    )
    
def run_mock_benchmark(tmp_path, monkeypatch, record):
    dataset = {
        "products": {
            "test": {
                "name": "Test Product",
                "description": "Test description"
            }
        },
        "leads": [
            {
                "id": str(i),
                "company": f"Company {i}",
                "company_url": "https://example.com",
                "product_id": "test",
                "expected_decision": "qualified"
            }
            for i in range(3)
        ]
    }

    data_path = tmp_path / "leads.json"
    data_path.write_text(
        json.dumps(dataset), encoding="utf-8"
    )

    monkeypatch.setattr(
        benchmark, "DATA_PATH", data_path
    )

    monkeypatch.setattr(
        benchmark, "RESULTS_DIR", tmp_path
    )

    evaluator = Mock(return_value=record)

    monkeypatch.setattr(
        benchmark, "evaluate_lead", evaluator
    )

    benchmark.run_benchmark(
        limit=3,
        offset=0,
        budget=10000,
        reserve=2000
    )

    reports = list(tmp_path.glob("benchmark_*.json"))

    report = json.loads(
        reports[0].read_text(encoding="utf-8")
    )

    return evaluator, report


def test_rate_limit_stops_execution(tmp_path, monkeypatch):
    record = create_record(
        actual=None,
        success=False,
        approved=None,
        tokens=0
    )

    record["rate_limited"] = True
    record["error_type"] = "RateLimitError"

    evaluator, report = run_mock_benchmark(
        tmp_path, monkeypatch, record
    )

    assert evaluator.call_count == 1
    assert report["stop_reason"] == "Groq rate limit reached"


def test_incomplete_token_tracking(tmp_path, monkeypatch):
    record = create_record(tokens=1000)
    record["metrics"]["usage_records"] = 0

    evaluator, report = run_mock_benchmark(
        tmp_path, monkeypatch, record
    )

    assert evaluator.call_count == 1
    assert report["stop_reason"] == (
        "Incomplete token usage information"
    )


def test_budget_exceeded(tmp_path, monkeypatch):
    record = create_record(tokens=11000)

    evaluator, report = run_mock_benchmark(
        tmp_path, monkeypatch, record
    )

    assert evaluator.call_count == 1
    assert report["stop_reason"] == "Token budget reached"
    assert report["summary"]["total_tokens"] == 11000
    
def test_partial_qualification_preserved(monkeypatch):
    research = CompanyResearch(
        company_name="Example Store",
        industry="Retail",
        description="An online retailer.",
        products_services=["Footwear"],
        potential_needs=[],
        evidence=[]
    )

    qualification = LeadQualification(
        decision="qualified",
        score=85,
        reasoning="Matches the target customer profile.",
        personalization_points=["Operates an online store."]
    )

    def mock_stream(*args, **kwargs):
        yield {
            "research_company": {
                "research": research,
                "website_content": "Online footwear retailer.",
                "search_results": []
            }
        }

        yield {
            "qualify_lead": {
                "qualification": qualification
            }
        }

        raise RuntimeError("Outreach generation failed")

    monkeypatch.setattr(
        benchmark.graph, "stream", mock_stream
    )

    monkeypatch.setattr(
        benchmark, "load_research", lambda url: None
    )

    lead = {
        "id": 1,
        "company": "Example Store",
        "company_url": "https://example.com",
        "product_id": "test",
        "expected_decision": "qualified"
    }

    record = benchmark.evaluate_lead(
        lead,
        "StoreScore",
        "AI shopping agent analytics for online retailers."
    )

    assert record["success"] is False
    assert record["partial_result"] is True
    assert record["actual_decision"] == "qualified"
    assert record["score"] == 85
    assert record["research"]["company_name"] == "Example Store"
    assert record["validation_passed"] is None
    assert record["error_type"] == "RuntimeError"


def test_failure_before_research(monkeypatch):
    def mock_stream(*args, **kwargs):
        raise RuntimeError("Research failed")

    monkeypatch.setattr(
        benchmark.graph, "stream", mock_stream
    )

    monkeypatch.setattr(
        benchmark, "load_research", lambda url: None
    )

    lead = {
        "id": 1,
        "company": "Example Store",
        "company_url": "https://example.com",
        "product_id": "test",
        "expected_decision": "qualified"
    }

    record = benchmark.evaluate_lead(
        lead,
        "StoreScore",
        "AI shopping agent analytics."
    )

    assert record["success"] is False
    assert record["actual_decision"] is None
    assert record["error_type"] == "RuntimeError"
    assert record["validation_passed"] is None