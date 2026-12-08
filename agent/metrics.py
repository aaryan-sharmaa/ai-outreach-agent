# Collects token usage, LLM calls and node-level execution times.

from time import perf_counter
from groq import RateLimitError
from threading import Lock

from langchain_core.callbacks import BaseCallbackHandler


class MetricsCollector(BaseCallbackHandler):

    def __init__(self):
        self.input_tokens = 0
        self.output_tokens = 0
        self.total_tokens = 0
        self.llm_calls = 0
        self.failed_llm_calls = 0
        self.rate_limit_errors = 0
        self.usage_records = 0

        self.node_times = {}
        self.active_nodes = {}
        self.lock = Lock()

    def on_llm_end(self, response, **kwargs):
        with self.lock:
            self.llm_calls += 1

            for generations in response.generations:
                if not generations:
                    continue

                message = getattr(generations[0], "message", None)
                usage = getattr(message, "usage_metadata", None)

                if usage:
                    self.usage_records += 1
                    self.input_tokens += usage.get("input_tokens", 0)
                    self.output_tokens += usage.get("output_tokens", 0)
                    self.total_tokens += usage.get("total_tokens", 0)

    def on_llm_error(self, error, **kwargs):
        with self.lock:
            self.llm_calls += 1
            self.failed_llm_calls += 1

            if isinstance(error, RateLimitError):
                self.rate_limit_errors += 1

    def on_chain_start(
        self,
        serialized,
        inputs,
        *,
        run_id,
        metadata=None,
        **kwargs
    ):
        node = (metadata or {}).get("langgraph_node")
        name = kwargs.get("name")

        if node and name == node:
            with self.lock:
                self.active_nodes[run_id] = (
                    node,
                    perf_counter()
                )

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        self.finish_node(run_id)

    def on_chain_error(self, error, *, run_id, **kwargs):
        self.finish_node(run_id)

    def finish_node(self, run_id):
        with self.lock:
            if run_id not in self.active_nodes:
                return

            node, start = self.active_nodes.pop(run_id)
            duration = perf_counter() - start

            self.node_times[node] = (
                self.node_times.get(node, 0) + duration
            )

    def summary(self):
        with self.lock:
            return {
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "total_tokens": self.total_tokens,
                "llm_calls": self.llm_calls,
                "failed_llm_calls": self.failed_llm_calls,
                "rate_limit_errors": self.rate_limit_errors,
                "usage_records": self.usage_records,
                "node_latency": {
                    node: round(duration, 3)
                    for node, duration in self.node_times.items()
                }
            }