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