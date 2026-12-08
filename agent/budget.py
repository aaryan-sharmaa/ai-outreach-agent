# Controls LLM token budgets during benchmark execution.

from contextlib import contextmanager
from contextvars import ContextVar


class TokenBudgetExceeded(RuntimeError):
    pass


active_budget = ContextVar(
    "active_budget",
    default=None
)


@contextmanager
def token_budget(collector, budget, reserve=3000):
    context = active_budget.set({
        "collector": collector,
        "budget": budget,
        "reserve": reserve
    })

    try:
        yield
    finally:
        active_budget.reset(context)


def check_token_budget():
    context = active_budget.get()

    if context is None:
        return

    metrics = context["collector"].summary()

    used = metrics["total_tokens"]
    budget = context["budget"]
    reserve = context["reserve"]

    accounted_calls = (
        metrics["usage_records"]
        + metrics.get("rate_limit_errors", 0)
    )

    if metrics["llm_calls"] != accounted_calls:
        raise TokenBudgetExceeded(
            "Token usage information is incomplete."
        )

    if used + reserve > budget:
        raise TokenBudgetExceeded(
            f"Remaining token budget is insufficient. "
            f"Used: {used}, Budget: {budget}, "
            f"Required reserve: {reserve}."
        )