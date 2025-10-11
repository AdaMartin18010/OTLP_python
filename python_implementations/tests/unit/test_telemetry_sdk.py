"""
测试TelemetrySDK核心功能
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from opentelemetry import trace, metrics, _logs


class TestTelemetrySDKInitialization:
    """测试TelemetrySDK初始化"""
    
    @pytest.mark.unit
    def test_sdk_creates_with_service_name(self):
        """测试SDK可以使用服务名创建"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            assert sdk.service_name == "test-service"
            assert sdk.service_version is None
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_creates_with_full_config(self):
        """测试SDK可以使用完整配置创建"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(
                service_name="test-service",
                service_version="1.0.0",
                deployment_environment="test",
                otlp_endpoint="localhost:4317"
            )
            assert sdk.service_name == "test-service"
            assert sdk.service_version == "1.0.0"
            assert sdk.deployment_environment == "test"
            assert sdk.otlp_endpoint == "localhost:4317"
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_initialize_creates_providers(self):
        """测试SDK初始化创建所有providers"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            # 验证providers已创建
            assert sdk._trace_provider is not None
            assert sdk._meter_provider is not None
            assert sdk._log_provider is not None
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_get_tracer(self):
        """测试获取Tracer"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            tracer = sdk.get_tracer(__name__)
            assert tracer is not None
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_get_meter(self):
        """测试获取Meter"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            meter = sdk.get_meter(__name__)
            assert meter is not None
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_get_logger(self):
        """测试获取Logger"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            
            logger = sdk.get_logger(__name__)
            assert logger is not None
            
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_shutdown_cleans_up(self):
        """测试SDK shutdown清理资源"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            sdk.shutdown()
            
            # shutdown后应该清理标志
            assert sdk._is_initialized == False
        except ImportError:
            pytest.skip("TelemetrySDK not found")
    
    @pytest.mark.unit
    def test_sdk_double_initialize(self):
        """测试重复初始化不会出错"""
        try:
            from python_implementations.04_core_components.telemetry_sdk import TelemetrySDK
            
            sdk = TelemetrySDK(service_name="test-service")
            sdk.initialize()
            sdk.initialize()  # 第二次初始化应该被忽略
            
            assert sdk._is_initialized == True
            sdk.shutdown()
        except ImportError:
            pytest.skip("TelemetrySDK not found")


class TestTelemetrySDKTracing:
    """测试TelemetrySDK追踪功能"""
    
    @pytest.mark.unit
    def test_create_span(self, tracer):
        """测试创建Span"""
        with tracer.start_as_current_span("test-span") as span:
            assert span is not None
            assert span.name == "test-span"
    
    @pytest.mark.unit
    def test_span_with_attributes(self, tracer, sample_span_attributes):
        """测试带属性的Span"""
        with tracer.start_as_current_span("test-span") as span:
            for key, value in sample_span_attributes.items():
                span.set_attribute(key, value)
            
            # 验证属性已设置
            assert len(span.attributes) > 0
    
    @pytest.mark.unit
    def test_nested_spans(self, tracer):
        """测试嵌套Span"""
        with tracer.start_as_current_span("parent-span") as parent:
            parent_context = parent.get_span_context()
            
            with tracer.start_as_current_span("child-span") as child:
                child_context = child.get_span_context()
                
                # 验证trace_id相同
                assert parent_context.trace_id == child_context.trace_id
                # 验证span_id不同
                assert parent_context.span_id != child_context.span_id
    
    @pytest.mark.unit
    def test_span_add_event(self, tracer):
        """测试Span添加事件"""
        with tracer.start_as_current_span("test-span") as span:
            span.add_event("test-event", {"key": "value"})
            # Event已添加,不抛异常即为成功
    
    @pytest.mark.unit
    def test_span_record_exception(self, tracer):
        """测试Span记录异常"""
        with tracer.start_as_current_span("test-span") as span:
            try:
                raise ValueError("Test exception")
            except ValueError as e:
                span.record_exception(e)
                span.set_status(trace.Status(trace.StatusCode.ERROR))
        
        # 异常已记录,不抛异常即为成功


class TestTelemetrySDKMetrics:
    """测试TelemetrySDK指标功能"""
    
    @pytest.mark.unit
    def test_create_counter(self, meter):
        """测试创建Counter"""
        counter = meter.create_counter(
            name="test.counter",
            description="Test counter",
            unit="1"
        )
        assert counter is not None
        counter.add(1, {"label": "value"})
    
    @pytest.mark.unit
    def test_create_up_down_counter(self, meter):
        """测试创建UpDownCounter"""
        counter = meter.create_up_down_counter(
            name="test.updowncounter",
            description="Test up down counter",
            unit="1"
        )
        assert counter is not None
        counter.add(1, {"label": "value"})
        counter.add(-1, {"label": "value"})
    
    @pytest.mark.unit
    def test_create_histogram(self, meter):
        """测试创建Histogram"""
        histogram = meter.create_histogram(
            name="test.histogram",
            description="Test histogram",
            unit="ms"
        )
        assert histogram is not None
        histogram.record(100.5, {"label": "value"})
    
    @pytest.mark.unit
    def test_counter_with_attributes(self, meter, sample_metric_attributes):
        """测试Counter带属性"""
        counter = meter.create_counter("test.counter")
        counter.add(1, sample_metric_attributes)
        counter.add(5, sample_metric_attributes)
        # 添加成功,不抛异常即为成功


class TestTelemetrySDKLogs:
    """测试TelemetrySDK日志功能"""
    
    @pytest.mark.unit
    def test_emit_log(self, otel_logger):
        """测试发送日志"""
        import logging
        otel_logger.emit(logging.LogRecord(
            name="test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg="Test log message",
            args=(),
            exc_info=None
        ))
        # 日志已发送,不抛异常即为成功


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

