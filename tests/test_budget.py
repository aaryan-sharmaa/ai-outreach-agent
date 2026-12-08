# Tests token budget enforcement without external API calls.

from unittest.mock import Mock

import pytest
from pydantic import BaseModel

from agent.budget import (
    token_budget,
    check_token_budget,
    TokenBudgetExceeded
)
from agent.metrics import MetricsCollector
from agent.llm import invoke_structured


class SampleOutput(BaseModel):
    answer: str


def test_no_active_budget():
    check_token_budget()


def test_sufficient_budget():
    collector = MetricsCollector()
    collector.total_tokens = 2000

    with token_budget(collector, 10000, reserve=3000):
        check_token_budget()


def test_insufficient_budget():
    collector = MetricsCollector()
    collector.total_tokens = 8000

    with token_budget(collector, 10000, reserve=3000):
        with pytest.raises(TokenBudgetExceeded):
            check_token_budget()


def test_budget_context_reset():
    collector = MetricsCollector()
    collector.total_tokens = 10000

    with token_budget(collector, 10000):
        with pytest.raises(TokenBudgetExceeded):
            check_token_budget()

    check_token_budget()


def test_incomplete_usage_tracking():
    collector = MetricsCollector()
    collector.llm_calls = 1
    collector.usage_records = 0

    with token_budget(collector, 10000):
        with pytest.raises(TokenBudgetExceeded):
            check_token_budget()


def test_budget_blocks_llm_call():
    collector = MetricsCollector()
    collector.total_tokens = 9000

    llm = Mock()
    structured = llm.with_structured_output.return_value

    with token_budget(collector, 10000):
        with pytest.raises(TokenBudgetExceeded):
            invoke_structured(llm, SampleOutput, [])

    structured.invoke.assert_not_called()

def test_budget_propagates_into_graph():
    from langgraph.graph import StateGraph, START, END
    from typing import TypedDict

    class TestState(TypedDict):
        completed: bool

    collector = MetricsCollector()
    collector.total_tokens = 9000

    llm = Mock()
    structured = llm.with_structured_output.return_value

    def test_node(state):
        invoke_structured(llm, SampleOutput, [])
        return {"completed": True}

    builder = StateGraph(TestState)

    builder.add_node("test_node", test_node)
    builder.add_edge(START, "test_node")
    builder.add_edge("test_node", END)

    graph = builder.compile()

    with token_budget(collector, 10000, reserve=3000):
        with pytest.raises(TokenBudgetExceeded):
            list(graph.stream(
                {"completed": False},
                stream_mode="updates"
            ))

    structured.invoke.assert_not_called()


def test_budget_checked_before_retry():
    from langchain_core.exceptions import OutputParserException

    collector = MetricsCollector()

    llm = Mock()
    structured = llm.with_structured_output.return_value

    def mock_invoke(messages):
        collector.total_tokens = 8000
        collector.llm_calls = 1
        collector.usage_records = 1

        raise OutputParserException("Invalid structured output")

    structured.invoke.side_effect = mock_invoke

    with token_budget(collector, 10000, reserve=3000):
        with pytest.raises(TokenBudgetExceeded):
            invoke_structured(
                llm, SampleOutput, [], max_retries=1
            )

    assert structured.invoke.call_count == 1

def test_budget_allows_known_rate_limit_rejection():
    import httpx
    from groq import RateLimitError

    collector = MetricsCollector()

    collector.total_tokens = 2000
    collector.llm_calls = 1
    collector.usage_records = 1

    response = httpx.Response(
        status_code=429,
        request=httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions"
        )
    )

    error = RateLimitError(
        "Rate limit reached",
        response=response,
        body=None
    )

    collector.on_llm_error(error)

    with token_budget(collector, 10000):
        check_token_budget()

    metrics = collector.summary()

    assert metrics["rate_limit_errors"] == 1
    assert metrics["failed_llm_calls"] == 1
    assert metrics["llm_calls"] == 2