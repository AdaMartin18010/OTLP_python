"""
AWS OpenTelemetry集成完整示例

这个模块展示如何将OpenTelemetry与AWS服务集成:
- AWS X-Ray: 分布式追踪
- CloudWatch Logs: 日志收集
- CloudWatch Metrics: 指标监控
- AWS Resource Detection: 自动检测EC2/ECS/EKS/Lambda环境
- IAM Authentication: 使用AWS凭证
- AWS Distro for OpenTelemetry (ADOT): 官方发行版集成

Author: OTLP Python实现团队
Date: 2025-10-10
Python Version: 3.11+
"""

import os
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass

from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes

# AWS Resource Detectors
try:
    from opentelemetry.resourcedetector.aws_ec2 import AwsEc2ResourceDetector
    from opentelemetry.resourcedetector.aws_ecs import AwsEcsResourceDetector
    from opentelemetry.resourcedetector.aws_eks import AwsEksResourceDetector
    from opentelemetry.resourcedetector.aws_lambda import AwsLambdaResourceDetector
    from opentelemetry.resourcedetector.aws_beanstalk import AwsBeanstalkResourceDetector
    AWS_RESOURCE_DETECTORS_AVAILABLE = True
except ImportError:
    AWS_RESOURCE_DETECTORS_AVAILABLE = False
    print("Warning: AWS resource detectors not available. Install: pip install opentelemetry-resourcedetector-aws")

# AWS X-Ray
try:
    from opentelemetry.sdk.extension.aws.trace import AwsXRayIdGenerator
    from opentelemetry.propagators.aws import AwsXRayPropagator
    AWS_XRAY_AVAILABLE = True
except ImportError:
    AWS_XRAY_AVAILABLE = False
    print("Warning: AWS X-Ray extensions not available. Install: pip install opentelemetry-sdk-extension-aws")

# OTLP Exporters
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    OTLP_EXPORTERS_AVAILABLE = True
except ImportError:
    OTLP_EXPORTERS_AVAILABLE = False
    print("Warning: OTLP exporters not available.")

from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor, ConsoleLogExporter


logger = logging.getLogger(__name__)


@dataclass
class AWSConfig:
    """AWS集成配置"""
    
    # AWS基础配置
    region: str = "us-west-2"
    account_id: Optional[str] = None
    
    # ADOT Collector配置
    otlp_endpoint: str = "localhost:4317"  # ADOT Collector endpoint
    use_tls: bool = True
    
    # AWS X-Ray配置
    enable_xray: bool = True
    xray_sampling_rate: float = 0.1  # 10% sampling
    
    # 资源检测
    auto_detect_resources: bool = True
    detect_ec2: bool = True
    detect_ecs: bool = True
    detect_eks: bool = True
    detect_lambda: bool = True
    detect_beanstalk: bool = True
    
    # 服务信息
    service_name: str = "aws-otel-service"
    service_version: str = "1.0.0"
    deployment_environment: str = "production"
    
    @classmethod
    def from_env(cls) -> 'AWSConfig':
        """从环境变量加载配置"""
        return cls(
            region=os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "us-west-2")),
            account_id=os.getenv("AWS_ACCOUNT_ID"),
            otlp_endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "localhost:4317"),
            use_tls=os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "false").lower() != "true",
            enable_xray=os.getenv("OTEL_AWS_XRAY_ENABLED", "true").lower() == "true",
            xray_sampling_rate=float(os.getenv("OTEL_AWS_XRAY_SAMPLING_RATE", "0.1")),
            auto_detect_resources=os.getenv("OTEL_AWS_RESOURCE_DETECTION_ENABLED", "true").lower() == "true",
            service_name=os.getenv("OTEL_SERVICE_NAME", "aws-otel-service"),
            service_version=os.getenv("OTEL_SERVICE_VERSION", "1.0.0"),
            deployment_environment=os.getenv("OTEL_DEPLOYMENT_ENVIRONMENT", "production"),
        )


class AWSOTelIntegration:
    """
    AWS OpenTelemetry集成管理器
    
    提供一键式AWS服务集成,包括:
    - 自动AWS资源检测(EC2/ECS/EKS/Lambda)
    - X-Ray ID生成和传播
    - ADOT Collector导出
    - CloudWatch集成
    
    Example:
        >>> config = AWSConfig(region="us-west-2")
        >>> integration = AWSOTelIntegration(config)
        >>> integration.initialize()
        >>> 
        >>> tracer = trace.get_tracer(__name__)
        >>> with tracer.start_as_current_span("aws-operation"):
        ...     # Your AWS SDK calls here
        ...     pass
    """
    
    def __init__(self, config: Optional[AWSConfig] = None):
        """
        初始化AWS集成
        
        Args:
            config: AWS配置(如果为None,从环境变量加载)
        """
        self.config = config or AWSConfig.from_env()
        self._initialized = False
        
        logger.info(f"AWSOTelIntegration created for region: {self.config.region}")
    
    def _detect_aws_resources(self) -> Resource:
        """
        检测AWS资源
        
        Returns:
            包含AWS资源属性的Resource对象
        """
        # 基础资源
        base_attrs = {
            ResourceAttributes.SERVICE_NAME: self.config.service_name,
            ResourceAttributes.SERVICE_VERSION: self.config.service_version,
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: self.config.deployment_environment,
            ResourceAttributes.CLOUD_PROVIDER: "aws",
            ResourceAttributes.CLOUD_REGION: self.config.region,
        }
        
        if self.config.account_id:
            base_attrs[ResourceAttributes.CLOUD_ACCOUNT_ID] = self.config.account_id
        
        resource = Resource.create(base_attrs)
        
        if not self.config.auto_detect_resources or not AWS_RESOURCE_DETECTORS_AVAILABLE:
            return resource
        
        # 检测各种AWS环境
        detectors = []
        
        if self.config.detect_ec2:
            detectors.append(AwsEc2ResourceDetector())
        
        if self.config.detect_ecs:
            detectors.append(AwsEcsResourceDetector())
        
        if self.config.detect_eks:
            detectors.append(AwsEksResourceDetector())
        
        if self.config.detect_lambda:
            detectors.append(AwsLambdaResourceDetector())
        
        if self.config.detect_beanstalk:
            detectors.append(AwsBeanstalkResourceDetector())
        
        # 合并检测到的资源
        for detector in detectors:
            try:
                detected = detector.detect()
                resource = resource.merge(detected)
                logger.debug(f"Detected resources from {detector.__class__.__name__}")
            except Exception as e:
                logger.warning(f"Failed to detect resources with {detector.__class__.__name__}: {e}")
        
        logger.info(f"Final resource attributes: {resource.attributes}")
        return resource
    
    def _setup_tracer_provider(self, resource: Resource) -> TracerProvider:
        """
        设置TracerProvider,包括AWS X-Ray支持
        
        Args:
            resource: Resource对象
        
        Returns:
            配置好的TracerProvider
        """
        # 使用X-Ray ID生成器(如果启用)
        if self.config.enable_xray and AWS_XRAY_AVAILABLE:
            id_generator = AwsXRayIdGenerator()
            logger.info("Using AWS X-Ray ID generator")
        else:
            id_generator = None
        
        # 创建TracerProvider
        provider = TracerProvider(
            resource=resource,
            id_generator=id_generator
        )
        
        # 配置导出器
        if OTLP_EXPORTERS_AVAILABLE:
            exporter = OTLPSpanExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=not self.config.use_tls
            )
            logger.info(f"Using OTLP exporter: {self.config.otlp_endpoint}")
        else:
            exporter = ConsoleSpanExporter()
            logger.warning("OTLP exporter not available, using console exporter")
        
        # 添加BatchSpanProcessor
        processor = BatchSpanProcessor(exporter)
        provider.add_span_processor(processor)
        
        return provider
    
    def _setup_meter_provider(self, resource: Resource) -> MeterProvider:
        """
        设置MeterProvider
        
        Args:
            resource: Resource对象
        
        Returns:
            配置好的MeterProvider
        """
        # 配置导出器
        if OTLP_EXPORTERS_AVAILABLE:
            exporter = OTLPMetricExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=not self.config.use_tls
            )
        else:
            exporter = ConsoleMetricExporter()
        
        # 创建MetricReader
        reader = PeriodicExportingMetricReader(
            exporter,
            export_interval_millis=60000  # 60秒
        )
        
        # 创建MeterProvider
        provider = MeterProvider(
            resource=resource,
            metric_readers=[reader]
        )
        
        return provider
    
    def _setup_logger_provider(self, resource: Resource) -> LoggerProvider:
        """
        设置LoggerProvider
        
        Args:
            resource: Resource对象
        
        Returns:
            配置好的LoggerProvider
        """
        provider = LoggerProvider(resource=resource)
        
        # 配置导出器
        if OTLP_EXPORTERS_AVAILABLE:
            exporter = OTLPLogExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=not self.config.use_tls
            )
        else:
            exporter = ConsoleLogExporter()
        
        # 添加BatchLogRecordProcessor
        processor = BatchLogRecordProcessor(exporter)
        provider.add_log_record_processor(processor)
        
        return provider
    
    def initialize(self):
        """
        初始化OpenTelemetry with AWS集成
        
        这个方法会:
        1. 检测AWS资源
        2. 配置TracerProvider (with X-Ray支持)
        3. 配置MeterProvider
        4. 配置LoggerProvider
        5. 设置全局propagator (X-Ray)
        """
        if self._initialized:
            logger.warning("AWSOTelIntegration already initialized")
            return
        
        logger.info("Initializing AWS OpenTelemetry integration...")
        
        # 1. 检测资源
        resource = self._detect_aws_resources()
        
        # 2. 设置TracerProvider
        tracer_provider = self._setup_tracer_provider(resource)
        trace.set_tracer_provider(tracer_provider)
        logger.info("TracerProvider initialized")
        
        # 3. 设置MeterProvider
        meter_provider = self._setup_meter_provider(resource)
        metrics.set_meter_provider(meter_provider)
        logger.info("MeterProvider initialized")
        
        # 4. 设置LoggerProvider
        logger_provider = self._setup_logger_provider(resource)
        _logs.set_logger_provider(logger_provider)
        logger.info("LoggerProvider initialized")
        
        # 5. 设置X-Ray Propagator
        if self.config.enable_xray and AWS_XRAY_AVAILABLE:
            from opentelemetry.propagate import set_global_textmap
            set_global_textmap(AwsXRayPropagator())
            logger.info("AWS X-Ray propagator configured")
        
        self._initialized = True
        logger.info("✅ AWS OpenTelemetry integration initialized successfully")
    
    def get_tracer(self, name: str, version: Optional[str] = None) -> trace.Tracer:
        """获取Tracer"""
        if not self._initialized:
            raise RuntimeError("AWSOTelIntegration not initialized. Call initialize() first.")
        return trace.get_tracer(name, version)
    
    def get_meter(self, name: str, version: Optional[str] = None) -> metrics.Meter:
        """获取Meter"""
        if not self._initialized:
            raise RuntimeError("AWSOTelIntegration not initialized. Call initialize() first.")
        return metrics.get_meter(name, version)
    
    def shutdown(self):
        """关闭集成,释放资源"""
        if not self._initialized:
            return
        
        logger.info("Shutting down AWS OpenTelemetry integration...")
        
        # 获取providers并关闭
        tracer_provider = trace.get_tracer_provider()
        if hasattr(tracer_provider, 'shutdown'):
            tracer_provider.shutdown()
        
        meter_provider = metrics.get_meter_provider()
        if hasattr(meter_provider, 'shutdown'):
            meter_provider.shutdown()
        
        logger_provider = _logs.get_logger_provider()
        if hasattr(logger_provider, 'shutdown'):
            logger_provider.shutdown()
        
        self._initialized = False
        logger.info("AWS OpenTelemetry integration shut down")


def create_aws_instrumented_lambda_handler(handler_func):
    """
    装饰器: 为AWS Lambda函数添加OpenTelemetry instrumentation
    
    Example:
        >>> @create_aws_instrumented_lambda_handler
        >>> def lambda_handler(event, context):
        ...     # Your Lambda code here
        ...     return {"statusCode": 200}
    """
    import functools
    
    @functools.wraps(handler_func)
    def instrumented_handler(event, context):
        # 初始化(Lambda冷启动时)
        if not hasattr(instrumented_handler, '_aws_otel_initialized'):
            config = AWSConfig.from_env()
            integration = AWSOTelIntegration(config)
            integration.initialize()
            instrumented_handler._aws_otel_initialized = True
            instrumented_handler._integration = integration
        
        # 获取tracer
        tracer = trace.get_tracer(__name__)
        
        # 创建span
        with tracer.start_as_current_span(
            f"lambda.{context.function_name}",
            kind=trace.SpanKind.SERVER
        ) as span:
            # 添加Lambda属性
            span.set_attribute("faas.execution", context.request_id)
            span.set_attribute("faas.name", context.function_name)
            span.set_attribute("faas.version", context.function_version)
            span.set_attribute("cloud.provider", "aws")
            span.set_attribute("cloud.platform", "aws_lambda")
            
            # 执行handler
            try:
                result = handler_func(event, context)
                span.set_status(trace.Status(trace.StatusCode.OK))
                return result
            except Exception as e:
                span.record_exception(e)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                ))
                raise
    
    return instrumented_handler


# === 示例用法 ===

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    print("=" * 80)
    print("AWS OpenTelemetry集成示例")
    print("=" * 80)
    print()
    
    # 示例1: 基础集成
    print("1. 基础AWS集成")
    print("-" * 80)
    
    config = AWSConfig(
        region="us-west-2",
        service_name="demo-service",
        otlp_endpoint="localhost:4317",
        enable_xray=True
    )
    
    integration = AWSOTelIntegration(config)
    integration.initialize()
    
    # 获取tracer和meter
    tracer = integration.get_tracer(__name__)
    meter = integration.get_meter(__name__)
    
    # 创建span
    with tracer.start_as_current_span("aws-sdk-call") as span:
        span.set_attribute("aws.service", "s3")
        span.set_attribute("aws.operation", "GetObject")
        span.set_attribute("aws.bucket", "my-bucket")
        print("Created AWS SDK span")
    
    # 创建metric
    request_counter = meter.create_counter(
        "aws.sdk.requests",
        description="AWS SDK requests",
        unit="1"
    )
    request_counter.add(1, {"service": "s3", "operation": "GetObject"})
    print("Recorded AWS SDK metric")
    
    # 清理
    integration.shutdown()
    
    print()
    print("=" * 80)
    print("✅ 示例完成!")
    print("=" * 80)
    print()
    print("注意事项:")
    print("1. 确保安装了AWS resource detectors:")
    print("   pip install opentelemetry-resourcedetector-aws")
    print("2. 确保安装了AWS X-Ray extensions:")
    print("   pip install opentelemetry-sdk-extension-aws")
    print("3. 在AWS环境中运行时,会自动检测EC2/ECS/EKS/Lambda资源")
    print("4. 需要配置ADOT Collector接收OTLP数据")

