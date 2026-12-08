
# AI Outreach Agent

A LangGraph-based agent for automated company research, lead qualification, and personalized email generation.

The system combines website extraction, web search, structured LLM outputs, and conditional workflows to generate research-backed outreach emails. Generated emails undergo formatting and factual validation before being made available for use.

## Features

- Company research using website scraping and Tavily search.
- Concurrent execution of independent retrieval tools.
- Lead qualification based on a product's target customer profile.
- Evidence-based outreach generation with source-linked research.
- Deterministic formatting checks and LLM-based factual validation.
- Conditional routing and bounded email regeneration.
- Versioned research caching with automatic expiration.
- Token budget safeguards and API failure handling.
- Partial result preservation during failed executions.
- Execution metrics and optional LangSmith tracing.
- Streamlit interface for running and inspecting the workflow.

## Application

### Company Research

![Company Research](docs/screenshots/research.png)

### Lead Qualification

![Lead Qualification](docs/screenshots/qualification.png)

### Execution Metrics

![Execution Metrics](docs/screenshots/performance.png)

## Architecture

The application uses a state-based LangGraph workflow. Each node handles a distinct responsibility, with conditional edges controlling execution based on qualification and validation results.

```mermaid
flowchart TD
    A[Company URL and Product Details] --> B[Research]

    B --> C{Cache Available}
    C -->|Yes| D[Load Cached Research]
    C -->|No| E[Parallel Retrieval]

    E --> F[Website Scraper]
    E --> G[Tavily Search]

    F --> H[Structured Research]
    G --> H

    H --> I[Citation Filtering]
    I --> J[Save Cache]
    J --> K[Lead Qualification]

    D --> K

    K --> L{Qualified}
    L -->|No| M[Return Results]
    L -->|Yes| N[Generate Outreach]

    N --> O[Validate Email]
    O --> P{Validation Passed}

    P -->|Yes| M
    P -->|No| Q{Retries Available}

    Q -->|Yes| N
    Q -->|No| R[Flag Invalid Email]
    R --> M
```

### Workflow

| Node | Responsibility |
|---|---|
| `research_company` | Retrieves company information, generates structured research, filters citations, and manages caching. |
| `qualify_lead` | Evaluates company fit against the supplied product and target customer profile. |
| `generate_outreach` | Generates a personalized email using company research and qualification results. |
| `validate_outreach` | Checks email formatting, factual grounding, and unsupported claims. |
| `increment_retry` | Tracks regeneration attempts following unsuccessful validation. |
| `flag_invalid` | Records validation failure after the maximum number of retries. |

Unqualified leads bypass outreach generation. Invalid emails can be regenerated up to two times after the initial attempt.

## Tech Stack

| Component | Technology |
|---|---|
| Language | Python 3.11 |
| Agent orchestration | LangGraph |
| LLM integration | LangChain |
| Model | GPT-OSS 20B via Groq |
| Web search | Tavily |
| Website extraction | Requests, BeautifulSoup |
| Structured outputs | Pydantic |
| Concurrency | ThreadPoolExecutor |
| Caching | JSON, SHA-256 |
| Observability | LangSmith |
| Interface | Streamlit |
| Testing | Pytest |

## Project Structure

```text
ai-outreach-agent/
├── agent/
│   ├── budget.py
│   ├── cache.py
│   ├── citations.py
│   ├── graph.py
│   ├── llm.py
│   ├── metrics.py
│   ├── nodes.py
│   ├── prompts.py
│   ├── schemas.py
│   ├── state.py
│   └── validators.py
├── tools/
│   ├── scraper.py
│   ├── search.py
│   └── security.py
├── evaluation/
│   ├── data/
│   ├── benchmark.py
│   ├── citation_benchmark.py
│   ├── faithfulness_benchmark.py
│   ├── qualification_benchmark.py
│   ├── retrieval_benchmark.py
│   └── validation_benchmark.py
├── tests/
├── .streamlit/
│   └── config.toml
├── .env.example
├── .gitignore
├── app.py
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.11
- Groq API key
- Tavily API key
- LangSmith API key (optional)

### Installation

Clone the repository:

```bash
git clone https://github.com/aaryan-sharmaa/ai-outreach-agent.git
cd ai-outreach-agent
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate the environment on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

On Linux or macOS:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

### Configuration

Create a `.env` file in the project root using `.env.example` as a template.

```env
GROQ_API_KEY=
GROQ_MODEL=openai/gpt-oss-20b

TAVILY_API_KEY=

LANGSMITH_TRACING=false
LANGSMITH_API_KEY=
LANGSMITH_PROJECT=ai-outreach-agent
```

Groq and Tavily credentials are required for live execution. LangSmith tracing can be enabled for inspecting workflow execution and model calls.

### Running the Application

```bash
python -m streamlit run app.py
```

The application is available locally at `http://localhost:8501`.

## Usage

Provide the following inputs through the Streamlit interface:

| Input | Description |
|---|---|
| Company website | Public URL of the company being evaluated. |
| Product name | Name of the product being offered. |
| Product description | Product capabilities and target customer profile. |
| Token budget | Soft token limit for the execution. |

The application returns structured company research, supporting evidence, qualification results, email validation results, and execution metrics.

For qualified leads, the workflow attempts to generate personalized outreach. Emails are available for download only after passing validation.

The application generates drafts and does not automatically send emails.

## Performance

The workflow uses parallel retrieval, research caching, prompt optimization, conditional execution, and stage-specific reasoning configurations to reduce unnecessary model calls and execution latency.

### Workflow Benchmark

Before-and-after comparison using Allbirds with uncached company research:

| Metric | Baseline | Optimized | Reduction |
|---|---:|---:|---:|
| Token consumption | 18,750 | 7,805 | 58.37% |
| Execution latency | 81.907s | 6.855s | 91.63% |
| Email regeneration attempts | 2 | 0 | 100% |

### Retrieval Benchmark

Sequential and parallel retrieval measured across six companies:

| Metric | Sequential | Parallel |
|---|---:|---:|
| Average latency | 1.666s | 1.006s |
| Speedup | 1x | 1.66x |

### Research Caching

Cold-cache and warm-cache comparison for research and qualification:

| Metric | Cold Cache | Warm Cache |
|---|---:|---:|
| Tokens | 6,475 | 1,869 |
| Latency | 5.07s | 1.57s |

Caching reduced token consumption by 71.14% in this comparison.

These measurements are preliminary development benchmarks based on small samples. Results may vary with network conditions, model behavior, provider latency, and input complexity.

## Evaluation

Evaluation scripts are provided in the `evaluation/` directory.

| Evaluation | Scope |
|---|---|
| Full workflow | Qualification accuracy, validation, reliability, latency, and token usage. |
| Qualification | Lead classification against development-defined labels. |
| Retrieval | Sequential versus parallel retrieval performance. |
| Validation | Detection of unsupported claims and product capabilities. |
| Citations | Source traceability of generated research claims. |
| Faithfulness | Semantic support of claims against retrieved content. |

### Results

| Metric | Result |
|---|---:|
| Baseline qualification accuracy among completed workflows | 90% (9/10) |
| Baseline workflow completion rate | 83.33% (10/12) |
| Controlled email validation cases | 6/6 |
| Historical citation traceability | 90.91% (30/33) |
| Strict faithfulness among traceable claims | 83.33% (25/30) |

Qualification labels were defined during development. Citation faithfulness was evaluated using an LLM-based judge on historical research snapshots.

A complete post-optimization benchmark remains pending following an API rate-limit interruption.

### Running Benchmarks

```bash
python -m evaluation.benchmark --offset 0 --limit 2 --budget 15000 --reserve 7000
```

Reports are saved locally in `evaluation/results/`.

Live evaluation requires API credentials and consumes model tokens.

## Reliability and Observability

The workflow implements:

- Typed state and Pydantic-based structured outputs.
- Bounded structured-output and email regeneration retries.
- Independent handling of retrieval failures.
- Versioned research caching with a 24-hour TTL.
- Budget checks before structured LLM invocations.
- Rate-limit handling and partial result preservation.
- Incremental benchmark report persistence.
- Bounded rate-limit retries using provider-supplied retry delays.
- Feedback-based email regeneration using previous drafts and validation issues.

Execution metrics include input and output tokens, total LLM calls, failed calls, token reporting coverage, workflow latency, and node-level execution times.

The token budget is a soft safeguard based on reported usage and a pre-call reserve, rather than a guaranteed upper limit.

## Testing

The project includes 68 passing offline tests covering caching, workflow routing, retrieval, citation filtering, structured outputs, benchmark execution, token safeguards, and security.

Run the offline test suite:

```bash
python -m pytest tests/test_cache.py tests/test_retries.py tests/test_validation.py tests/test_retrieval.py tests/test_parallel_retrieval.py tests/test_citations.py tests/test_benchmark.py tests/test_llm.py tests/test_budget.py tests/test_security.py tests/test_regeneration.py -q
```

Expected result:

```text
68 passed
```

Other test scripts may require live API access.

## Security

Application-level protections include public URL validation, private IP address blocking, redirect validation, request timeouts, response size restrictions, content-type validation, and input length limits.

API credentials are managed through environment variables and excluded from version control.

The application binds to localhost by default. Unrestricted public deployment requires additional network-level SSRF protection, authentication, and API abuse controls.

## Limitations

- Website extraction is limited to accessible HTML content.
- LLM-based validation may miss unsupported factual claims.
- Citation traceability does not guarantee semantic correctness.
- Evaluation datasets are limited in size.
- Token usage can exceed the configured soft budget.
- External API rate limits may interrupt execution.
- DNS rebinding risks are not fully mitigated by application-level URL validation.
- Persistent workflow checkpointing is not currently implemented.
- Generated outreach requires human review before use, even after automated validation.
