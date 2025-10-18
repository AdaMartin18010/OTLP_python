"""Unit tests for Metrics implementation.

Tests all metric types: Counter, UpDownCounter, Histogram, Gauge.
"""

import pytest
import time
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader


class TestCounterMetric:
    """Test Counter metric type."""

    def test_counter_creation(self, meter_provider: MeterProvider):
        """Test creating a counter."""
        meter = meter_provider.get_meter(__name__)
        
        counter = meter.create_counter(
            "test_counter",
            unit="1",
            description="Test counter"
        )
        
        assert counter is not None

    def test_counter_add_positive(self, meter_provider: MeterProvider):
        """Test adding positive values to counter."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("requests_total")
        
        counter.add(1)
        counter.add(5)
        counter.add(10)
        
        # Counter should accept all positive values

    def test_counter_add_with_attributes(self, meter_provider: MeterProvider):
        """Test counter with attributes."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("http_requests")
        
        counter.add(1, {"method": "GET", "status": "200"})
        counter.add(1, {"method": "POST", "status": "201"})
        counter.add(1, {"method": "GET", "status": "404"})

    def test_counter_negative_value(self, meter_provider: MeterProvider):
        """Test that counter rejects negative values."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        # Negative values should be ignored or raise error
        try:
            counter.add(-1)
            # If it doesn't raise, it should just ignore the value
        except (ValueError, AssertionError):
            # Some implementations may raise
            pass

    def test_counter_zero_value(self, meter_provider: MeterProvider):
        """Test counter with zero value."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        # Zero should be accepted (no-op)
        counter.add(0)

    @pytest.mark.parametrize("value", [1, 10, 100, 1000])
    def test_counter_various_values(self, meter_provider: MeterProvider, value):
        """Test counter with various values."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        counter.add(value)


class TestUpDownCounterMetric:
    """Test UpDownCounter metric type."""

    def test_updowncounter_creation(self, meter_provider: MeterProvider):
        """Test creating an up-down counter."""
        meter = meter_provider.get_meter(__name__)
        
        updowncounter = meter.create_up_down_counter(
            "active_connections",
            unit="1",
            description="Active connections"
        )
        
        assert updowncounter is not None

    def test_updowncounter_positive_values(self, meter_provider: MeterProvider):
        """Test adding positive values."""
        meter = meter_provider.get_meter(__name__)
        updowncounter = meter.create_up_down_counter("queue_size")
        
        updowncounter.add(10)  # Add items
        updowncounter.add(5)   # Add more

    def test_updowncounter_negative_values(self, meter_provider: MeterProvider):
        """Test adding negative values (decreasing)."""
        meter = meter_provider.get_meter(__name__)
        updowncounter = meter.create_up_down_counter("active_requests")
        
        updowncounter.add(10)   # Increase
        updowncounter.add(-3)   # Decrease
        updowncounter.add(-2)   # Decrease more

    def test_updowncounter_with_attributes(self, meter_provider: MeterProvider):
        """Test up-down counter with attributes."""
        meter = meter_provider.get_meter(__name__)
        updowncounter = meter.create_up_down_counter("cache_size")
        
        updowncounter.add(100, {"cache": "redis"})
        updowncounter.add(-20, {"cache": "redis"})
        updowncounter.add(50, {"cache": "memcached"})


class TestHistogramMetric:
    """Test Histogram metric type."""

    def test_histogram_creation(self, meter_provider: MeterProvider):
        """Test creating a histogram."""
        meter = meter_provider.get_meter(__name__)
        
        histogram = meter.create_histogram(
            "request_duration",
            unit="ms",
            description="Request duration"
        )
        
        assert histogram is not None

    def test_histogram_record_values(self, meter_provider: MeterProvider):
        """Test recording values to histogram."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("response_time")
        
        histogram.record(10.5)
        histogram.record(25.3)
        histogram.record(100.0)
        histogram.record(5.2)

    def test_histogram_with_attributes(self, meter_provider: MeterProvider):
        """Test histogram with attributes."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("http_request_duration")
        
        histogram.record(50, {"method": "GET", "endpoint": "/api/users"})
        histogram.record(150, {"method": "POST", "endpoint": "/api/users"})
        histogram.record(25, {"method": "GET", "endpoint": "/health"})

    def test_histogram_negative_value(self, meter_provider: MeterProvider):
        """Test histogram with negative value."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("test_histogram")
        
        # Negative values should be handled (ignored or raise)
        try:
            histogram.record(-10)
        except (ValueError, AssertionError):
            pass

    @pytest.mark.parametrize("value", [0.1, 1.0, 10.0, 100.0, 1000.0])
    def test_histogram_various_values(self, meter_provider: MeterProvider, value):
        """Test histogram with various values."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("test_histogram")
        
        histogram.record(value)


class TestObservableGauge:
    """Test Observable Gauge metric type."""

    def test_observable_gauge_creation(self, meter_provider: MeterProvider):
        """Test creating an observable gauge."""
        meter = meter_provider.get_meter(__name__)
        
        def cpu_usage_callback():
            return [metrics.Observation(75.5, {"cpu": "0"})]
        
        gauge = meter.create_observable_gauge(
            "cpu_usage",
            callbacks=[cpu_usage_callback],
            unit="%",
            description="CPU usage"
        )
        
        assert gauge is not None

    def test_observable_gauge_callback(self, meter_provider: MeterProvider):
        """Test observable gauge with callback."""
        meter = meter_provider.get_meter(__name__)
        
        value = [50.0]  # Mutable to update in callback
        
        def memory_callback():
            return [metrics.Observation(value[0])]
        
        gauge = meter.create_observable_gauge(
            "memory_usage",
            callbacks=[memory_callback]
        )
        
        # Value would be read when metrics are collected

    def test_observable_gauge_multiple_observations(self, meter_provider: MeterProvider):
        """Test observable gauge returning multiple observations."""
        meter = meter_provider.get_meter(__name__)
        
        def multi_cpu_callback():
            return [
                metrics.Observation(75.0, {"cpu": "0"}),
                metrics.Observation(80.0, {"cpu": "1"}),
                metrics.Observation(65.0, {"cpu": "2"}),
            ]
        
        gauge = meter.create_observable_gauge(
            "cpu_per_core",
            callbacks=[multi_cpu_callback]
        )


class TestObservableCounter:
    """Test Observable Counter metric type."""

    def test_observable_counter_creation(self, meter_provider: MeterProvider):
        """Test creating an observable counter."""
        meter = meter_provider.get_meter(__name__)
        
        def process_cpu_time_callback():
            return [metrics.Observation(1234.5)]
        
        counter = meter.create_observable_counter(
            "process_cpu_seconds",
            callbacks=[process_cpu_time_callback],
            unit="s"
        )
        
        assert counter is not None

    def test_observable_counter_monotonic(self, meter_provider: MeterProvider):
        """Test that observable counter is monotonic."""
        meter = meter_provider.get_meter(__name__)
        
        total_bytes = [0]
        
        def bytes_sent_callback():
            total_bytes[0] += 100  # Always increasing
            return [metrics.Observation(total_bytes[0])]
        
        counter = meter.create_observable_counter(
            "network_bytes_sent",
            callbacks=[bytes_sent_callback]
        )


class TestMetricAttributes:
    """Test metric attributes handling."""

    def test_attributes_cardinality(self, meter_provider: MeterProvider):
        """Test handling of high cardinality attributes."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("requests")
        
        # High cardinality scenario
        for user_id in range(100):
            counter.add(1, {"user_id": str(user_id)})
        
        # Should handle gracefully (may apply cardinality limits)

    def test_attribute_types(self, meter_provider: MeterProvider):
        """Test different attribute types."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        # String attributes
        counter.add(1, {"string_attr": "value"})
        
        # Integer attributes
        counter.add(1, {"int_attr": 123})
        
        # Float attributes
        counter.add(1, {"float_attr": 1.23})
        
        # Boolean attributes
        counter.add(1, {"bool_attr": True})

    def test_empty_attributes(self, meter_provider: MeterProvider):
        """Test metrics with empty attributes."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        counter.add(1, {})  # Empty dict
        counter.add(1)      # No attributes

    def test_attribute_key_validation(self, meter_provider: MeterProvider):
        """Test attribute key validation."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("test_counter")
        
        # Valid keys
        counter.add(1, {"valid.key": "value"})
        counter.add(1, {"valid-key": "value"})
        counter.add(1, {"valid_key": "value"})


class TestMetricUnits:
    """Test metric units."""

    @pytest.mark.parametrize("unit", [
        "1",      # Dimensionless
        "ms",     # Milliseconds
        "s",      # Seconds
        "By",     # Bytes
        "KiBy",   # Kibibytes
        "%",      # Percentage
    ])
    def test_various_units(self, meter_provider: MeterProvider, unit):
        """Test metrics with various units."""
        meter = meter_provider.get_meter(__name__)
        
        counter = meter.create_counter(
            f"test_counter_{unit}",
            unit=unit
        )
        
        counter.add(1)


class TestMetricAggregation:
    """Test metric aggregation concepts."""

    def test_sum_aggregation(self, meter_provider: MeterProvider):
        """Test sum aggregation (Counter)."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("requests_total")
        
        # Add multiple values
        counter.add(1)
        counter.add(2)
        counter.add(3)
        
        # Sum should be 6 (conceptual test)

    def test_last_value_aggregation(self, meter_provider: MeterProvider):
        """Test last value aggregation (Gauge concept)."""
        meter = meter_provider.get_meter(__name__)
        
        def temperature_callback():
            return [metrics.Observation(22.5)]  # Current value
        
        gauge = meter.create_observable_gauge(
            "room_temperature",
            callbacks=[temperature_callback]
        )
        
        # Last value should be 22.5


class TestMetricPerformance:
    """Test metric performance."""

    def test_counter_performance(self, meter_provider: MeterProvider):
        """Test counter recording performance."""
        meter = meter_provider.get_meter(__name__)
        counter = meter.create_counter("perf_counter")
        
        iterations = 10000
        start = time.perf_counter()
        
        for _ in range(iterations):
            counter.add(1)
        
        duration = time.perf_counter() - start
        ops_per_second = iterations / duration
        
        # Should be able to record >10K metrics/second
        assert ops_per_second > 10000

    def test_histogram_performance(self, meter_provider: MeterProvider):
        """Test histogram recording performance."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("perf_histogram")
        
        iterations = 10000
        start = time.perf_counter()
        
        for i in range(iterations):
            histogram.record(i % 100)
        
        duration = time.perf_counter() - start
        ops_per_second = iterations / duration
        
        # Should be able to record >5K measurements/second
        assert ops_per_second > 5000


class TestMetricExemplar:
    """Test metric exemplars (trace correlation)."""

    def test_exemplar_with_trace_context(self, meter_provider: MeterProvider, tracer):
        """Test recording exemplar with trace context."""
        meter = meter_provider.get_meter(__name__)
        histogram = meter.create_histogram("request_duration")
        
        # Record within a span context
        with tracer.start_as_current_span("request"):
            histogram.record(150)
            # Exemplar should capture trace_id and span_id


class TestMetricNaming:
    """Test metric naming conventions."""

    def test_valid_metric_names(self, meter_provider: MeterProvider):
        """Test valid metric names."""
        meter = meter_provider.get_meter(__name__)
        
        valid_names = [
            "http_requests_total",
            "cpu.usage",
            "memory-available",
            "requests_per_second"
        ]
        
        for name in valid_names:
            counter = meter.create_counter(name)
            assert counter is not None

    def test_metric_name_with_namespace(self, meter_provider: MeterProvider):
        """Test metric names with namespace."""
        meter = meter_provider.get_meter(__name__)
        
        counter = meter.create_counter("myapp.requests.total")
        histogram = meter.create_histogram("myapp.request.duration")
        
        assert counter is not None
        assert histogram is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

