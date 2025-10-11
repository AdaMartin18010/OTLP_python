"""
Azure OpenTelemetry集成

提供Azure云平台的OpenTelemetry自动集成,包括:
- Azure资源自动检测(VM, App Service, Container Instances, Functions)
- Azure Monitor集成
- Application Insights兼容性
- Azure SDK自动instrumentation

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import os
import logging
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.resources import Resource, get_aggregated_resources, ResourceDetector
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    BatchSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
    MetricExporter,
)
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import (
    ConsoleLogExporter,
    BatchLogRecordProcessor,
    LogExporter,
)
from opentelemetry.semconv.resource import ResourceAttributes

# Azure Monitor Exporter
try:
    from azure.monitor.opentelemetry.exporter import (
        AzureMonitorTraceExporter,
        AzureMonitorMetricExporter,
        AzureMonitorLogExporter,
    )
    _HAS_AZURE_MONITOR = True
except ImportError:
    _HAS_AZURE_MONITOR = False
    print("Warning: azure-monitor-opentelemetry-exporter not installed. Azure Monitor features will be limited.")

# OTLP Exporters
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    _HAS_OTLP_GRPC = True
except ImportError:
    _HAS_OTLP_GRPC = False

logger = logging.getLogger(__name__)


@dataclass
class AzureConfig:
    """Azure OpenTelemetry集成配置"""
    
    # Service information
    service_name: str = os.getenv("OTEL_SERVICE_NAME", "unknown-service")
    service_version: Optional[str] = os.getenv("OTEL_SERVICE_VERSION")
    deployment_environment: Optional[str] = os.getenv("OTEL_DEPLOYMENT_ENVIRONMENT")
    
    # Azure specific
    subscription_id: Optional[str] = os.getenv("AZURE_SUBSCRIPTION_ID")
    resource_group: Optional[str] = os.getenv("AZURE_RESOURCE_GROUP")
    region: str = os.getenv("AZURE_REGION", "eastus")
    
    # Azure Monitor
    enable_azure_monitor: bool = os.getenv("OTEL_AZURE_MONITOR_ENABLED", "false").lower() == "true"
    connection_string: Optional[str] = os.getenv("APPLICATIONINSIGHTS_CONNECTION_STRING")
    instrumentation_key: Optional[str] = os.getenv("APPINSIGHTS_INSTRUMENTATIONKEY")
    
    # Auto-detection
    auto_detect_resources: bool = True
    
    # OTLP fallback
    otlp_endpoint: Optional[str] = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    otlp_protocol: str = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc")
    
    # Custom attributes
    custom_resource_attributes: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_env(cls) -> "AzureConfig":
        """从环境变量创建配置"""
        return cls()


class AzureResourceDetector(ResourceDetector):
    """
    Azure资源检测器
    
    自动检测Azure环境信息:
    - Azure VM
    - Azure App Service
    - Azure Container Instances
    - Azure Functions
    """
    
    def detect(self) -> Resource:
        """检测Azure资源属性"""
        attributes = {}
        
        # 检测Azure VM
        vm_attrs = self._detect_azure_vm()
        if vm_attrs:
            attributes.update(vm_attrs)
        
        # 检测Azure App Service
        app_service_attrs = self._detect_app_service()
        if app_service_attrs:
            attributes.update(app_service_attrs)
        
        # 检测Azure Functions
        functions_attrs = self._detect_azure_functions()
        if functions_attrs:
            attributes.update(functions_attrs)
        
        # 检测Azure Container Instances
        aci_attrs = self._detect_azure_container_instances()
        if aci_attrs:
            attributes.update(aci_attrs)
        
        if attributes:
            logger.info(f"Detected Azure environment: {list(attributes.keys())}")
            return Resource.create(attributes)
        
        return Resource.get_empty()
    
    def _detect_azure_vm(self) -> Optional[Dict[str, Any]]:
        """检测Azure虚拟机环境"""
        # Azure VM环境变量通常不直接暴露
        # 需要通过Azure Instance Metadata Service (IMDS)查询
        # 这里提供简化的环境变量检测
        
        # 检查是否在Azure VM中运行
        # 实际应用应使用IMDS API: http://169.254.169.254/metadata/instance
        
        if os.path.exists("/var/lib/waagent/"):  # Azure Linux Agent存在
            return {
                ResourceAttributes.CLOUD_PROVIDER: "azure",
                ResourceAttributes.CLOUD_PLATFORM: "azure_vm",
                ResourceAttributes.CLOUD_REGION: os.getenv("AZURE_REGION", "unknown"),
                # 实际应从IMDS获取
                "azure.vm.id": os.getenv("AZURE_VM_ID", "unknown"),
                "azure.vm.size": os.getenv("AZURE_VM_SIZE", "unknown"),
            }
        
        return None
    
    def _detect_app_service(self) -> Optional[Dict[str, Any]]:
        """检测Azure App Service环境"""
        website_instance_id = os.getenv("WEBSITE_INSTANCE_ID")
        
        if website_instance_id:
            return {
                ResourceAttributes.CLOUD_PROVIDER: "azure",
                ResourceAttributes.CLOUD_PLATFORM: "azure_app_service",
                ResourceAttributes.CLOUD_REGION: os.getenv("WEBSITE_SITE_NAME", "").split("-")[-1] if "-" in os.getenv("WEBSITE_SITE_NAME", "") else "unknown",
                
                # App Service特定属性
                "azure.app_service.site_name": os.getenv("WEBSITE_SITE_NAME", ""),
                "azure.app_service.resource_group": os.getenv("WEBSITE_RESOURCE_GROUP", ""),
                "azure.app_service.instance_id": website_instance_id,
                "azure.app_service.slot": os.getenv("WEBSITE_SLOT_NAME", "production"),
                "azure.app_service.owner": os.getenv("WEBSITE_OWNER_NAME", ""),
                
                ResourceAttributes.SERVICE_INSTANCE_ID: website_instance_id,
            }
        
        return None
    
    def _detect_azure_functions(self) -> Optional[Dict[str, Any]]:
        """检测Azure Functions环境"""
        functions_worker_runtime = os.getenv("FUNCTIONS_WORKER_RUNTIME")
        
        if functions_worker_runtime:
            return {
                ResourceAttributes.CLOUD_PROVIDER: "azure",
                ResourceAttributes.CLOUD_PLATFORM: "azure_functions",
                ResourceAttributes.CLOUD_REGION: os.getenv("REGION_NAME", "unknown"),
                
                # FaaS属性
                ResourceAttributes.FAAS_NAME: os.getenv("WEBSITE_SITE_NAME", ""),
                ResourceAttributes.FAAS_VERSION: os.getenv("WEBSITE_SLOT_NAME", "$default"),
                ResourceAttributes.FAAS_INSTANCE: os.getenv("WEBSITE_INSTANCE_ID", ""),
                
                # Azure Functions特定
                "azure.functions.worker_runtime": functions_worker_runtime,
                "azure.functions.extension_version": os.getenv("FUNCTIONS_EXTENSION_VERSION", ""),
                "azure.functions.invocation_id": os.getenv("AZURE_FUNCTIONS_INVOCATION_ID", ""),
            }
        
        return None
    
    def _detect_azure_container_instances(self) -> Optional[Dict[str, Any]]:
        """检测Azure Container Instances环境"""
        # ACI通常通过环境变量标识
        aci_name = os.getenv("ACI_NAME") or os.getenv("CONTAINER_NAME")
        
        if aci_name and os.getenv("AZURE_CONTAINER_INSTANCE"):
            return {
                ResourceAttributes.CLOUD_PROVIDER: "azure",
                ResourceAttributes.CLOUD_PLATFORM: "azure_container_instances",
                ResourceAttributes.CLOUD_REGION: os.getenv("AZURE_REGION", "unknown"),
                
                # Container属性
                ResourceAttributes.CONTAINER_NAME: aci_name,
                ResourceAttributes.CONTAINER_ID: os.getenv("HOSTNAME", ""),
                
                # ACI特定
                "azure.aci.resource_group": os.getenv("AZURE_RESOURCE_GROUP", ""),
            }
        
        return None


class AzureOTelIntegration:
    """
    Azure OpenTelemetry集成类
    
    提供一键初始化和Azure特定功能。
    
    Example:
        >>> config = AzureConfig(
        ...     service_name="my-azure-app",
        ...     enable_azure_monitor=True,
        ...     connection_string="InstrumentationKey=..."
        ... )
        >>> azure_otel = AzureOTelIntegration(config)
        >>> azure_otel.initialize()
        >>> 
        >>> tracer = azure_otel.get_tracer(__name__)
        >>> with tracer.start_as_current_span("operation"):
        ...     # Your code here
        ...     pass
    """
    
    def __init__(self, config: AzureConfig):
        """
        初始化Azure OpenTelemetry集成
        
        Args:
            config: Azure配置
        """
        self.config = config
        self._resource: Optional[Resource] = None
        self._trace_provider: Optional[TracerProvider] = None
        self._meter_provider: Optional[MeterProvider] = None
        self._log_provider: Optional[LoggerProvider] = None
        self._is_initialized: bool = False
    
    def initialize(self):
        """初始化OpenTelemetry SDK，并应用Azure特定配置"""
        if self._is_initialized:
            logger.info("AzureOTelIntegration already initialized.")
            return
        
        logger.info(f"Initializing Azure OpenTelemetry Integration for service: {self.config.service_name}")
        
        # 1. Setup Resource
        self._resource = self._setup_resource()
        
        # 2. Setup Traces
        self._trace_provider = self._setup_trace_provider()
        trace.set_tracer_provider(self._trace_provider)
        logger.info("Trace provider initialized.")
        
        # 3. Setup Metrics
        self._meter_provider = self._setup_meter_provider()
        metrics.set_meter_provider(self._meter_provider)
        logger.info("Meter provider initialized.")
        
        # 4. Setup Logs
        self._log_provider = self._setup_log_provider()
        _logs.set_logger_provider(self._log_provider)
        logger.info("Log provider initialized.")
        
        self._is_initialized = True
        logger.info("Azure OpenTelemetry Integration initialized successfully.")
    
    def _setup_resource(self) -> Resource:
        """聚合Azure和通用资源属性"""
        base_resource = Resource.create({
            ResourceAttributes.SERVICE_NAME: self.config.service_name,
            ResourceAttributes.SERVICE_VERSION: self.config.service_version,
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: self.config.deployment_environment,
            
            # Azure基础属性
            ResourceAttributes.CLOUD_PROVIDER: "azure",
            ResourceAttributes.CLOUD_REGION: self.config.region,
            "azure.subscription.id": self.config.subscription_id,
            "azure.resource_group": self.config.resource_group,
            
            **self.config.custom_resource_attributes
        })
        
        # 移除None值
        base_resource = Resource.create({
            k: v for k, v in base_resource.attributes.items() if v is not None
        })
        
        if self.config.auto_detect_resources:
            logger.info("Auto-detecting Azure resources...")
            detected_resource = AzureResourceDetector().detect()
            resource = base_resource.merge(detected_resource)
        else:
            resource = base_resource
        
        logger.debug(f"Final Resource Attributes: {resource.attributes}")
        return resource
    
    def _setup_trace_provider(self) -> TracerProvider:
        """配置TracerProvider和SpanExporter"""
        provider = TracerProvider(resource=self._resource)
        
        # Azure Monitor Exporter
        if self.config.enable_azure_monitor and _HAS_AZURE_MONITOR:
            if self.config.connection_string:
                logger.info("Configuring Azure Monitor Trace Exporter...")
                azure_exporter = AzureMonitorTraceExporter(
                    connection_string=self.config.connection_string
                )
                provider.add_span_processor(BatchSpanProcessor(azure_exporter))
            else:
                logger.warning("Azure Monitor enabled but no connection string provided.")
        
        # OTLP Exporter (fallback or additional)
        if self.config.otlp_endpoint and _HAS_OTLP_GRPC:
            logger.info(f"Configuring OTLP Trace Exporter: {self.config.otlp_endpoint}")
            otlp_exporter = OTLPSpanExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        
        # Console Exporter (for debugging)
        if not self.config.enable_azure_monitor and not self.config.otlp_endpoint:
            logger.info("No exporters configured. Using ConsoleSpanExporter.")
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        
        return provider
    
    def _setup_meter_provider(self) -> MeterProvider:
        """配置MeterProvider和MetricExporter"""
        readers = []
        
        # Azure Monitor Exporter
        if self.config.enable_azure_monitor and _HAS_AZURE_MONITOR:
            if self.config.connection_string:
                logger.info("Configuring Azure Monitor Metric Exporter...")
                azure_exporter = AzureMonitorMetricExporter(
                    connection_string=self.config.connection_string
                )
                readers.append(PeriodicExportingMetricReader(azure_exporter, export_interval_millis=60000))
        
        # OTLP Exporter
        if self.config.otlp_endpoint and _HAS_OTLP_GRPC:
            logger.info(f"Configuring OTLP Metric Exporter: {self.config.otlp_endpoint}")
            otlp_exporter = OTLPMetricExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            readers.append(PeriodicExportingMetricReader(otlp_exporter, export_interval_millis=5000))
        
        # Console Exporter (for debugging)
        if not readers:
            logger.info("No metric exporters configured. Using ConsoleMetricExporter.")
            readers.append(PeriodicExportingMetricReader(ConsoleMetricExporter(), export_interval_millis=10000))
        
        provider = MeterProvider(resource=self._resource, metric_readers=readers)
        return provider
    
    def _setup_log_provider(self) -> LoggerProvider:
        """配置LoggerProvider和LogExporter"""
        provider = LoggerProvider(resource=self._resource)
        
        # Azure Monitor Exporter
        if self.config.enable_azure_monitor and _HAS_AZURE_MONITOR:
            if self.config.connection_string:
                logger.info("Configuring Azure Monitor Log Exporter...")
                azure_exporter = AzureMonitorLogExporter(
                    connection_string=self.config.connection_string
                )
                provider.add_log_record_processor(BatchLogRecordProcessor(azure_exporter))
        
        # OTLP Exporter
        if self.config.otlp_endpoint and _HAS_OTLP_GRPC:
            logger.info(f"Configuring OTLP Log Exporter: {self.config.otlp_endpoint}")
            otlp_exporter = OTLPLogExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            provider.add_log_record_processor(BatchLogRecordProcessor(otlp_exporter))
        
        # Console Exporter (for debugging)
        if not self.config.enable_azure_monitor and not self.config.otlp_endpoint:
            logger.info("No log exporters configured. Using ConsoleLogExporter.")
            provider.add_log_record_processor(BatchLogRecordProcessor(ConsoleLogExporter()))
        
        return provider
    
    def get_tracer(self, name: str, version: Optional[str] = None) -> trace.Tracer:
        """获取配置好的Tracer"""
        if not self._is_initialized:
            self.initialize()
        return trace.get_tracer(name, version)
    
    def get_meter(self, name: str, version: Optional[str] = None) -> metrics.Meter:
        """获取配置好的Meter"""
        if not self._is_initialized:
            self.initialize()
        return metrics.get_meter(name, version)
    
    def get_logger(self, name: str, version: Optional[str] = None) -> _logs.Logger:
        """获取配置好的Logger"""
        if not self._is_initialized:
            self.initialize()
        return _logs.get_logger(name, version)
    
    def shutdown(self):
        """关闭所有OpenTelemetry提供者"""
        if not self._is_initialized:
            return
        logger.info("Shutting down Azure OpenTelemetry Integration...")
        if self._trace_provider:
            self._trace_provider.shutdown()
        if self._meter_provider:
            self._meter_provider.shutdown()
        if self._log_provider:
            self._log_provider.shutdown()
        self._is_initialized = False
        logger.info("Azure OpenTelemetry Integration shutdown complete.")
    
    def force_flush(self, timeout_millis: int = 30000):
        """强制刷新所有待处理的遥测数据"""
        if self._trace_provider:
            self._trace_provider.force_flush(timeout_millis)
        if self._meter_provider:
            self._meter_provider.force_flush(timeout_millis)
        if self._log_provider:
            self._log_provider.force_flush(timeout_millis)


if __name__ == "__main__":
    import time
    
    logging.basicConfig(level=logging.INFO)
    print("=" * 80)
    print("Azure OpenTelemetry Integration Example")
    print("=" * 80)
    print()
    
    # Example 1: Basic initialization with Console Exporter
    print("1. Basic Initialization (Console Exporter)")
    print("-" * 80)
    
    azure_config_console = AzureConfig(
        service_name="my-azure-app-console",
        region="eastus",
        enable_azure_monitor=False,
        auto_detect_resources=False  # Disable for local testing
    )
    
    azure_otel_console = AzureOTelIntegration(azure_config_console)
    azure_otel_console.initialize()
    
    tracer_console = azure_otel_console.get_tracer(__name__)
    with tracer_console.start_as_current_span("console-operation"):
        logger.info("Performing a console operation in Azure context.")
        time.sleep(0.1)
    
    azure_otel_console.force_flush()
    azure_otel_console.shutdown()
    
    # Example 2: Azure Monitor (requires valid connection string)
    print("\n2. Azure Monitor Integration (Simulated)")
    print("-" * 80)
    
    # Simulate Azure App Service environment
    os.environ["WEBSITE_INSTANCE_ID"] = "sim-instance-123"
    os.environ["WEBSITE_SITE_NAME"] = "my-app-service"
    os.environ["WEBSITE_RESOURCE_GROUP"] = "my-rg"
    
    # Note: In real scenario, use actual connection string
    # connection_string = "InstrumentationKey=your-key;IngestionEndpoint=..."
    
    azure_config_monitor = AzureConfig(
        service_name="my-azure-app-service",
        region="eastus",
        enable_azure_monitor=False,  # Set to True with valid connection string
        # connection_string=connection_string,
        auto_detect_resources=True
    )
    
    azure_otel_monitor = AzureOTelIntegration(azure_config_monitor)
    azure_otel_monitor.initialize()
    
    tracer_monitor = azure_otel_monitor.get_tracer(__name__)
    meter_monitor = azure_otel_monitor.get_meter(__name__)
    
    # Create some telemetry
    request_counter = meter_monitor.create_counter(
        "http.server.requests",
        description="Total HTTP requests"
    )
    
    with tracer_monitor.start_as_current_span("http-request") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/api/users")
        request_counter.add(1, {"http.method": "GET", "http.status_code": 200})
        time.sleep(0.05)
    
    azure_otel_monitor.force_flush()
    azure_otel_monitor.shutdown()
    
    # Clean up environment variables
    del os.environ["WEBSITE_INSTANCE_ID"]
    del os.environ["WEBSITE_SITE_NAME"]
    del os.environ["WEBSITE_RESOURCE_GROUP"]
    
    print("\n" + "=" * 80)
    print("✅ Azure OpenTelemetry Integration Example Finished")
    print("=" * 80)
    print()
    print("To use Azure Monitor in production:")
    print("1. Install: pip install azure-monitor-opentelemetry-exporter")
    print("2. Set APPLICATIONINSIGHTS_CONNECTION_STRING environment variable")
    print("3. Set enable_azure_monitor=True in AzureConfig")

