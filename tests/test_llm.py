# Tests structured LLM output retries without external API calls.

from unittest.mock import Mock

import pytest
from pydantic import BaseModel
from langchain_core.exceptions import OutputParserException

from agent.llm import invoke_structured


class SampleOutput(BaseModel):
    answer: str


def test_successful_structured_output():
    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.return_value = SampleOutput(
        answer="Success"
    )

    result = invoke_structured(
        llm, SampleOutput, []
    )

    assert result.answer == "Success"
    assert structured.invoke.call_count == 1


def test_structured_output_retry():
    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = [
        OutputParserException("Invalid output"),
        SampleOutput(answer="Recovered")
    ]

    result = invoke_structured(
        llm, SampleOutput, [], max_retries=1
    )

    assert result.answer == "Recovered"
    assert structured.invoke.call_count == 2


def test_structured_output_retry_exhausted():
    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = OutputParserException(
        "Invalid output"
    )

    with pytest.raises(OutputParserException):
        invoke_structured(
            llm, SampleOutput, [], max_retries=1
        )

    assert structured.invoke.call_count == 2


def test_unexpected_error_not_retried():
    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = RuntimeError(
        "Unexpected failure"
    )

    with pytest.raises(RuntimeError):
        invoke_structured(
            llm, SampleOutput, []
        )

    assert structured.invoke.call_count == 1

def create_rate_limit_error(retry_after):
    import httpx
    from groq import RateLimitError

    response = httpx.Response(
        status_code=429,
        headers={"retry-after": str(retry_after)},
        request=httpx.Request(
            "POST",
            "https://api.groq.com/openai/v1/chat/completions"
        )
    )

    return RateLimitError(
        "Rate limit reached",
        response=response,
        body=None
    )


def test_rate_limit_recovery(monkeypatch):
    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = [
        create_rate_limit_error(2),
        SampleOutput(answer="Recovered")
    ]

    sleeper = Mock()

    monkeypatch.setattr("agent.llm.sleep", sleeper)

    result = invoke_structured(llm, SampleOutput, [])

    assert result.answer == "Recovered"
    assert structured.invoke.call_count == 2
    sleeper.assert_called_once_with(3)


def test_rate_limit_retry_exhausted(monkeypatch):
    from groq import RateLimitError

    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = (
        create_rate_limit_error(2)
    )

    sleeper = Mock()

    monkeypatch.setattr("agent.llm.sleep", sleeper)

    with pytest.raises(RateLimitError):
        invoke_structured(llm, SampleOutput, [])

    assert structured.invoke.call_count == 3
    assert sleeper.call_count == 2


def test_long_rate_limit_delay_not_retried(monkeypatch):
    from groq import RateLimitError

    llm = Mock()
    structured = llm.with_structured_output.return_value

    structured.invoke.side_effect = (
        create_rate_limit_error(120)
    )

    sleeper = Mock()

    monkeypatch.setattr("agent.llm.sleep", sleeper)

    with pytest.raises(RateLimitError):
        invoke_structured(llm, SampleOutput, [])

    assert structured.invoke.call_count == 1
    sleeper.assert_not_called()