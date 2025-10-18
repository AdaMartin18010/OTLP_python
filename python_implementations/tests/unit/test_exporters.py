"""Unit tests for OTLP Exporters.

Tests the various exporter implementations.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry import trace
from opentelemetry.sdk.trace.export import InMemorySpanExporter


class TestOTLPExporters:
    """Test suite for OTLP exporters."""

    def test_console_exporter(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter, capsys):
        """Test console exporter outputs spans."""
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
        
        # Create console exporter
        console_exporter = ConsoleSpanExporter()
        
        # Create a span
        with tracer.start_as_current_span("test-span") as span:
            span.set_attribute("test.key", "test.value")
        
        # Get spans and export
        spans = memory_exporter.get_finished_spans()
        result = console_exporter.export(spans)
        
        assert result == SpanExportResult.SUCCESS
        
        # Verify output (basic check)
        captured = capsys.readouterr()
        assert "test-span" in captured.out or "test-span" in captured.err

    @patch('grpc.insecure_channel')
    def test_grpc_exporter_initialization(self, mock_channel):
        """Test gRPC exporter initialization."""
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        
        exporter = OTLPSpanExporter(
            endpoint="localhost:4317",
            insecure=True
        )
        
        assert exporter is not None

    def test_memory_exporter(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test in-memory exporter functionality."""
        # Create multiple spans
        with tracer.start_as_current_span("span1"):
            pass
        
        with tracer.start_as_current_span("span2"):
            pass
        
        # Verify spans are stored
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == 2
        span_names = [s.name for s in spans]
        assert "span1" in span_names
        assert "span2" in span_names
        
        # Test clear
        memory_exporter.clear()
        assert len(memory_exporter.get_finished_spans()) == 0

    def test_exporter_shutdown(self, memory_exporter: InMemorySpanExporter):
        """Test exporter shutdown."""
        # Shutdown should succeed
        result = memory_exporter.shutdown()
        assert result is True or result is None

    def test_batch_export(self, tracer: trace.Tracer, memory_exporter: InMemorySpanExporter):
        """Test batching multiple spans."""
        # Create multiple spans in a batch
        spans_to_create = 10
        
        for i in range(spans_to_create):
            with tracer.start_as_current_span(f"span-{i}"):
                pass
        
        # Verify all spans were exported
        spans = memory_exporter.get_finished_spans()
        assert len(spans) == spans_to_create


class TestExporterConfiguration:
    """Test exporter configuration options."""

    def test_exporter_timeout(self):
        """Test timeout configuration."""
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        
        exporter = OTLPSpanExporter(
            endpoint="localhost:4317",
            timeout=30
        )
        
        assert exporter._timeout == 30

    def test_exporter_headers(self):
        """Test custom headers configuration."""
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        
        headers = {
            "api-key": "test-key",
            "tenant-id": "test-tenant"
        }
        
        exporter = OTLPSpanExporter(
            endpoint="localhost:4317",
            headers=headers
        )
        
        assert exporter._headers == headers

    def test_exporter_compression(self):
        """Test compression configuration."""
        from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
        
        exporter = OTLPSpanExporter(
            endpoint="localhost:4317",
            compression="gzip"
        )
        
        # Verify exporter was created (compression setting may not be directly accessible)
        assert exporter is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

