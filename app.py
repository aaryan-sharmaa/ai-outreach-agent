# Provides the Streamlit interface for the AI Outreach Agent.

from time import perf_counter
from urllib.parse import urlparse

import streamlit as st

from agent.graph import graph
from agent.metrics import MetricsCollector


st.set_page_config(
    page_title="AI Outreach Agent",
    page_icon="🎯",
    layout="wide"
)

st.title("AI Outreach Agent")
st.caption("Research companies, qualify leads and generate personalized outreach.")

with st.sidebar:
    st.header("Configuration")

    with st.form("outreach_form"):
        company_url = st.text_input(
            "Company website",
            placeholder="https://www.allbirds.com"
        )

        product_name = st.text_input(
            "Product name",
            placeholder="StoreScore"
        )

        product_description = st.text_area(
            "Product description",
            placeholder="Describe your product and its target customers...",
            height=180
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
    st.session_state.pop("latency", None)
    st.session_state.pop("metrics", None)

    parsed_url = urlparse(company_url.strip())

    if not all([
        company_url.strip(),
        product_name.strip(),
        product_description.strip()
    ]):
        st.error("Please fill in all fields.")

    elif parsed_url.scheme not in ("http", "https") or not parsed_url.hostname:
        st.error("Please enter a valid website URL.")

    else:
        initial_state = {
            "company_url": company_url.strip(),
            "product_name": product_name.strip(),
            "product_description": product_description.strip(),
            "retry_count": 0
        }

        try:
            with st.spinner("Researching company and analyzing lead..."):
                collector = MetricsCollector()

                start = perf_counter()

                result = graph.invoke(
                    initial_state,
                    config={"callbacks": [collector]}
                )

                st.session_state["latency"] = perf_counter() - start
                st.session_state["result"] = result
                st.session_state["metrics"] = collector.summary()

        except Exception:
            st.error("Analysis failed. Please check your inputs and API configuration.")


if "result" not in st.session_state:
    st.info("Enter company and product information to begin.")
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