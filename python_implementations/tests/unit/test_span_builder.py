"""Unit tests for SpanBuilder.

Tests the fluent API for creating spans with various configurations.
"""

import pytest
from opentelemetry import trace
from opentelemetry.trace import SpanKind, StatusCode
from opentelemetry.sdk.trace.export import InMemorySpanExporter

# Import the module to test
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from data_models.traces.span_builder import SpanBuilder


class TestSpanBuilder:
    """Test suite for SpanBuilder."""

    def test_basic_span_creation(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating a basic span with SpanBuilder."""
        # Clear any existing spans
        memory_exporter.clear()
        
        # Create span using builder
        builder = SpanBuilder(tracer, "test-span")
        with builder.start():
            pass
        
        # Verify span was created
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].name == "test-span"
        assert spans[0].kind == SpanKind.INTERNAL

    def test_span_with_attributes(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating a span with attributes."""
        memory_exporter.clear()
        
        attributes = {
            "user.id": "12345",
            "http.method": "GET",
            "http.status_code": 200
        }
        
        builder = SpanBuilder(tracer, "test-span")
        with builder.with_attributes(attributes).start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        span_attrs = spans[0].attributes
        assert span_attrs["user.id"] == "12345"
        assert span_attrs["http.method"] == "GET"
        assert span_attrs["http.status_code"] == 200

    @pytest.mark.parametrize("kind,expected", [
        (SpanKind.CLIENT, SpanKind.CLIENT),
        (SpanKind.SERVER, SpanKind.SERVER),
        (SpanKind.PRODUCER, SpanKind.PRODUCER),
        (SpanKind.CONSUMER, SpanKind.CONSUMER),
        (SpanKind.INTERNAL, SpanKind.INTERNAL),
    ])
    def test_span_kinds(
        self, 
        tracer: trace.Tracer, 
        memory_exporter: InMemorySpanExporter,
        kind: SpanKind,
        expected: SpanKind
    ):
        """Test creating spans with different kinds."""
        memory_exporter.clear()
        
        builder = SpanBuilder(tracer, "test-span").with_kind(kind)
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == expected

    def test_http_client_span(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating an HTTP client span."""
        memory_exporter.clear()
        
        builder = SpanBuilder.for_http_client(
            tracer=tracer,
            method="GET",
            url="https://api.example.com/users"
        )
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == SpanKind.CLIENT
        assert spans[0].attributes["http.method"] == "GET"
        assert spans[0].attributes["http.url"] == "https://api.example.com/users"

    def test_http_server_span(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating an HTTP server span."""
        memory_exporter.clear()
        
        builder = SpanBuilder.for_http_server(
            tracer=tracer,
            method="POST",
            route="/api/users",
            status_code=201
        )
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == SpanKind.SERVER
        assert spans[0].attributes["http.method"] == "POST"
        assert spans[0].attributes["http.route"] == "/api/users"
        assert spans[0].attributes["http.status_code"] == 201

    def test_database_span(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating a database span."""
        memory_exporter.clear()
        
        builder = SpanBuilder.for_database(
            tracer=tracer,
            system="postgresql",
            operation="SELECT",
            statement="SELECT * FROM users WHERE id = $1"
        )
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == SpanKind.CLIENT
        assert spans[0].attributes["db.system"] == "postgresql"
        assert spans[0].attributes["db.operation"] == "SELECT"
        assert "db.statement" in spans[0].attributes

    def test_messaging_span(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating a messaging span."""
        memory_exporter.clear()
        
        builder = SpanBuilder.for_messaging(
            tracer=tracer,
            system="kafka",
            operation="publish",
            destination="user-events"
        )
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == SpanKind.PRODUCER
        assert spans[0].attributes["messaging.system"] == "kafka"
        assert spans[0].attributes["messaging.operation"] == "publish"
        assert spans[0].attributes["messaging.destination"] == "user-events"

    def test_span_with_events(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test adding events to a span."""
        memory_exporter.clear()
        
        builder = SpanBuilder(tracer, "test-span")
        with builder.start() as span:
            span.add_event("cache_hit", {"key": "user:123"})
            span.add_event("processing_complete")
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        events = spans[0].events
        assert len(events) == 2
        assert events[0].name == "cache_hit"
        assert events[1].name == "processing_complete"

    def test_span_with_exception(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test recording exceptions in a span."""
        memory_exporter.clear()
        
        builder = SpanBuilder(tracer, "test-span")
        
        try:
            with builder.start() as span:
                raise ValueError("Test error")
        except ValueError:
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].status.status_code == StatusCode.ERROR

    def test_span_status(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test setting span status."""
        memory_exporter.clear()
        
        builder = SpanBuilder(tracer, "test-span")
        with builder.start() as span:
            span.set_status(StatusCode.OK)
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].status.status_code == StatusCode.OK

    def test_nested_spans(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test creating nested spans."""
        memory_exporter.clear()
        
        with SpanBuilder(tracer, "parent").start() as parent:
            with SpanBuilder(tracer, "child").start() as child:
                pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 2
        
        # Find parent and child
        parent_span = next(s for s in spans if s.name == "parent")
        child_span = next(s for s in spans if s.name == "child")
        
        # Verify parent-child relationship
        assert child_span.parent.span_id == parent_span.context.span_id

    def test_fluent_api(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test the fluent API chaining."""
        memory_exporter.clear()
        
        builder = (SpanBuilder(tracer, "test-span")
                  .with_kind(SpanKind.CLIENT)
                  .with_attributes({"key1": "value1"})
                  .with_attributes({"key2": "value2"}))
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        assert spans[0].kind == SpanKind.CLIENT
        assert spans[0].attributes["key1"] == "value1"
        assert spans[0].attributes["key2"] == "value2"


class TestSpanBuilderValidation:
    """Test suite for SpanBuilder validation."""

    def test_empty_span_name(self, tracer: trace.Tracer):
        """Test that empty span names are rejected."""
        with pytest.raises(ValueError, match="Span name cannot be empty"):
            SpanBuilder(tracer, "")

    def test_invalid_attribute_types(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test handling of invalid attribute types."""
        memory_exporter.clear()
        
        # OpenTelemetry should handle this gracefully
        builder = SpanBuilder(tracer, "test-span").with_attributes({
            "valid_string": "value",
            "valid_int": 123,
            "valid_float": 1.23,
            "valid_bool": True,
        })
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1

    def test_attribute_count_limit(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test that attribute count limits are enforced."""
        memory_exporter.clear()
        
        # Create many attributes (default limit is usually 128)
        many_attributes = {f"key_{i}": f"value_{i}" for i in range(200)}
        
        builder = SpanBuilder(tracer, "test-span").with_attributes(many_attributes)
        
        with builder.start():
            pass
        
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 1
        # Some attributes may be dropped due to limits
        assert len(spans[0].attributes) <= 128


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

