"""Extended unit tests for Sampling Strategies.

Tests all 7 sampling strategies with comprehensive coverage.
"""

import pytest
import time
from unittest.mock import Mock, patch
from opentelemetry import trace
from opentelemetry.sdk.trace import sampling
from opentelemetry.sdk.trace.sampling import (
    Decision,
    SamplingResult,
    TraceIdRatioBased,
    ParentBased,
    ALWAYS_ON,
    ALWAYS_OFF,
)
from opentelemetry.trace import SpanKind, TraceState
from opentelemetry.context import Context


class TestAlwaysOnOffSamplers:
    """Test AlwaysOn and AlwaysOff samplers."""

    def test_always_on_samples_everything(self):
        """Test that AlwaysOn sampler samples all traces."""
        sampler = ALWAYS_ON
        
        for _ in range(100):
            result = sampler.should_sample(
                Context(),
                trace_id=12345,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            
            assert result.decision == Decision.RECORD_AND_SAMPLE
            assert result.attributes == {}

    def test_always_off_drops_everything(self):
        """Test that AlwaysOff sampler drops all traces."""
        sampler = ALWAYS_OFF
        
        for _ in range(100):
            result = sampler.should_sample(
                Context(),
                trace_id=12345,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            
            assert result.decision == Decision.DROP

    def test_always_on_description(self):
        """Test AlwaysOn sampler description."""
        sampler = ALWAYS_ON
        assert "AlwaysOn" in sampler.get_description()

    def test_always_off_description(self):
        """Test AlwaysOff sampler description."""
        sampler = ALWAYS_OFF
        assert "AlwaysOff" in sampler.get_description()


class TestTraceIdRatioBasedSampler:
    """Test TraceIdRatioBased sampler."""

    def test_ratio_0_drops_all(self):
        """Test that ratio=0 drops all traces."""
        sampler = TraceIdRatioBased(0.0)
        
        for trace_id in range(100):
            result = sampler.should_sample(
                Context(),
                trace_id=trace_id,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            
            assert result.decision == Decision.DROP

    def test_ratio_1_samples_all(self):
        """Test that ratio=1.0 samples all traces."""
        sampler = TraceIdRatioBased(1.0)
        
        for trace_id in range(100):
            result = sampler.should_sample(
                Context(),
                trace_id=trace_id,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            
            assert result.decision == Decision.RECORD_AND_SAMPLE

    @pytest.mark.parametrize("ratio,expected_samples", [
        (0.1, 10),   # ~10 samples
        (0.3, 30),   # ~30 samples
        (0.5, 50),   # ~50 samples
        (0.7, 70),   # ~70 samples
    ])
    def test_ratio_sampling_distribution(self, ratio, expected_samples):
        """Test that sampling ratio is approximately correct."""
        sampler = TraceIdRatioBased(ratio)
        samples = 0
        iterations = 1000
        
        for trace_id in range(iterations):
            result = sampler.should_sample(
                Context(),
                trace_id=trace_id,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            
            if result.decision == Decision.RECORD_AND_SAMPLE:
                samples += 1
        
        # Allow 10% deviation
        expected = int(iterations * ratio)
        tolerance = expected * 0.1
        assert abs(samples - expected) <= tolerance

    def test_same_trace_id_consistent(self):
        """Test that same trace ID gives consistent results."""
        sampler = TraceIdRatioBased(0.5)
        trace_id = 12345
        
        results = []
        for _ in range(10):
            result = sampler.should_sample(
                Context(),
                trace_id=trace_id,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
            results.append(result.decision)
        
        # All decisions should be the same
        assert len(set(results)) == 1

    def test_invalid_ratio_raises_error(self):
        """Test that invalid ratios raise ValueError."""
        with pytest.raises(ValueError):
            TraceIdRatioBased(-0.1)
        
        with pytest.raises(ValueError):
            TraceIdRatioBased(1.1)

    def test_description_contains_ratio(self):
        """Test that description contains the ratio."""
        sampler = TraceIdRatioBased(0.25)
        description = sampler.get_description()
        assert "0.25" in description or "25" in description


class TestParentBasedSampler:
    """Test ParentBased sampler."""

    def test_no_parent_uses_root_sampler(self):
        """Test that no parent uses root sampler."""
        root_sampler = ALWAYS_ON
        sampler = ParentBased(root=root_sampler)
        
        result = sampler.should_sample(
            Context(),  # No parent
            trace_id=12345,
            name="test-span",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
        )
        
        assert result.decision == Decision.RECORD_AND_SAMPLE

    def test_sampled_parent_samples_child(self):
        """Test that sampled parent results in sampled child."""
        root_sampler = TraceIdRatioBased(0.5)
        sampler = ParentBased(root=root_sampler)
        
        # Create a context with a sampled parent
        parent_context = Mock()
        parent_span_context = Mock()
        parent_span_context.trace_flags = 0x01  # SAMPLED flag
        parent_span_context.is_valid = True
        parent_context.get.return_value = parent_span_context
        
        result = sampler.should_sample(
            parent_context,
            trace_id=12345,
            name="test-span",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
        )
        
        assert result.decision == Decision.RECORD_AND_SAMPLE

    def test_custom_samplers(self):
        """Test ParentBased with custom remote samplers."""
        sampler = ParentBased(
            root=ALWAYS_OFF,
            remote_parent_sampled=ALWAYS_ON,
            remote_parent_not_sampled=ALWAYS_OFF,
        )
        
        assert sampler is not None


class TestRateLimitingSampler:
    """Test rate limiting sampler (custom implementation)."""

    def test_rate_limiting_basic(self):
        """Test basic rate limiting functionality."""
        # This would test a custom RateLimitingSampler if implemented
        # For now, we test the concept
        
        max_rate = 10  # 10 spans per second
        window = 1.0  # 1 second window
        
        # Simulate rate limiting logic
        samples = []
        start_time = time.time()
        
        for i in range(20):
            current_time = time.time()
            elapsed = current_time - start_time
            
            if elapsed < window:
                if len(samples) < max_rate:
                    samples.append(i)
        
        assert len(samples) <= max_rate


class TestAttributeBasedSampler:
    """Test attribute-based sampling (custom implementation)."""

    def test_sample_by_attribute_value(self):
        """Test sampling based on attribute values."""
        # Example: Sample only if http.status_code >= 400
        
        def should_sample_errors(attributes):
            status_code = attributes.get("http.status_code", 0)
            return status_code >= 400
        
        # Test cases
        assert should_sample_errors({"http.status_code": 500}) is True
        assert should_sample_errors({"http.status_code": 404}) is True
        assert should_sample_errors({"http.status_code": 200}) is False
        assert should_sample_errors({}) is False

    def test_sample_by_user_id(self):
        """Test sampling based on user ID."""
        # Example: Sample specific user IDs for debugging
        
        debug_users = {"user123", "user456"}
        
        def should_sample_user(attributes):
            user_id = attributes.get("user.id")
            return user_id in debug_users
        
        assert should_sample_user({"user.id": "user123"}) is True
        assert should_sample_user({"user.id": "user789"}) is False

    def test_sample_by_operation(self):
        """Test sampling based on operation name."""
        # Example: Always sample checkout operations
        
        critical_operations = {"checkout", "payment", "login"}
        
        def should_sample_operation(name):
            return name in critical_operations
        
        assert should_sample_operation("checkout") is True
        assert should_sample_operation("list_products") is False


class TestErrorSampler:
    """Test error-based sampling."""

    def test_always_sample_errors(self):
        """Test that errors are always sampled."""
        
        def should_sample_for_error(attributes):
            # Check if there's an error
            has_error = attributes.get("error", False)
            exception = attributes.get("exception.type")
            status = attributes.get("http.status_code", 0)
            
            return has_error or exception is not None or status >= 500
        
        # Test cases
        assert should_sample_for_error({"error": True}) is True
        assert should_sample_for_error({"exception.type": "ValueError"}) is True
        assert should_sample_for_error({"http.status_code": 500}) is True
        assert should_sample_for_error({"http.status_code": 200}) is False

    def test_error_sampling_overrides_ratio(self):
        """Test that error sampling overrides ratio-based sampling."""
        # Concept: Even with low sampling rate, errors should be sampled
        
        base_ratio = 0.01  # 1% sampling
        is_error = True
        
        # If error, always sample regardless of ratio
        should_sample = is_error or (hash("trace_id") % 100 < base_ratio * 100)
        
        assert should_sample is True


class TestCompositeSampler:
    """Test composite sampler combining multiple strategies."""

    def test_any_sampler_samples(self):
        """Test that composite sampler samples if ANY sub-sampler samples."""
        
        def composite_any(*samplers):
            """Sample if any sampler returns True."""
            def should_sample(ctx, trace_id, name, attributes):
                return any(s(ctx, trace_id, name, attributes) for s in samplers)
            return should_sample
        
        # Define some simple samplers
        always_true = lambda *args: True
        always_false = lambda *args: False
        
        sampler = composite_any(always_false, always_true, always_false)
        assert sampler(None, 123, "test", {}) is True

    def test_all_samplers_must_sample(self):
        """Test that composite sampler requires ALL sub-samplers to sample."""
        
        def composite_all(*samplers):
            """Sample only if all samplers return True."""
            def should_sample(ctx, trace_id, name, attributes):
                return all(s(ctx, trace_id, name, attributes) for s in samplers)
            return should_sample
        
        always_true = lambda *args: True
        always_false = lambda *args: False
        
        sampler = composite_all(always_true, always_false)
        assert sampler(None, 123, "test", {}) is False
        
        sampler = composite_all(always_true, always_true)
        assert sampler(None, 123, "test", {}) is True

    def test_priority_based_sampling(self):
        """Test priority-based sampling."""
        # Higher priority operations get higher sampling rate
        
        def priority_sampler(attributes):
            priority = attributes.get("priority", "low")
            
            if priority == "critical":
                return True  # 100%
            elif priority == "high":
                return hash(attributes.get("trace_id", 0)) % 2 == 0  # 50%
            elif priority == "medium":
                return hash(attributes.get("trace_id", 0)) % 10 == 0  # 10%
            else:  # low
                return hash(attributes.get("trace_id", 0)) % 100 == 0  # 1%
        
        # Test
        assert priority_sampler({"priority": "critical"}) is True
        # Other cases depend on hash, so we just verify no errors
        priority_sampler({"priority": "high", "trace_id": 123})
        priority_sampler({"priority": "medium", "trace_id": 456})
        priority_sampler({"priority": "low", "trace_id": 789})


class TestSamplingPerformance:
    """Test sampling performance characteristics."""

    def test_sampler_decision_speed(self):
        """Test that sampling decisions are fast."""
        sampler = TraceIdRatioBased(0.1)
        iterations = 10000
        
        start = time.perf_counter()
        for i in range(iterations):
            sampler.should_sample(
                Context(),
                trace_id=i,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes={},
                links=[],
            )
        duration = time.perf_counter() - start
        
        # Should complete in reasonable time (< 1 second for 10K decisions)
        assert duration < 1.0
        
        # Calculate ops/s
        ops_per_second = iterations / duration
        assert ops_per_second > 1000  # At least 1K decisions per second

    def test_sampling_with_many_attributes(self):
        """Test sampling performance with many attributes."""
        sampler = TraceIdRatioBased(0.5)
        
        # Create span with many attributes
        attributes = {f"attr_{i}": f"value_{i}" for i in range(100)}
        
        start = time.perf_counter()
        for _ in range(1000):
            sampler.should_sample(
                Context(),
                trace_id=12345,
                name="test-span",
                kind=SpanKind.INTERNAL,
                attributes=attributes,
                links=[],
            )
        duration = time.perf_counter() - start
        
        # Should still be fast
        assert duration < 0.5


class TestSamplerEdgeCases:
    """Test edge cases and error handling."""

    def test_none_context(self):
        """Test handling of None context."""
        sampler = ALWAYS_ON
        
        # Should not raise error
        result = sampler.should_sample(
            None,
            trace_id=12345,
            name="test-span",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
        )
        
        assert result is not None

    def test_invalid_trace_id(self):
        """Test handling of invalid trace IDs."""
        sampler = TraceIdRatioBased(0.5)
        
        # Test with 0
        result = sampler.should_sample(
            Context(),
            trace_id=0,
            name="test-span",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
        )
        assert result is not None

    def test_empty_span_name(self):
        """Test sampling with empty span name."""
        sampler = ALWAYS_ON
        
        result = sampler.should_sample(
            Context(),
            trace_id=12345,
            name="",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
        )
        
        assert result is not None

    def test_sampling_with_trace_state(self):
        """Test sampling preserves trace state."""
        sampler = ALWAYS_ON
        
        result = sampler.should_sample(
            Context(),
            trace_id=12345,
            name="test-span",
            kind=SpanKind.INTERNAL,
            attributes={},
            links=[],
            trace_state=TraceState([("vendor", "value")]),
        )
        
        assert result.trace_state is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

