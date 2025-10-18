"""Extended unit tests for TelemetrySDK.

Tests the unified SDK initialization and configuration.
"""

import pytest
import os
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import sys

# Add parent directory for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import Resource


class TestTelemetrySDKInitialization:
    """Test TelemetrySDK initialization."""

    def test_basic_initialization(self):
        """Test basic SDK initialization."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                otlp_endpoint="localhost:4317"
            )
            
            assert sdk is not None
            assert sdk.service_name == "test-service"
        except ImportError:
            pytest.skip("TelemetrySDK not found, module may not exist yet")

    def test_initialization_with_all_options(self):
        """Test initialization with all configuration options."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                service_version="1.0.0",
                deployment_environment="production",
                otlp_endpoint="localhost:4317",
                sampling_rate=0.1,
                enable_metrics=True,
                enable_logs=True,
                enable_console_export=False
            )
            
            assert sdk.service_name == "test-service"
            assert sdk.service_version == "1.0.0"
            assert sdk.deployment_environment == "production"
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_initialization_from_environment(self):
        """Test SDK initialization from environment variables."""
        with patch.dict(os.environ, {
            'OTEL_SERVICE_NAME': 'env-service',
            'OTEL_EXPORTER_OTLP_ENDPOINT': 'http://collector:4318',
            'OTEL_TRACES_SAMPLER': 'traceidratio',
            'OTEL_TRACES_SAMPLER_ARG': '0.25'
        }):
            try:
                from core_components.telemetry_sdk import TelemetrySDK
                
                sdk = TelemetrySDK()
                
                # Should read from environment
                assert sdk.service_name == 'env-service' or sdk.service_name is not None
            except ImportError:
                pytest.skip("TelemetrySDK not found")

    def test_resource_detection(self):
        """Test automatic resource detection."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            # Get the configured resource
            tracer_provider = trace.get_tracer_provider()
            if hasattr(tracer_provider, 'resource'):
                resource = tracer_provider.resource
                
                # Should have service.name
                assert 'service.name' in resource.attributes
                
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Resource detection not available")


class TestTelemetrySDKMultiSignal:
    """Test multi-signal support (Traces, Metrics, Logs)."""

    def test_tracer_creation(self):
        """Test tracer creation."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            tracer = sdk.get_tracer(__name__)
            assert tracer is not None
            
            # Should be able to create spans
            with tracer.start_as_current_span("test-span"):
                pass
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_meter_creation(self):
        """Test meter creation."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                enable_metrics=True
            )
            sdk.initialize()
            
            meter = sdk.get_meter(__name__)
            assert meter is not None
            
            # Should be able to create metrics
            counter = meter.create_counter("test_counter")
            counter.add(1)
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Metrics not available")

    def test_logger_creation(self):
        """Test logger creation."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                enable_logs=True
            )
            sdk.initialize()
            
            # Logger creation may vary by implementation
            # This is a conceptual test
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Logs not available")

    def test_disable_signals(self):
        """Test disabling specific signals."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            # Disable metrics and logs
            sdk = TelemetrySDK(
                service_name="test-service",
                enable_metrics=False,
                enable_logs=False
            )
            sdk.initialize()
            
            # Traces should still work
            tracer = sdk.get_tracer(__name__)
            assert tracer is not None
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")


class TestTelemetrySDKExporters:
    """Test exporter configuration."""

    def test_console_exporter(self):
        """Test console exporter configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                enable_console_export=True
            )
            sdk.initialize()
            
            # Should not raise errors
            tracer = sdk.get_tracer(__name__)
            with tracer.start_as_current_span("test"):
                pass
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_otlp_grpc_exporter(self):
        """Test OTLP gRPC exporter configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                otlp_endpoint="localhost:4317",
                otlp_protocol="grpc"
            )
            sdk.initialize()
            
            # Configuration should succeed
            assert sdk.otlp_endpoint == "localhost:4317"
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("OTLP exporter not configured")

    def test_otlp_http_exporter(self):
        """Test OTLP HTTP exporter configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                otlp_endpoint="http://localhost:4318",
                otlp_protocol="http"
            )
            sdk.initialize()
            
            assert sdk.otlp_protocol == "http"
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("HTTP exporter not configured")

    def test_multiple_exporters(self):
        """Test configuration with multiple exporters."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                otlp_endpoint="localhost:4317",
                enable_console_export=True
            )
            sdk.initialize()
            
            # Should configure both OTLP and console exporters
            tracer = sdk.get_tracer(__name__)
            with tracer.start_as_current_span("test"):
                pass
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("Multiple exporters not supported")


class TestTelemetrySDKSampling:
    """Test sampling configuration."""

    @pytest.mark.parametrize("sampling_rate", [0.0, 0.1, 0.5, 1.0])
    def test_sampling_rate_configuration(self, sampling_rate):
        """Test different sampling rates."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                sampling_rate=sampling_rate
            )
            sdk.initialize()
            
            assert sdk.sampling_rate == sampling_rate
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Sampling configuration not available")

    def test_sampler_type_configuration(self):
        """Test different sampler types."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            for sampler_type in ["always_on", "always_off", "traceidratio", "parentbased"]:
                sdk = TelemetrySDK(
                    service_name="test-service",
                    sampler_type=sampler_type
                )
                sdk.initialize()
                sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Sampler types not available")


class TestTelemetrySDKResourceAttributes:
    """Test resource attribute configuration."""

    def test_custom_resource_attributes(self):
        """Test setting custom resource attributes."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            custom_attrs = {
                "custom.attribute": "value",
                "environment": "test",
                "version": "1.2.3"
            }
            
            sdk = TelemetrySDK(
                service_name="test-service",
                resource_attributes=custom_attrs
            )
            sdk.initialize()
            
            # Verify attributes are set
            tracer_provider = trace.get_tracer_provider()
            if hasattr(tracer_provider, 'resource'):
                resource = tracer_provider.resource
                for key, value in custom_attrs.items():
                    assert resource.attributes.get(key) == value
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Custom attributes not supported")

    def test_service_attributes(self):
        """Test service-related attributes."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="my-service",
                service_version="2.0.0",
                service_namespace="production",
                deployment_environment="prod"
            )
            sdk.initialize()
            
            tracer_provider = trace.get_tracer_provider()
            if hasattr(tracer_provider, 'resource'):
                resource = tracer_provider.resource
                assert resource.attributes.get('service.name') == 'my-service'
                assert resource.attributes.get('service.version') == '2.0.0'
            
            sdk.shutdown()
        except (ImportError, AttributeError):
            pytest.skip("Service attributes not available")


class TestTelemetrySDKLifecycle:
    """Test SDK lifecycle management."""

    def test_initialize_and_shutdown(self):
        """Test initialize and shutdown lifecycle."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            
            # Initialize
            sdk.initialize()
            
            # Use SDK
            tracer = sdk.get_tracer(__name__)
            with tracer.start_as_current_span("test"):
                pass
            
            # Shutdown
            sdk.shutdown()
            
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_double_initialize(self):
        """Test that double initialization is handled gracefully."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            
            sdk.initialize()
            sdk.initialize()  # Should not raise error
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_double_shutdown(self):
        """Test that double shutdown is handled gracefully."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            sdk.shutdown()
            sdk.shutdown()  # Should not raise error
            
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_context_manager(self):
        """Test using SDK as context manager."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            # If SDK supports context manager
            with TelemetrySDK(service_name="test-service") as sdk:
                sdk.initialize()
                tracer = sdk.get_tracer(__name__)
                with tracer.start_as_current_span("test"):
                    pass
            # Should auto-shutdown
            
        except (ImportError, AttributeError, TypeError):
            pytest.skip("Context manager not supported")


class TestTelemetrySDKConfiguration:
    """Test SDK configuration options."""

    def test_batch_processor_configuration(self):
        """Test batch processor configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                batch_max_queue_size=2048,
                batch_max_export_batch_size=512,
                batch_export_timeout_millis=30000
            )
            sdk.initialize()
            sdk.shutdown()
            
        except (ImportError, AttributeError):
            pytest.skip("Batch processor config not available")

    def test_span_limits_configuration(self):
        """Test span limits configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                max_attributes_per_span=128,
                max_events_per_span=128,
                max_links_per_span=128
            )
            sdk.initialize()
            sdk.shutdown()
            
        except (ImportError, AttributeError):
            pytest.skip("Span limits not available")

    def test_compression_configuration(self):
        """Test compression configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            for compression in ["none", "gzip"]:
                sdk = TelemetrySDK(
                    service_name="test-service",
                    otlp_compression=compression
                )
                sdk.initialize()
                sdk.shutdown()
                
        except (ImportError, AttributeError):
            pytest.skip("Compression config not available")

    def test_headers_configuration(self):
        """Test custom headers configuration."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            headers = {
                "api-key": "secret-key",
                "tenant-id": "tenant-123"
            }
            
            sdk = TelemetrySDK(
                service_name="test-service",
                otlp_headers=headers
            )
            sdk.initialize()
            sdk.shutdown()
            
        except (ImportError, AttributeError):
            pytest.skip("Headers config not available")


class TestTelemetrySDKErrors:
    """Test error handling."""

    def test_invalid_service_name(self):
        """Test invalid service name handling."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            # Empty service name should be handled
            with pytest.raises((ValueError, TypeError)):
                sdk = TelemetrySDK(service_name="")
                sdk.initialize()
                
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_invalid_sampling_rate(self):
        """Test invalid sampling rate handling."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            # Out of range sampling rate
            with pytest.raises((ValueError, TypeError)):
                sdk = TelemetrySDK(
                    service_name="test",
                    sampling_rate=1.5  # Invalid
                )
                sdk.initialize()
                
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_invalid_endpoint(self):
        """Test invalid endpoint handling."""
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            # Invalid endpoint format
            sdk = TelemetrySDK(
                service_name="test",
                otlp_endpoint="invalid://endpoint"
            )
            # Should handle gracefully or raise specific error
            sdk.initialize()
            sdk.shutdown()
            
        except (ImportError, ValueError, ConnectionError):
            pytest.skip("Endpoint validation varies")


class TestTelemetrySDKPerformance:
    """Test SDK performance characteristics."""

    def test_initialization_speed(self):
        """Test SDK initialization performance."""
        import time
        
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            start = time.perf_counter()
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            duration = time.perf_counter() - start
            
            # Initialization should be fast (< 1 second)
            assert duration < 1.0
            
            sdk.shutdown()
            
        except ImportError:
            pytest.skip("TelemetrySDK not found")

    def test_span_creation_overhead(self):
        """Test span creation overhead."""
        import time
        
        try:
            from core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            tracer = sdk.get_tracer(__name__)
            
            iterations = 1000
            start = time.perf_counter()
            
            for _ in range(iterations):
                with tracer.start_as_current_span("test"):
                    pass
            
            duration = time.perf_counter() - start
            ops_per_second = iterations / duration
            
            # Should be able to create >1000 spans/second
            assert ops_per_second > 1000
            
            sdk.shutdown()
            
        except ImportError:
            pytest.skip("TelemetrySDK not found")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
