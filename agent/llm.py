# Manages structured LLM responses and retries failed outputs.

from groq import BadRequestError
from pydantic import ValidationError
from langchain_core.exceptions import OutputParserException

from agent.budget import check_token_budget


def invoke_structured(llm, schema, messages, max_retries=1):
    structured_llm = llm.with_structured_output(
        schema,
        method="json_mode"
    )

    for attempt in range(max_retries + 1):
        check_token_budget()

        try:
            return structured_llm.invoke(messages)

        except (OutputParserException, ValidationError):
            if attempt == max_retries:
                raise

        except BadRequestError as error:
            if error.code not in (
                "tool_use_failed",
                "json_validate_failed"
            ):
                raise

            if attempt == max_retries:
                raise