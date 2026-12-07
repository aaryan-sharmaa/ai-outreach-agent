# Connects the agent nodes and manages conditional routing and retries.

from langgraph.graph import StateGraph, START, END

from agent.state import OutreachState
from agent.nodes import (
    research_company,
    qualify_lead,
    generate_outreach,
    validate_outreach
)

MAX_RETRIES = 2


def route_qualification(state: OutreachState) -> str:
    if state["qualification"].decision == "qualified":
        return "generate_outreach"

    return END


def route_validation(state: OutreachState) -> str:
    if state["validation"].is_valid:
        return END

    if state.get("retry_count", 0) < MAX_RETRIES:
        return "increment_retry"

    return "flag_invalid"


def increment_retry(state: OutreachState) -> dict:
    return {
        "retry_count": state.get("retry_count", 0) + 1
    }


def flag_invalid(state: OutreachState) -> dict:
    return {
        "errors": state.get("errors", []) + [
            "Email validation failed after maximum retries."
        ]
    }


def build_graph(
    research_node=research_company,
    qualification_node=qualify_lead,
    outreach_node=generate_outreach,
    validation_node=validate_outreach
):
    builder = StateGraph(OutreachState)

    builder.add_node("research_company", research_node)
    builder.add_node("qualify_lead", qualification_node)
    builder.add_node("generate_outreach", outreach_node)
    builder.add_node("validate_outreach", validation_node)
    builder.add_node("increment_retry", increment_retry)
    builder.add_node("flag_invalid", flag_invalid)

    builder.add_edge(START, "research_company")
    builder.add_edge("research_company", "qualify_lead")

    builder.add_conditional_edges(
        "qualify_lead",
        route_qualification,
        {
            "generate_outreach": "generate_outreach",
            END: END
        }
    )

    builder.add_edge("generate_outreach", "validate_outreach")

    builder.add_conditional_edges(
        "validate_outreach",
        route_validation,
        {
            "increment_retry": "increment_retry",
            "flag_invalid": "flag_invalid",
            END: END
        }
    )

    builder.add_edge("increment_retry", "generate_outreach")
    builder.add_edge("flag_invalid", END)

    return builder.compile()


graph = build_graph()