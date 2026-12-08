# Manages structured LLM responses and bounded retries.

from math import isfinite
from time import sleep

from groq import BadRequestError, RateLimitError
from pydantic import ValidationError
from langchain_core.exceptions import OutputParserException

from agent.budget import check_token_budget


MAX_RETRY_DELAY = 60


def get_retry_delay(error):
    headers = error.response.headers

    try:
        delay = float(headers.get("retry-after"))

    except (TypeError, ValueError):
        return None

    if not isfinite(delay):
        return None

    if delay < 0 or delay + 1 > MAX_RETRY_DELAY:
        return None

    return delay + 1


def invoke_structured(
    llm,
    schema,
    messages,
    max_retries=1,
    max_rate_retries=2
):
    structured_llm = llm.with_structured_output(
        schema,
        method="json_mode"
    )

    structured_retries = 0
    rate_retries = 0

    while True:
        check_token_budget()

        try:
            return structured_llm.invoke(messages)

        except RateLimitError as error:
            if rate_retries >= max_rate_retries:
                raise

            delay = get_retry_delay(error)

            if delay is None:
                raise

            rate_retries += 1

            sleep(delay)

        except (OutputParserException, ValidationError):
            if structured_retries >= max_retries:
                raise

            structured_retries += 1

        except BadRequestError as error:
            if error.code not in (
                "tool_use_failed",
                "json_validate_failed"
            ):
                raise

            if structured_retries >= max_retries:
                raise

            structured_retries += 1