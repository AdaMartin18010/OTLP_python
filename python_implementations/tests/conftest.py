"""Pytest configuration and shared fixtures.

This module provides common test fixtures and configuration for all tests.
"""

import os
import sys
from pathlib import Path
from typing import Generator

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, InMemorySpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk.resources import Resource

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))


@pytest.fixture(scope="session")
def test_resource() -> Resource:
    """Create a test resource with standard attributes.
    
    Returns:
        Resource with test service information
    """
    return Resource.create({
        "service.name": "test-service",
        "service.version": "1.0.0-test",
        "deployment.environment": "test",
    })


@pytest.fixture
def tracer_provider(test_resource: Resource) -> Generator[TracerProvider, None, None]:
    """Create a TracerProvider with in-memory exporter for testing.
    
    Args:
        test_resource: Test resource fixture
        
    Yields:
        TracerProvider configured for testing
    """
    # Create in-memory exporter
    exporter = InMemorySpanExporter()
    
    # Create provider
    provider = TracerProvider(resource=test_resource)
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    
    # Set as global provider
    trace.set_tracer_provider(provider)
    
    yield provider
    
    # Cleanup
    provider.shutdown()


@pytest.fixture
def memory_exporter(tracer_provider: TracerProvider) -> InMemorySpanExporter:
    """Get the in-memory span exporter from tracer provider.
    
    Args:
        tracer_provider: TracerProvider fixture
        
    Returns:
        InMemorySpanExporter for verifying spans
    """
    processor = tracer_provider._active_span_processor._span_processors[0]
    return processor.span_exporter


@pytest.fixture
def tracer(tracer_provider: TracerProvider) -> trace.Tracer:
    """Create a test tracer.
    
    Args:
        tracer_provider: TracerProvider fixture
        
    Returns:
        Tracer instance for creating spans
    """
    return trace.get_tracer(__name__)


@pytest.fixture
def meter_provider(test_resource: Resource) -> Generator[MeterProvider, None, None]:
    """Create a MeterProvider with in-memory reader for testing.
    
    Args:
        test_resource: Test resource fixture
        
    Yields:
        MeterProvider configured for testing
    """
    # Create in-memory reader
    reader = InMemoryMetricReader()
    
    # Create provider
    provider = MeterProvider(
        resource=test_resource,
        metric_readers=[reader]
    )
    
    yield provider
    
    # Cleanup
    provider.shutdown()


@pytest.fixture
def meter(meter_provider: MeterProvider):
    """Create a test meter.
    
    Args:
        meter_provider: MeterProvider fixture
        
    Returns:
        Meter instance for creating metrics
    """
    return meter_provider.get_meter(__name__)


@pytest.fixture(autouse=True)
def reset_environment():
    """Reset environment variables before each test."""
    # Store original env vars
    original_env = os.environ.copy()
    
    # Clear OTEL env vars
    otel_vars = [k for k in os.environ.keys() if k.startswith('OTEL_')]
    for var in otel_vars:
        del os.environ[var]
    
    yield
    
    # Restore original env vars
    os.environ.clear()
    os.environ.update(original_env)


@pytest.fixture
def temp_config_file(tmp_path: Path) -> Path:
    """Create a temporary config file for testing.
    
    Args:
        tmp_path: pytest tmp_path fixture
        
    Returns:
        Path to temporary config file
    """
    config_file = tmp_path / "otel_config.yaml"
    config_file.write_text("""
service:
  name: test-service
  version: 1.0.0

exporter:
  endpoint: http://localhost:4317
  protocol: grpc

sampling:
  strategy: always_on
""")
    return config_file


# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line(
        "markers", "unit: mark test as a unit test"
    )
    config.addinivalue_line(
        "markers", "integration: mark test as an integration test"
    )
    config.addinivalue_line(
        "markers", "e2e: mark test as an end-to-end test"
    )
    config.addinivalue_line(
        "markers", "performance: mark test as a performance test"
    )
    config.addinivalue_line(
        "markers", "slow: mark test as slow running"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers."""
    for item in items:
        # Auto-mark tests based on path
        if "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)
        elif "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)
        elif "performance" in str(item.fspath):
            item.add_marker(pytest.mark.performance)
