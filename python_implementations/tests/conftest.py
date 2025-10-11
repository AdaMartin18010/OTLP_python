"""
Pytest配置和共享fixtures

提供测试所需的共享资源和配置。
"""

import pytest
import os
import sys
from typing import Generator, Dict, Any
from unittest.mock import Mock

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import InMemoryMetricReader
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import SimpleLogRecordProcessor, ConsoleLogExporter
from opentelemetry.sdk.resources import Resource


@pytest.fixture
def mock_resource() -> Resource:
    """创建测试用的Resource"""
    return Resource.create({
        "service.name": "test-service",
        "service.version": "1.0.0",
        "deployment.environment": "test"
    })


@pytest.fixture
def tracer_provider(mock_resource) -> Generator[TracerProvider, None, None]:
    """创建测试用的TracerProvider"""
    provider = TracerProvider(resource=mock_resource)
    provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    yield provider
    provider.shutdown()


@pytest.fixture
def tracer(tracer_provider) -> trace.Tracer:
    """获取Tracer实例"""
    return trace.get_tracer(__name__)


@pytest.fixture
def meter_provider(mock_resource) -> Generator[MeterProvider, None, None]:
    """创建测试用的MeterProvider"""
    reader = InMemoryMetricReader()
    provider = MeterProvider(resource=mock_resource, metric_readers=[reader])
    metrics.set_meter_provider(provider)
    yield provider
    provider.shutdown()


@pytest.fixture
def meter(meter_provider) -> metrics.Meter:
    """获取Meter实例"""
    return metrics.get_meter(__name__)


@pytest.fixture
def logger_provider(mock_resource) -> Generator[LoggerProvider, None, None]:
    """创建测试用的LoggerProvider"""
    provider = LoggerProvider(resource=mock_resource)
    provider.add_log_record_processor(SimpleLogRecordProcessor(ConsoleLogExporter()))
    _logs.set_logger_provider(provider)
    yield provider
    provider.shutdown()


@pytest.fixture
def otel_logger(logger_provider) -> _logs.Logger:
    """获取Logger实例"""
    return _logs.get_logger(__name__)


@pytest.fixture
def sample_span_attributes() -> Dict[str, Any]:
    """示例Span属性"""
    return {
        "http.method": "GET",
        "http.url": "https://example.com/api",
        "http.status_code": 200,
        "user.id": 12345
    }


@pytest.fixture
def sample_metric_attributes() -> Dict[str, Any]:
    """示例Metric属性"""
    return {
        "endpoint": "/api/users",
        "method": "GET",
        "status": "success"
    }


@pytest.fixture
def clean_env() -> Generator[None, None, None]:
    """清理环境变量的fixture"""
    original_env = os.environ.copy()
    yield
    # 恢复原始环境变量
    os.environ.clear()
    os.environ.update(original_env)


@pytest.fixture
def mock_otlp_endpoint() -> str:
    """Mock OTLP端点"""
    return "localhost:4317"


@pytest.fixture(autouse=True)
def reset_global_providers():
    """每个测试后重置全局providers"""
    yield
    # 测试完成后重置
    try:
        trace.get_tracer_provider().shutdown()
    except:
        pass
    try:
        metrics.get_meter_provider().shutdown()
    except:
        pass
    try:
        _logs.get_logger_provider().shutdown()
    except:
        pass


# 测试辅助函数
def assert_span_attributes(span, expected_attributes: Dict[str, Any]):
    """断言Span属性"""
    actual_attributes = dict(span.attributes)
    for key, value in expected_attributes.items():
        assert key in actual_attributes, f"Missing attribute: {key}"
        assert actual_attributes[key] == value, f"Attribute {key}: expected {value}, got {actual_attributes[key]}"


def assert_metric_value(metric_data, expected_value: float, delta: float = 0.01):
    """断言Metric值"""
    for data_point in metric_data.data.data_points:
        assert abs(data_point.value - expected_value) < delta, \
            f"Metric value: expected {expected_value}, got {data_point.value}"


# 性能测试辅助
@pytest.fixture
def benchmark_threshold():
    """性能基准阈值"""
    return {
        "span_creation": 0.001,  # 1ms
        "metric_record": 0.0005,  # 0.5ms
        "log_emit": 0.001  # 1ms
    }

