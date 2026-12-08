"""Metrics collector: token usage, latency, retrieval stats."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any


@dataclass
class RequestMetrics:
    """Metrics for a single agent request."""

    execution_id: str = ""
    total_duration_ms: float = 0
    llm_calls: int = 0
    total_tokens: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    retrieval_chunks: int = 0
    tools_invoked: int = 0
    tools_succeeded: int = 0
    tools_failed: int = 0
    node_durations: dict[str, float] = field(default_factory=dict)


class MetricsCollector:
    """Collect and aggregate metrics for agent executions."""

    def __init__(self) -> None:
        self._current: RequestMetrics | None = None
        self._history: list[RequestMetrics] = []
        self._start_time: float = 0

    def start_request(self, execution_id: str) -> RequestMetrics:
        self._current = RequestMetrics(execution_id=execution_id)
        self._start_time = time.perf_counter()
        return self._current

    def end_request(self) -> RequestMetrics | None:
        if self._current:
            self._current.total_duration_ms = (time.perf_counter() - self._start_time) * 1000
            self._history.append(self._current)
            result = self._current
            self._current = None
            return result
        return None

    def record_llm_usage(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        if self._current:
            self._current.llm_calls += 1
            self._current.prompt_tokens += prompt_tokens
            self._current.completion_tokens += completion_tokens
            self._current.total_tokens += prompt_tokens + completion_tokens

    def record_retrieval(self, chunk_count: int) -> None:
        if self._current:
            self._current.retrieval_chunks += chunk_count

    def record_tool_execution(self, tool_name: str, success: bool, duration_ms: float = 0) -> None:
        if self._current:
            self._current.tools_invoked += 1
            if success:
                self._current.tools_succeeded += 1
            else:
                self._current.tools_failed += 1

    def record_node_duration(self, node_name: str, duration_ms: float) -> None:
        if self._current:
            self._current.node_durations[node_name] = duration_ms

    def get_summary(self) -> dict[str, Any]:
        """Get aggregate metrics summary."""
        if not self._history:
            return {"total_requests": 0}
        total = len(self._history)
        avg_duration = sum(m.total_duration_ms for m in self._history) / total
        total_tokens = sum(m.total_tokens for m in self._history)
        return {
            "total_requests": total,
            "avg_duration_ms": round(avg_duration, 2),
            "total_tokens": total_tokens,
            "total_tool_calls": sum(m.tools_invoked for m in self._history),
        }
