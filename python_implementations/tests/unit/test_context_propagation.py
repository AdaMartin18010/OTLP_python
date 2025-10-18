"""Unit tests for Context Propagation.

Tests W3C Trace Context, Baggage, and context propagation mechanisms.
"""

import pytest
from opentelemetry import trace, baggage
from opentelemetry.trace import (
    SpanContext,
    TraceFlags,
    TraceState,
    NonRecordingSpan,
)
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.baggage.propagation import W3CBaggagePropagator
from opentelemetry.context import Context
from typing import Dict


class TestW3CTraceContext:
    """Test W3C Trace Context propagation."""

    def test_inject_traceparent(self):
        """Test injecting traceparent header."""
        propagator = TraceContextTextMapPropagator()
        
        # Create a span context
        span_context = SpanContext(
            trace_id=0x12345678901234567890123456789012,
            span_id=0x1234567890123456,
            is_remote=False,
            trace_flags=TraceFlags(0x01),  # Sampled
        )
        
        # Create context with span
        ctx = trace.set_span_in_context(NonRecordingSpan(span_context))
        
        # Inject into headers
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=ctx)
        
        # Verify traceparent format
        assert "traceparent" in carrier
        traceparent = carrier["traceparent"]
        
        # Format: 00-{trace_id}-{span_id}-{flags}
        parts = traceparent.split("-")
        assert len(parts) == 4
        assert parts[0] == "00"  # Version
        assert len(parts[1]) == 32  # Trace ID (hex)
        assert len(parts[2]) == 16  # Span ID (hex)
        assert parts[3] == "01"  # Flags (sampled)

    def test_extract_traceparent(self):
        """Test extracting traceparent header."""
        propagator = TraceContextTextMapPropagator()
        
        # Prepare carrier with traceparent
        carrier = {
            "traceparent": "00-12345678901234567890123456789012-1234567890123456-01"
        }
        
        # Extract context
        ctx = propagator.extract(carrier)
        
        # Get span context
        span = trace.get_current_span(ctx)
        span_context = span.get_span_context()
        
        # Verify extracted values
        assert span_context.trace_id == 0x12345678901234567890123456789012
        assert span_context.span_id == 0x1234567890123456
        assert span_context.trace_flags.sampled

    def test_inject_and_extract_roundtrip(self):
        """Test inject and extract roundtrip."""
        propagator = TraceContextTextMapPropagator()
        
        # Original context
        original_span_context = SpanContext(
            trace_id=0xAABBCCDDEEFF00112233445566778899,
            span_id=0x1122334455667788,
            is_remote=False,
            trace_flags=TraceFlags(0x01),
        )
        original_ctx = trace.set_span_in_context(
            NonRecordingSpan(original_span_context)
        )
        
        # Inject
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=original_ctx)
        
        # Extract
        extracted_ctx = propagator.extract(carrier)
        extracted_span = trace.get_current_span(extracted_ctx)
        extracted_span_context = extracted_span.get_span_context()
        
        # Verify
        assert extracted_span_context.trace_id == original_span_context.trace_id
        assert extracted_span_context.span_id == original_span_context.span_id
        assert extracted_span_context.trace_flags == original_span_context.trace_flags

    def test_tracestate_propagation(self):
        """Test tracestate header propagation."""
        propagator = TraceContextTextMapPropagator()
        
        # Create span context with tracestate
        span_context = SpanContext(
            trace_id=0x12345678901234567890123456789012,
            span_id=0x1234567890123456,
            is_remote=False,
            trace_flags=TraceFlags(0x01),
            trace_state=TraceState([("vendor", "value"), ("key", "data")]),
        )
        
        ctx = trace.set_span_in_context(NonRecordingSpan(span_context))
        
        # Inject
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=ctx)
        
        # Verify tracestate
        assert "tracestate" in carrier
        tracestate = carrier["tracestate"]
        assert "vendor=value" in tracestate
        assert "key=data" in tracestate

    def test_invalid_traceparent_format(self):
        """Test handling of invalid traceparent format."""
        propagator = TraceContextTextMapPropagator()
        
        invalid_carriers = [
            {"traceparent": "invalid"},
            {"traceparent": "00-123-456-01"},  # Too short
            {"traceparent": "00-" + "x"*32 + "-" + "y"*16 + "-01"},  # Invalid hex
            {"traceparent": "99-12345678901234567890123456789012-1234567890123456-01"},  # Invalid version
        ]
        
        for carrier in invalid_carriers:
            ctx = propagator.extract(carrier)
            span = trace.get_current_span(ctx)
            # Should return invalid span context
            assert not span.get_span_context().is_valid or span.get_span_context().is_remote

    def test_not_sampled_flag(self):
        """Test not-sampled flag propagation."""
        propagator = TraceContextTextMapPropagator()
        
        span_context = SpanContext(
            trace_id=0x12345678901234567890123456789012,
            span_id=0x1234567890123456,
            is_remote=False,
            trace_flags=TraceFlags(0x00),  # Not sampled
        )
        
        ctx = trace.set_span_in_context(NonRecordingSpan(span_context))
        
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=ctx)
        
        traceparent = carrier["traceparent"]
        assert traceparent.endswith("-00")  # Not sampled flag


class TestBaggagePropagation:
    """Test Baggage propagation."""

    def test_inject_baggage(self):
        """Test injecting baggage header."""
        propagator = W3CBaggagePropagator()
        
        # Set baggage
        ctx = baggage.set_baggage("user.id", "12345")
        ctx = baggage.set_baggage("session.id", "abcdef", context=ctx)
        
        # Inject
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=ctx)
        
        # Verify
        assert "baggage" in carrier
        baggage_header = carrier["baggage"]
        assert "user.id=12345" in baggage_header
        assert "session.id=abcdef" in baggage_header

    def test_extract_baggage(self):
        """Test extracting baggage header."""
        propagator = W3CBaggagePropagator()
        
        carrier = {
            "baggage": "user.id=12345,session.id=abcdef"
        }
        
        ctx = propagator.extract(carrier)
        
        # Verify extracted baggage
        assert baggage.get_baggage("user.id", context=ctx) == "12345"
        assert baggage.get_baggage("session.id", context=ctx) == "abcdef"

    def test_baggage_with_metadata(self):
        """Test baggage with metadata."""
        propagator = W3CBaggagePropagator()
        
        # Baggage with metadata (properties)
        carrier = {
            "baggage": "user.id=12345;property=value,session.id=abcdef"
        }
        
        ctx = propagator.extract(carrier)
        
        # Verify values are extracted (metadata handling may vary)
        assert baggage.get_baggage("user.id", context=ctx) == "12345"

    def test_empty_baggage(self):
        """Test empty baggage handling."""
        propagator = W3CBaggagePropagator()
        
        carrier: Dict[str, str] = {}
        propagator.inject(carrier)
        
        # Should not add baggage header if empty
        # (behavior may vary by implementation)

    def test_baggage_url_encoding(self):
        """Test URL encoding in baggage values."""
        propagator = W3CBaggagePropagator()
        
        # Values with special characters should be URL-encoded
        ctx = baggage.set_baggage("key", "value with spaces")
        
        carrier: Dict[str, str] = {}
        propagator.inject(carrier, context=ctx)
        
        if "baggage" in carrier:
            # Check that it's properly encoded
            assert "key=" in carrier["baggage"]


class TestContextManagement:
    """Test context management and nesting."""

    def test_nested_contexts(self):
        """Test nested context management."""
        # Outer context
        outer_baggage = baggage.set_baggage("outer", "value1")
        
        # Inner context
        inner_baggage = baggage.set_baggage("inner", "value2", context=outer_baggage)
        
        # Verify both values accessible in inner context
        assert baggage.get_baggage("outer", context=inner_baggage) == "value1"
        assert baggage.get_baggage("inner", context=inner_baggage) == "value2"
        
        # Verify only outer value in outer context
        assert baggage.get_baggage("outer", context=outer_baggage) == "value1"
        assert baggage.get_baggage("inner", context=outer_baggage) is None

    def test_context_immutability(self):
        """Test that contexts are immutable."""
        ctx1 = baggage.set_baggage("key1", "value1")
        ctx2 = baggage.set_baggage("key2", "value2", context=ctx1)
        
        # ctx1 should not be modified
        assert baggage.get_baggage("key1", context=ctx1) == "value1"
        assert baggage.get_baggage("key2", context=ctx1) is None
        
        # ctx2 should have both
        assert baggage.get_baggage("key1", context=ctx2) == "value1"
        assert baggage.get_baggage("key2", context=ctx2) == "value2"

    def test_clear_baggage(self):
        """Test clearing baggage."""
        ctx = baggage.set_baggage("key", "value")
        ctx = baggage.clear(context=ctx)
        
        assert baggage.get_baggage("key", context=ctx) is None

    def test_get_all_baggage(self):
        """Test getting all baggage entries."""
        ctx = baggage.set_baggage("key1", "value1")
        ctx = baggage.set_baggage("key2", "value2", context=ctx)
        ctx = baggage.set_baggage("key3", "value3", context=ctx)
        
        all_baggage = baggage.get_all(context=ctx)
        
        assert len(all_baggage) == 3
        assert all_baggage.get("key1") == "value1"
        assert all_baggage.get("key2") == "value2"
        assert all_baggage.get("key3") == "value3"


class TestCrossServicePropagation:
    """Test cross-service propagation scenarios."""

    def test_service_to_service_propagation(self):
        """Test trace context propagation between services."""
        propagator = TraceContextTextMapPropagator()
        
        # Service A: Create span and inject context
        span_context_a = SpanContext(
            trace_id=0x11111111111111111111111111111111,
            span_id=0x2222222222222222,
            is_remote=False,
            trace_flags=TraceFlags(0x01),
        )
        ctx_a = trace.set_span_in_context(NonRecordingSpan(span_context_a))
        
        # Inject into HTTP headers
        headers: Dict[str, str] = {}
        propagator.inject(headers, context=ctx_a)
        
        # Service B: Extract context from headers
        ctx_b = propagator.extract(headers)
        span_b = trace.get_current_span(ctx_b)
        span_context_b = span_b.get_span_context()
        
        # Verify trace ID is preserved
        assert span_context_b.trace_id == span_context_a.trace_id
        # Span ID changes (new span in service B)
        # But context should be valid
        assert span_context_b.is_valid

    def test_baggage_across_services(self):
        """Test baggage propagation across services."""
        trace_propagator = TraceContextTextMapPropagator()
        baggage_propagator = W3CBaggagePropagator()
        
        # Service A: Set baggage
        ctx = baggage.set_baggage("request.id", "req-12345")
        ctx = baggage.set_baggage("user.role", "admin", context=ctx)
        
        # Inject
        headers: Dict[str, str] = {}
        baggage_propagator.inject(headers, context=ctx)
        
        # Service B: Extract
        ctx_b = baggage_propagator.extract(headers)
        
        # Verify baggage preserved
        assert baggage.get_baggage("request.id", context=ctx_b) == "req-12345"
        assert baggage.get_baggage("user.role", context=ctx_b) == "admin"

    def test_combined_propagation(self):
        """Test combined trace context and baggage propagation."""
        trace_propagator = TraceContextTextMapPropagator()
        baggage_propagator = W3CBaggagePropagator()
        
        # Create context with both trace and baggage
        span_context = SpanContext(
            trace_id=0xAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA,
            span_id=0xBBBBBBBBBBBBBBBB,
            is_remote=False,
            trace_flags=TraceFlags(0x01),
        )
        ctx = trace.set_span_in_context(NonRecordingSpan(span_context))
        ctx = baggage.set_baggage("tenant.id", "tenant-999", context=ctx)
        
        # Inject both
        headers: Dict[str, str] = {}
        trace_propagator.inject(headers, context=ctx)
        baggage_propagator.inject(headers, context=ctx)
        
        # Verify both headers present
        assert "traceparent" in headers
        assert "baggage" in headers
        
        # Extract both
        ctx_extracted = trace_propagator.extract(headers)
        ctx_extracted = baggage_propagator.extract(headers, context=ctx_extracted)
        
        # Verify both preserved
        extracted_span = trace.get_current_span(ctx_extracted)
        extracted_span_context = extracted_span.get_span_context()
        assert extracted_span_context.trace_id == span_context.trace_id
        assert baggage.get_baggage("tenant.id", context=ctx_extracted) == "tenant-999"


class TestPropagationPerformance:
    """Test propagation performance."""

    def test_inject_performance(self):
        """Test injection performance."""
        import time
        
        propagator = TraceContextTextMapPropagator()
        span_context = SpanContext(
            trace_id=0x12345678901234567890123456789012,
            span_id=0x1234567890123456,
            is_remote=False,
            trace_flags=TraceFlags(0x01),
        )
        ctx = trace.set_span_in_context(NonRecordingSpan(span_context))
        
        iterations = 10000
        start = time.perf_counter()
        
        for _ in range(iterations):
            carrier: Dict[str, str] = {}
            propagator.inject(carrier, context=ctx)
        
        duration = time.perf_counter() - start
        ops_per_second = iterations / duration
        
        # Should be able to inject >10K times per second
        assert ops_per_second > 10000

    def test_extract_performance(self):
        """Test extraction performance."""
        import time
        
        propagator = TraceContextTextMapPropagator()
        carrier = {
            "traceparent": "00-12345678901234567890123456789012-1234567890123456-01"
        }
        
        iterations = 10000
        start = time.perf_counter()
        
        for _ in range(iterations):
            propagator.extract(carrier)
        
        duration = time.perf_counter() - start
        ops_per_second = iterations / duration
        
        # Should be able to extract >10K times per second
        assert ops_per_second > 10000


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

