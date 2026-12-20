"""OpenTelemetry tracing setup.

Initializes a tracer provider with OTLP exporter. Provides a
get_tracer() helper for creating spans across agents. One parent
trace should span all agents in a conversation turn.
"""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from salesagent.core.config import settings

_tracer_provider: TracerProvider | None = None


def init_tracing() -> None:
    """Initialize the OpenTelemetry tracer provider."""
    global _tracer_provider

    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": "0.1.0",
        }
    )

    provider = TracerProvider(resource=resource)

    exporter = OTLPSpanExporter(
        endpoint=settings.otel_exporter_otlp_endpoint,
    )
    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)

    trace.set_tracer_provider(provider)
    _tracer_provider = provider


def get_tracer(name: str = "salesagent") -> trace.Tracer:
    """Return a tracer for the given instrumenting library name."""
    return trace.get_tracer(name)
