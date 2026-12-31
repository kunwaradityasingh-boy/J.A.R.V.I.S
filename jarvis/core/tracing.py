"""OpenTelemetry-compatible JSON structured trace spans logged locally."""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class TraceSpan:
    trace_id: str
    span_id: str
    name: str
    start_time_ns: int
    end_time_ns: int = 0
    duration_ms: float = 0.0
    attributes: dict[str, Any] = field(default_factory=dict)

    def finish(self, **extra_attrs: Any) -> TraceSpan:
        self.end_time_ns = time.time_ns()
        self.duration_ms = round((self.end_time_ns - self.start_time_ns) / 1_000_000.0, 2)
        if extra_attrs:
            self.attributes.update(extra_attrs)
        return self


class RequestTracer:
    """Records per-request latency spans (STT, routing, RAG, tool, TTS) as JSONL."""

    def __init__(self, log_path: Path | str | None = None, trace_id: str | None = None):
        self.trace_id = trace_id or uuid.uuid4().hex
        self.log_path = Path(log_path) if log_path else None
        self.spans: list[TraceSpan] = []

    def start_span(self, name: str, **attributes: Any) -> TraceSpan:
        return TraceSpan(
            trace_id=self.trace_id,
            span_id=uuid.uuid4().hex[:16],
            name=name,
            start_time_ns=time.time_ns(),
            attributes=dict(attributes),
        )

    def record(self, span: TraceSpan, **extra_attrs: Any) -> TraceSpan:
        span.finish(**extra_attrs)
        self.spans.append(span)
        if self.log_path is not None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(asdict(span), ensure_ascii=False) + "\n")
        return span
