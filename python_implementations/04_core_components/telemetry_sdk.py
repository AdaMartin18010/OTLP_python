"""
OpenTelemetry SDK统一封装

这个模块提供了一个统一的、易用的API来初始化和配置OpenTelemetry SDK,
包括Traces、Metrics和Logs的完整配置。

核心特性:
- 一键初始化: 一个函数调用即可配置所有遥测
- 自动资源检测: 自动收集服务、主机、容器等信息
- 多种导出器: 支持Console、OTLP(gRPC/HTTP)、Jaeger等
- 灵活配置: 支持环境变量、配置文件、代码配置
- 生产就绪: 包含最佳实践和性能优化

Author: OTLP Python实现团队
Date: 2025-10-10
Python Version: 3.11+
"""

import os
import logging
from typing import Optional, List, Dict, Any, Literal
from dataclasses import dataclass, field

from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider, SpanProcessor
from opentelemetry.sdk.trace.export import (
    SpanExporter,
    BatchSpanProcessor,
    ConsoleSpanExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    MetricReader,
    PeriodicExportingMetricReader,
    ConsoleMetricExporter,
)
from opentelemetry.sdk.resources import Resource, ResourceDetector
from opentelemetry.semconv.resource import ResourceAttributes

from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LogRecordProcessor
from opentelemetry.sdk._logs.export import (
    LogExporter,
    BatchLogRecordProcessor,
    ConsoleLogExporter,
)

# OTLP exporters
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter as GRPCSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter as GRPCMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter as GRPCLogExporter
    OTLP_GRPC_AVAILABLE = True
except ImportError:
    OTLP_GRPC_AVAILABLE = False

try:
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter as HTTPSpanExporter
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter as HTTPMetricExporter
    from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter as HTTPLogExporter
    OTLP_HTTP_AVAILABLE = True
except ImportError:
    OTLP_HTTP_AVAILABLE = False

# Jaeger exporter
try:
    from opentelemetry.exporter.jaeger.thrift import JaegerExporter
    JAEGER_AVAILABLE = True
except ImportError:
    JAEGER_AVAILABLE = False

# Prometheus exporter
try:
    from opentelemetry.exporter.prometheus import PrometheusMetricReader
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

# Resource detectors
try:
    from opentelemetry.sdk.resources import (
        ProcessResourceDetector,
        OTELResourceDetector,
    )
    RESOURCE_DETECTORS_AVAILABLE = True
except ImportError:
    RESOURCE_DETECTORS_AVAILABLE = False


logger = logging.getLogger(__name__)


ExporterType = Literal["console", "otlp-grpc", "otlp-http", "jaeger"]


@dataclass
class TelemetryConfig:
    """遥测配置"""
    
    # Service信息
    service_name: str = "unknown-service"
    service_version: str = "1.0.0"
    service_namespace: Optional[str] = None
    deployment_environment: str = "development"
    
    # Traces配置
    enable_traces: bool = True
    trace_exporter: ExporterType = "console"
    trace_endpoint: Optional[str] = None
    
    # Metrics配置
    enable_metrics: bool = True
    metric_exporter: ExporterType = "console"
    metric_endpoint: Optional[str] = None
    metric_export_interval_millis: int = 60000  # 60秒
    
    # Logs配置
    enable_logs: bool = True
    log_exporter: ExporterType = "console"
    log_endpoint: Optional[str] = None
    
    # Resource配置
    auto_detect_resources: bool = True
    custom_resource_attributes: Dict[str, Any] = field(default_factory=dict)
    
    # 性能配置
    batch_export: bool = True
    max_export_batch_size: int = 512
    max_queue_size: int = 2048
    schedule_delay_millis: int = 5000
    export_timeout_millis: int = 30000
    
    # 开发配置
    debug: bool = False
    
    @classmethod
    def from_env(cls) -> "TelemetryConfig":
        """从环境变量加载配置"""
        return cls(
            service_name=os.getenv("OTEL_SERVICE_NAME", "unknown-service"),
            service_version=os.getenv("SERVICE_VERSION", "1.0.0"),
            service_namespace=os.getenv("OTEL_SERVICE_NAMESPACE"),
            deployment_environment=os.getenv("OTEL_DEPLOYMENT_ENVIRONMENT", "development"),
            
            enable_traces=os.getenv("OTEL_TRACES_ENABLED", "true").lower() == "true",
            trace_exporter=os.getenv("OTEL_TRACES_EXPORTER", "console"),
            trace_endpoint=os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT"),
            
            enable_metrics=os.getenv("OTEL_METRICS_ENABLED", "true").lower() == "true",
            metric_exporter=os.getenv("OTEL_METRICS_EXPORTER", "console"),
            metric_endpoint=os.getenv("OTEL_EXPORTER_OTLP_METRICS_ENDPOINT"),
            
            enable_logs=os.getenv("OTEL_LOGS_ENABLED", "true").lower() == "true",
            log_exporter=os.getenv("OTEL_LOGS_EXPORTER", "console"),
            log_endpoint=os.getenv("OTEL_EXPORTER_OTLP_LOGS_ENDPOINT"),
            
            debug=os.getenv("OTEL_DEBUG", "false").lower() == "true",
        )


class TelemetrySDK:
    """
    OpenTelemetry SDK统一封装
    
    提供简单的API来初始化和管理OpenTelemetry SDK。
    
    Example:
        >>> config = TelemetryConfig(
        ...     service_name="my-service",
        ...     trace_exporter="otlp-grpc",
        ...     trace_endpoint="localhost:4317"
        ... )
        >>> sdk = TelemetrySDK(config)
        >>> sdk.start()
        >>> 
        >>> tracer = sdk.get_tracer(__name__)
        >>> meter = sdk.get_meter(__name__)
        >>> 
        >>> # 你的应用代码
        >>> 
        >>> sdk.shutdown()
    """
    
    def __init__(self, config: Optional[TelemetryConfig] = None):
        """
        初始化SDK
        
        Args:
            config: 配置对象,如果为None则从环境变量加载
        """
        self.config = config or TelemetryConfig.from_env()
        self._trace_provider: Optional[TracerProvider] = None
        self._meter_provider: Optional[MeterProvider] = None
        self._logger_provider: Optional[LoggerProvider] = None
        self._started = False
        
        if self.config.debug:
            logging.basicConfig(level=logging.DEBUG)
            logger.setLevel(logging.DEBUG)
    
    def start(self) -> "TelemetrySDK":
        """
        启动SDK
        
        Returns:
            self (链式调用)
        """
        if self._started:
            logger.warning("TelemetrySDK already started")
            return self
        
        logger.info(f"Starting TelemetrySDK for service: {self.config.service_name}")
        
        # 创建Resource
        resource = self._create_resource()
        
        # 初始化Traces
        if self.config.enable_traces:
            self._trace_provider = self._create_trace_provider(resource)
            trace.set_tracer_provider(self._trace_provider)
            logger.info(f"Traces enabled with {self.config.trace_exporter} exporter")
        
        # 初始化Metrics
        if self.config.enable_metrics:
            self._meter_provider = self._create_meter_provider(resource)
            metrics.set_meter_provider(self._meter_provider)
            logger.info(f"Metrics enabled with {self.config.metric_exporter} exporter")
        
        # 初始化Logs
        if self.config.enable_logs:
            self._logger_provider = self._create_logger_provider(resource)
            set_logger_provider(self._logger_provider)
            logger.info(f"Logs enabled with {self.config.log_exporter} exporter")
        
        self._started = True
        logger.info("TelemetrySDK started successfully")
        
        return self
    
    def shutdown(self):
        """关闭SDK并清理资源"""
        if not self._started:
            return
        
        logger.info("Shutting down TelemetrySDK...")
        
        if self._trace_provider:
            self._trace_provider.shutdown()
            logger.debug("Trace provider shutdown")
        
        if self._meter_provider:
            self._meter_provider.shutdown()
            logger.debug("Meter provider shutdown")
        
        if self._logger_provider:
            self._logger_provider.shutdown()
            logger.debug("Logger provider shutdown")
        
        self._started = False
        logger.info("TelemetrySDK shutdown complete")
    
    def force_flush(self, timeout_millis: int = 30000):
        """
        强制导出所有待处理的遥测数据
        
        Args:
            timeout_millis: 超时时间(毫秒)
        """
        if self._trace_provider:
            self._trace_provider.force_flush(timeout_millis)
        
        if self._meter_provider:
            self._meter_provider.force_flush(timeout_millis)
        
        if self._logger_provider:
            self._logger_provider.force_flush(timeout_millis)
    
    def get_tracer(self, name: str, version: Optional[str] = None):
        """获取Tracer"""
        if not self._trace_provider:
            logger.warning("Traces not enabled, returning no-op tracer")
            return trace.get_tracer(name, version)
        return self._trace_provider.get_tracer(name, version)
    
    def get_meter(self, name: str, version: Optional[str] = None):
        """获取Meter"""
        if not self._meter_provider:
            logger.warning("Metrics not enabled, returning no-op meter")
            return metrics.get_meter(name, version)
        return self._meter_provider.get_meter(name, version)
    
    def get_logger(self, name: str, version: Optional[str] = None):
        """获取Logger"""
        if not self._logger_provider:
            logger.warning("Logs not enabled, returning no-op logger")
            from opentelemetry._logs import get_logger
            return get_logger(name, version)
        return self._logger_provider.get_logger(name, version)
    
    # === 内部方法 ===
    
    def _create_resource(self) -> Resource:
        """创建Resource"""
        attributes = {
            ResourceAttributes.SERVICE_NAME: self.config.service_name,
            ResourceAttributes.SERVICE_VERSION: self.config.service_version,
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: self.config.deployment_environment,
        }
        
        if self.config.service_namespace:
            attributes[ResourceAttributes.SERVICE_NAMESPACE] = self.config.service_namespace
        
        # 添加自定义属性
        attributes.update(self.config.custom_resource_attributes)
        
        resource = Resource.create(attributes)
        
        # 自动检测资源
        if self.config.auto_detect_resources and RESOURCE_DETECTORS_AVAILABLE:
            detectors = [
                ProcessResourceDetector(),
                OTELResourceDetector(),
            ]
            
            for detector in detectors:
                try:
                    detected = detector.detect()
                    resource = resource.merge(detected)
                except Exception as e:
                    logger.warning(f"Resource detector {detector.__class__.__name__} failed: {e}")
        
        logger.debug(f"Created resource: {resource.attributes}")
        return resource
    
    def _create_trace_provider(self, resource: Resource) -> TracerProvider:
        """创建TracerProvider"""
        provider = TracerProvider(resource=resource)
        
        # 创建Span导出器
        exporter = self._create_span_exporter()
        
        # 创建SpanProcessor
        if self.config.batch_export:
            processor = BatchSpanProcessor(
                exporter,
                max_export_batch_size=self.config.max_export_batch_size,
                max_queue_size=self.config.max_queue_size,
                schedule_delay_millis=self.config.schedule_delay_millis,
                export_timeout_millis=self.config.export_timeout_millis,
            )
        else:
            from opentelemetry.sdk.trace.export import SimpleSpanProcessor
            processor = SimpleSpanProcessor(exporter)
        
        provider.add_span_processor(processor)
        
        return provider
    
    def _create_span_exporter(self) -> SpanExporter:
        """创建Span导出器"""
        exporter_type = self.config.trace_exporter
        
        if exporter_type == "console":
            return ConsoleSpanExporter()
        
        elif exporter_type == "otlp-grpc":
            if not OTLP_GRPC_AVAILABLE:
                raise RuntimeError("OTLP gRPC exporter not available. Install: pip install opentelemetry-exporter-otlp-proto-grpc")
            
            endpoint = self.config.trace_endpoint or "localhost:4317"
            return GRPCSpanExporter(endpoint=endpoint, insecure=True)
        
        elif exporter_type == "otlp-http":
            if not OTLP_HTTP_AVAILABLE:
                raise RuntimeError("OTLP HTTP exporter not available. Install: pip install opentelemetry-exporter-otlp-proto-http")
            
            endpoint = self.config.trace_endpoint or "http://localhost:4318/v1/traces"
            return HTTPSpanExporter(endpoint=endpoint)
        
        elif exporter_type == "jaeger":
            if not JAEGER_AVAILABLE:
                raise RuntimeError("Jaeger exporter not available. Install: pip install opentelemetry-exporter-jaeger")
            
            return JaegerExporter()
        
        else:
            raise ValueError(f"Unknown trace exporter: {exporter_type}")
    
    def _create_meter_provider(self, resource: Resource) -> MeterProvider:
        """创建MeterProvider"""
        # 创建Metric导出器和Reader
        reader = self._create_metric_reader()
        
        provider = MeterProvider(resource=resource, metric_readers=[reader])
        
        return provider
    
    def _create_metric_reader(self) -> MetricReader:
        """创建Metric Reader"""
        exporter_type = self.config.metric_exporter
        
        if exporter_type == "console":
            exporter = ConsoleMetricExporter()
            return PeriodicExportingMetricReader(
                exporter,
                export_interval_millis=self.config.metric_export_interval_millis
            )
        
        elif exporter_type == "otlp-grpc":
            if not OTLP_GRPC_AVAILABLE:
                raise RuntimeError("OTLP gRPC exporter not available")
            
            endpoint = self.config.metric_endpoint or "localhost:4317"
            exporter = GRPCMetricExporter(endpoint=endpoint, insecure=True)
            return PeriodicExportingMetricReader(
                exporter,
                export_interval_millis=self.config.metric_export_interval_millis
            )
        
        elif exporter_type == "otlp-http":
            if not OTLP_HTTP_AVAILABLE:
                raise RuntimeError("OTLP HTTP exporter not available")
            
            endpoint = self.config.metric_endpoint or "http://localhost:4318/v1/metrics"
            exporter = HTTPMetricExporter(endpoint=endpoint)
            return PeriodicExportingMetricReader(
                exporter,
                export_interval_millis=self.config.metric_export_interval_millis
            )
        
        elif exporter_type == "prometheus":
            if not PROMETHEUS_AVAILABLE:
                raise RuntimeError("Prometheus exporter not available. Install: pip install opentelemetry-exporter-prometheus")
            
            return PrometheusMetricReader()
        
        else:
            raise ValueError(f"Unknown metric exporter: {exporter_type}")
    
    def _create_logger_provider(self, resource: Resource) -> LoggerProvider:
        """创建LoggerProvider"""
        provider = LoggerProvider(resource=resource)
        
        # 创建Log导出器
        exporter = self._create_log_exporter()
        
        # 创建LogRecordProcessor
        if self.config.batch_export:
            processor = BatchLogRecordProcessor(exporter)
        else:
            from opentelemetry.sdk._logs.export import SimpleLogRecordProcessor
            processor = SimpleLogRecordProcessor(exporter)
        
        provider.add_log_record_processor(processor)
        
        return provider
    
    def _create_log_exporter(self) -> LogExporter:
        """创建Log导出器"""
        exporter_type = self.config.log_exporter
        
        if exporter_type == "console":
            return ConsoleLogExporter()
        
        elif exporter_type == "otlp-grpc":
            if not OTLP_GRPC_AVAILABLE:
                raise RuntimeError("OTLP gRPC exporter not available")
            
            endpoint = self.config.log_endpoint or "localhost:4317"
            return GRPCLogExporter(endpoint=endpoint, insecure=True)
        
        elif exporter_type == "otlp-http":
            if not OTLP_HTTP_AVAILABLE:
                raise RuntimeError("OTLP HTTP exporter not available")
            
            endpoint = self.config.log_endpoint or "http://localhost:4318/v1/logs"
            return HTTPLogExporter(endpoint=endpoint)
        
        else:
            raise ValueError(f"Unknown log exporter: {exporter_type}")


# === 便捷函数 ===

def init_telemetry(
    service_name: str,
    service_version: str = "1.0.0",
    exporter: ExporterType = "console",
    endpoint: Optional[str] = None,
    **kwargs
) -> TelemetrySDK:
    """
    快速初始化遥测
    
    Args:
        service_name: 服务名称
        service_version: 服务版本
        exporter: 导出器类型
        endpoint: 导出器端点
        **kwargs: 其他配置参数
    
    Returns:
        TelemetrySDK实例
    
    Example:
        >>> sdk = init_telemetry(
        ...     service_name="my-service",
        ...     exporter="otlp-grpc",
        ...     endpoint="localhost:4317"
        ... )
        >>> tracer = sdk.get_tracer(__name__)
    """
    config = TelemetryConfig(
        service_name=service_name,
        service_version=service_version,
        trace_exporter=exporter,
        trace_endpoint=endpoint,
        metric_exporter=exporter,
        metric_endpoint=endpoint,
        log_exporter=exporter,
        log_endpoint=endpoint,
        **kwargs
    )
    
    sdk = TelemetrySDK(config)
    sdk.start()
    
    return sdk


# === 示例用法 ===

if __name__ == "__main__":
    print("=" * 80)
    print("OpenTelemetry SDK统一封装示例")
    print("=" * 80)
    print()
    
    # 示例1: 快速初始化
    print("1. Quick initialization")
    print("-" * 80)
    sdk = init_telemetry(service_name="demo-service", exporter="console")
    
    tracer = sdk.get_tracer(__name__)
    meter = sdk.get_meter(__name__)
    
    # 创建Span
    with tracer.start_as_current_span("demo-operation") as span:
        span.set_attribute("demo.attr", "value")
        print("Created span")
    
    # 创建Metrics
    counter = meter.create_counter("demo.requests", description="Demo requests")
    counter.add(1, {"endpoint": "/api"})
    print("Recorded metric")
    
    # 清理
    sdk.force_flush()
    sdk.shutdown()
    
    print()
    print("=" * 80)
    print("✅ Demo completed!")
    print("=" * 80)

