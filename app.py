# Provides the Streamlit interface for the AI Outreach Agent.

from time import perf_counter
from urllib.parse import urlparse

import streamlit as st
from groq import RateLimitError

from agent.graph import graph
from agent.metrics import MetricsCollector
from agent.budget import token_budget, TokenBudgetExceeded
from tools.security import validate_public_url, UnsafeURLError


st.set_page_config(
    page_title="AI Outreach Agent",
    page_icon="🎯",
    layout="wide"
)

st.title("AI Outreach Agent")
st.caption(
    "AI-powered company intelligence, lead qualification "
    "and personalized outreach."
)
st.divider()

with st.sidebar:
    st.header("Configuration")

    with st.form("outreach_form"):
        company_url = st.text_input(
            "Company website",
            placeholder="https://www.allbirds.com",
            max_chars=2048
        )

        product_name = st.text_input(
            "Product name",
            placeholder="StoreScore",
            max_chars=100
        )

        product_description = st.text_area(
            "Product description",
            placeholder="Describe your product and its target customers...",
            height=180,
            max_chars=2000
        )
        
        run_budget = st.number_input(
            "Token budget",
            min_value=5000,
            max_value=30000,
            value=15000,
            step=1000,
            help="Soft token budget with automatic pre-call safeguards."
        )
        submitted = st.form_submit_button(
            "Analyze Lead",
            use_container_width=True,
            type="primary"
        )

    st.divider()
    st.caption("Powered by LangGraph, Groq and Tavily")


if submitted:
    st.session_state.pop("result", None)
    st.session_state.pop("partial_result", None)
    st.session_state.pop("latency", None)
    st.session_state.pop("metrics", None)

    if not all([
        company_url.strip(),
        product_name.strip(),
        product_description.strip()
    ]):
        st.error("Please fill in all fields.")

    else:
        initial_state = {
            "company_url": company_url.strip(),
            "product_name": product_name.strip(),
            "product_description": product_description.strip(),
            "retry_count": 0
        }
        try:
            validate_public_url(company_url.strip())

        except UnsafeURLError as error:
            st.error(f"Invalid website URL: {error}")
            st.stop()

        collector = MetricsCollector()
        start = perf_counter()

        result = initial_state.copy()

        workflow_labels = {
            "research_company": "Company research completed",
            "qualify_lead": "Lead qualification completed",
            "generate_outreach": "Outreach email generated",
            "validate_outreach": "Email validation completed",
            "increment_retry": "Regenerating outreach email",
            "flag_invalid": "Maximum validation retries reached"
        }

        with st.status(
            "Analyzing lead...",
            expanded=True
        ) as status:

            try:
                with token_budget(
                    collector,
                    run_budget,
                    reserve=3000
                ):
                    for update in graph.stream(
                        initial_state,
                        config={"callbacks": [collector]},
                        stream_mode="updates"
                    ):
                        for node, output in update.items():
                            if isinstance(output, dict):
                                result.update(output)

                            st.write(
                                workflow_labels.get(
                                    node,
                                    node.replace("_", " ").title()
                                )
                            )

                st.session_state["result"] = result

                status.update(
                    label="Analysis completed",
                    state="complete",
                    expanded=False
                )

            except TokenBudgetExceeded:
                status.update(
                    label="Token budget safeguard triggered",
                    state="error"
                )

                st.warning(
                    "The analysis stopped because the remaining "
                    "token budget or usage information was insufficient."
                )

            except RateLimitError:
                status.update(
                    label="API rate limit reached",
                    state="error"
                )

                st.warning(
                    "Groq's API rate limit has been reached. "
                    "Try again when your quota becomes available."
                )

            except Exception:
                status.update(
                    label="Analysis failed",
                    state="error"
                )

                st.error(
                    "Check your inputs, internet connection "
                    "and API configuration."
                )

            finally:
                st.session_state["latency"] = (
                    perf_counter() - start
                )

                st.session_state["metrics"] = (
                    collector.summary()
                )

                st.session_state["partial_result"] = result


if "result" not in st.session_state:
    partial = st.session_state.get("partial_result")

    if partial is not None:
        st.warning("Analysis stopped before completion.")

        research = partial.get("research")
        qualification = partial.get("qualification")
        metrics = st.session_state.get("metrics", {})

        st.subheader("Partial Results")

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Tokens Used",
            f"{metrics.get('total_tokens', 0):,}"
        )

        col2.metric(
            "Execution Time",
            f"{st.session_state.get('latency', 0):.2f}s"
        )

        col3.metric(
            "LLM Calls",
            metrics.get("llm_calls", 0)
        )

        if research:
            st.subheader(research.company_name)
            st.write("**Industry:**", research.industry)
            st.write(research.description)

        if qualification:
            st.subheader("Lead Qualification")

            st.metric(
                "Lead Score",
                f"{qualification.score}/100"
            )

            st.write(
                "Decision:",
                qualification.decision.replace("_", " ").title()
            )

            st.write(qualification.reasoning)

        st.info(
            "Completed stages have been preserved. "
            "No unvalidated email is available for download."
        )

    elif not submitted:
        st.subheader("From company URL to personalized outreach")

        st.write(
            "Enter a company website and your product details "
            "to generate research-backed outreach."
        )

        col1, col2 = st.columns(2)

        with col1:
            with st.container(border=True):
                st.subheader("01. Research")
                st.write(
                    "Gather company information through web "
                    "scraping and intelligent search."
                )

            with st.container(border=True):
                st.subheader("03. Personalize")
                st.write(
                    "Generate tailored outreach using "
                    "company-specific evidence."
                )

        with col2:
            with st.container(border=True):
                st.subheader("02. Qualify")
                st.write(
                    "Evaluate company fit against your "
                    "product's target customer profile."
                )

            with st.container(border=True):
                st.subheader("04. Validate")
                st.write(
                    "Check email formatting and factual "
                    "grounding before approval."
                )

        st.divider()

        st.subheader("Built for reliable execution")

        col1, col2, col3 = st.columns(3)

        col1.metric("Offline Tests Passed", "68/68")
        col2.metric("Workflow Nodes", "6")
        col3.metric("Retrieval Tools", "2")

        st.caption(
            "Parallel retrieval, research caching, structured "
            "outputs, citation filtering and token safeguards."
        )

    st.stop()


result = st.session_state["result"]

research = result["research"]
qualification = result["qualification"]
validation = result.get("validation")


st.header(research.company_name)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Lead Score", f"{qualification.score}/100")
col2.metric("Latency", f"{st.session_state['latency']:.2f}s")
col3.metric("Retries", result.get("retry_count", 0))
col4.metric("Evidence Claims", len(research.evidence))


if qualification.decision == "qualified":
    st.success("Qualified Lead")

elif qualification.decision == "not_qualified":
    st.warning("Lead Not Qualified")

else:
    st.warning("Insufficient Evidence")


research_tab, qualification_tab, outreach_tab, validation_tab, performance_tab = st.tabs([
    "Company Research",
    "Lead Qualification",
    "Outreach Email",
    "Validation",
    "Performance"
])


with research_tab:
    st.subheader("Company Overview")

    st.write("**Industry:**", research.industry)
    st.text(research.description)

    st.subheader("Products and Services")

    for item in research.products_services:
        st.text(f"• {item}")

    st.subheader("Potential Business Needs")

    for need in research.potential_needs:
        st.text(f"• {need}")

    st.subheader("Supporting Evidence")

    for index, evidence in enumerate(research.evidence, start=1):
        with st.expander(f"Source {index}"):
            st.text(evidence.claim)

            source = urlparse(evidence.source_url)

            if source.scheme in ("http", "https") and source.hostname:
                st.link_button("View Source", evidence.source_url)
            else:
                st.text(evidence.source_url)


with qualification_tab:
    st.subheader("Qualification Score")

    st.progress(qualification.score / 100)

    st.subheader("Reasoning")
    st.text(qualification.reasoning)

    st.subheader("Personalization Points")

    if qualification.personalization_points:
        for point in qualification.personalization_points:
            st.text(f"• {point}")
    else:
        st.info("No personalization points available.")


with outreach_tab:
    if qualification.decision != "qualified":
        st.info("Outreach is only generated for qualified leads.")

    elif validation and validation.is_valid and "outreach" in result:
        outreach = result["outreach"]

        st.subheader("Subject")
        st.code(outreach.subject, language=None)

        st.subheader("Email Body")
        st.code(
            outreach.body,
            language=None,
            wrap_lines=True
        )

        st.caption(f"Word count: {len(outreach.body.split())}")

        st.download_button(
            "Download Email",
            data=f"Subject: {outreach.subject}\n\n{outreach.body}",
            file_name="outreach_email.txt",
            mime="text/plain"
        )

    else:
        st.warning("No validated email available.")


with validation_tab:
    if validation:
        if validation.is_valid:
            st.success("Email passed validation.")
        else:
            st.error("Email failed validation.")

        for issue in validation.issues:
            st.text(f"• {issue}")

    else:
        st.info("Validation was skipped.")

    st.subheader("Execution Errors")

    errors = result.get("errors", [])

    if errors:
        for error in errors:
            st.text(error)
    else:
        st.success("No execution errors recorded.")
        
        
with performance_tab:
    st.subheader("Token Usage")

    metrics = st.session_state.get("metrics", {})

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Input Tokens",
        f"{metrics.get('input_tokens', 0):,}"
    )

    col2.metric(
        "Output Tokens",
        f"{metrics.get('output_tokens', 0):,}"
    )

    col3.metric(
        "Total Tokens",
        f"{metrics.get('total_tokens', 0):,}"
    )

    st.divider()
    st.subheader("Execution Statistics")

    col1, col2, col3 = st.columns(3)

    col1.metric("LLM Calls", metrics.get("llm_calls", 0))
    col2.metric("Failed Calls", metrics.get("failed_llm_calls", 0))
    col3.metric("Retries", result.get("retry_count", 0))

    st.divider()
    st.subheader("Node-Level Latency")

    node_latency = metrics.get("node_latency", {})

    if node_latency:
        total_latency = st.session_state["latency"]

        for node, duration in node_latency.items():
            st.write(
                f"{node.replace('_', ' ').title()}: "
                f"{duration:.3f}s"
            )

            st.progress(
                min(duration / total_latency, 1.0)
                if total_latency > 0 else 0.0
            )
    else:
        st.info("No node timing data available.")

    st.caption(
        f"Token usage reported for "
        f"{metrics.get('usage_records', 0)} of "
        f"{metrics.get('llm_calls', 0)} LLM calls."
    )