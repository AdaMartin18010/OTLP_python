"""
GCP (Google Cloud Platform) OpenTelemetry集成

提供GCP云平台的OpenTelemetry自动集成,包括:
- GCP资源自动检测(Compute Engine, App Engine, Cloud Run, Cloud Functions)
- Cloud Trace集成
- Cloud Monitoring集成
- Cloud Logging集成

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import os
import json
import logging
import requests
from typing import Optional, Dict, Any
from dataclasses import dataclass, field

from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.resources import Resource, ResourceDetector
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    ConsoleSpanExporter,
    BatchSpanProcessor,
)
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    ConsoleMetricExporter,
    PeriodicExportingMetricReader,
)
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import (
    ConsoleLogExporter,
    BatchLogRecordProcessor,
)
from opentelemetry.semconv.resource import ResourceAttributes

# GCP Cloud Trace Exporter
try:
    from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter
    _HAS_CLOUD_TRACE = True
except ImportError:
    _HAS_CLOUD_TRACE = False
    print("Warning: opentelemetry-exporter-gcp-trace not installed. Cloud Trace features will be limited.")

# GCP Cloud Monitoring Exporter
try:
    from opentelemetry.exporter.cloud_monitoring import CloudMonitoringMetricsExporter
    _HAS_CLOUD_MONITORING = True
except ImportError:
    _HAS_CLOUD_MONITORING = False
    print("Warning: opentelemetry-exporter-gcp-monitoring not installed. Cloud Monitoring features will be limited.")

# OTLP Exporters (fallback)
try:
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    _HAS_OTLP_GRPC = True
except ImportError:
    _HAS_OTLP_GRPC = False

logger = logging.getLogger(__name__)


@dataclass
class GCPConfig:
    """GCP OpenTelemetry集成配置"""
    
    # Service information
    service_name: str = os.getenv("OTEL_SERVICE_NAME", "unknown-service")
    service_version: Optional[str] = os.getenv("OTEL_SERVICE_VERSION")
    deployment_environment: Optional[str] = os.getenv("OTEL_DEPLOYMENT_ENVIRONMENT")
    
    # GCP specific
    project_id: Optional[str] = os.getenv("GCP_PROJECT") or os.getenv("GOOGLE_CLOUD_PROJECT")
    region: str = os.getenv("GCP_REGION", "us-central1")
    
    # Cloud Trace
    enable_cloud_trace: bool = os.getenv("OTEL_GCP_CLOUD_TRACE_ENABLED", "false").lower() == "true"
    
    # Cloud Monitoring
    enable_cloud_monitoring: bool = os.getenv("OTEL_GCP_CLOUD_MONITORING_ENABLED", "false").lower() == "true"
    
    # Auto-detection
    auto_detect_resources: bool = True
    
    # OTLP fallback
    otlp_endpoint: Optional[str] = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")
    otlp_protocol: str = os.getenv("OTEL_EXPORTER_OTLP_PROTOCOL", "grpc")
    
    # Custom attributes
    custom_resource_attributes: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_env(cls) -> "GCPConfig":
        """从环境变量创建配置"""
        return cls()


class GCPResourceDetector(ResourceDetector):
    """
    GCP资源检测器
    
    自动检测GCP环境信息:
    - Google Compute Engine (GCE)
    - Google App Engine (GAE)
    - Google Cloud Run
    - Google Cloud Functions
    - Google Kubernetes Engine (GKE)
    """
    
    # GCP Metadata Server
    METADATA_URL = "http://metadata.google.internal/computeMetadata/v1/"
    METADATA_HEADERS = {"Metadata-Flavor": "Google"}
    
    def detect(self) -> Resource:
        """检测GCP资源属性"""
        attributes = {}
        
        # 首先检测是否在GCP环境中
        if not self._is_gcp_environment():
            return Resource.get_empty()
        
        # 检测GCE
        gce_attrs = self._detect_gce()
        if gce_attrs:
            attributes.update(gce_attrs)
        
        # 检测GAE
        gae_attrs = self._detect_gae()
        if gae_attrs:
            attributes.update(gae_attrs)
        
        # 检测Cloud Run
        cloud_run_attrs = self._detect_cloud_run()
        if cloud_run_attrs:
            attributes.update(cloud_run_attrs)
        
        # 检测Cloud Functions
        functions_attrs = self._detect_cloud_functions()
        if functions_attrs:
            attributes.update(functions_attrs)
        
        # 检测GKE
        gke_attrs = self._detect_gke()
        if gke_attrs:
            attributes.update(gke_attrs)
        
        if attributes:
            logger.info(f"Detected GCP environment: {list(attributes.keys())}")
            return Resource.create(attributes)
        
        return Resource.get_empty()
    
    def _is_gcp_environment(self) -> bool:
        """检测是否在GCP环境中"""
        try:
            response = requests.get(
                f"{self.METADATA_URL}project/project-id",
                headers=self.METADATA_HEADERS,
                timeout=1
            )
            return response.status_code == 200
        except:
            return False
    
    def _get_metadata(self, path: str) -> Optional[str]:
        """从GCP Metadata Server获取数据"""
        try:
            response = requests.get(
                f"{self.METADATA_URL}{path}",
                headers=self.METADATA_HEADERS,
                timeout=2
            )
            if response.status_code == 200:
                return response.text
        except Exception as e:
            logger.debug(f"Failed to fetch metadata {path}: {e}")
        return None
    
    def _detect_gce(self) -> Optional[Dict[str, Any]]:
        """检测Google Compute Engine环境"""
        # 检查是否在Cloud Run或Cloud Functions中（优先级更高）
        if os.getenv("K_SERVICE") or os.getenv("FUNCTION_TARGET"):
            return None
        
        instance_id = self._get_metadata("instance/id")
        if instance_id:
            zone = self._get_metadata("instance/zone")
            machine_type = self._get_metadata("instance/machine-type")
            
            return {
                ResourceAttributes.CLOUD_PROVIDER: "gcp",
                ResourceAttributes.CLOUD_PLATFORM: "gcp_compute_engine",
                ResourceAttributes.CLOUD_AVAILABILITY_ZONE: zone.split("/")[-1] if zone else "unknown",
                ResourceAttributes.CLOUD_REGION: zone.split("/")[-1].rsplit("-", 1)[0] if zone else "unknown",
                
                ResourceAttributes.HOST_ID: instance_id,
                ResourceAttributes.HOST_TYPE: machine_type.split("/")[-1] if machine_type else "unknown",
                ResourceAttributes.HOST_NAME: self._get_metadata("instance/name") or "unknown",
            }
        
        return None
    
    def _detect_gae(self) -> Optional[Dict[str, Any]]:
        """检测Google App Engine环境"""
        gae_service = os.getenv("GAE_SERVICE")
        
        if gae_service:
            return {
                ResourceAttributes.CLOUD_PROVIDER: "gcp",
                ResourceAttributes.CLOUD_PLATFORM: "gcp_app_engine",
                ResourceAttributes.CLOUD_REGION: os.getenv("GAE_REGION", "unknown"),
                
                ResourceAttributes.SERVICE_NAME: gae_service,
                ResourceAttributes.SERVICE_VERSION: os.getenv("GAE_VERSION", "unknown"),
                ResourceAttributes.SERVICE_INSTANCE_ID: os.getenv("GAE_INSTANCE", "unknown"),
                
                "gcp.gae.module_name": gae_service,
                "gcp.gae.version_id": os.getenv("GAE_VERSION", ""),
            }
        
        return None
    
    def _detect_cloud_run(self) -> Optional[Dict[str, Any]]:
        """检测Google Cloud Run环境"""
        k_service = os.getenv("K_SERVICE")
        
        if k_service:
            return {
                ResourceAttributes.CLOUD_PROVIDER: "gcp",
                ResourceAttributes.CLOUD_PLATFORM: "gcp_cloud_run",
                ResourceAttributes.CLOUD_REGION: os.getenv("GOOGLE_CLOUD_REGION", "unknown"),
                
                ResourceAttributes.SERVICE_NAME: k_service,
                ResourceAttributes.SERVICE_VERSION: os.getenv("K_REVISION", "unknown"),
                ResourceAttributes.SERVICE_INSTANCE_ID: os.getenv("HOSTNAME", "unknown"),
                
                "gcp.cloud_run.service_name": k_service,
                "gcp.cloud_run.revision": os.getenv("K_REVISION", ""),
                "gcp.cloud_run.configuration": os.getenv("K_CONFIGURATION", ""),
            }
        
        return None
    
    def _detect_cloud_functions(self) -> Optional[Dict[str, Any]]:
        """检测Google Cloud Functions环境"""
        function_target = os.getenv("FUNCTION_TARGET")
        
        if function_target:
            return {
                ResourceAttributes.CLOUD_PROVIDER: "gcp",
                ResourceAttributes.CLOUD_PLATFORM: "gcp_cloud_functions",
                ResourceAttributes.CLOUD_REGION: os.getenv("FUNCTION_REGION", "unknown"),
                
                ResourceAttributes.FAAS_NAME: os.getenv("FUNCTION_NAME", function_target),
                ResourceAttributes.FAAS_VERSION: os.getenv("K_REVISION", "unknown"),
                ResourceAttributes.FAAS_INSTANCE: os.getenv("HOSTNAME", "unknown"),
                
                "gcp.cloud_functions.name": os.getenv("FUNCTION_NAME", ""),
                "gcp.cloud_functions.signature_type": os.getenv("FUNCTION_SIGNATURE_TYPE", ""),
            }
        
        return None
    
    def _detect_gke(self) -> Optional[Dict[str, Any]]:
        """检测Google Kubernetes Engine环境"""
        # GKE通过Kubernetes环境变量和GCE metadata识别
        if os.getenv("KUBERNETES_SERVICE_HOST") and self._is_gcp_environment():
            cluster_name = self._get_metadata("instance/attributes/cluster-name")
            
            if cluster_name:
                return {
                    ResourceAttributes.CLOUD_PROVIDER: "gcp",
                    ResourceAttributes.CLOUD_PLATFORM: "gcp_kubernetes_engine",
                    
                    ResourceAttributes.K8S_CLUSTER_NAME: cluster_name,
                    ResourceAttributes.K8S_NAMESPACE_NAME: os.getenv("KUBERNETES_NAMESPACE", "default"),
                    ResourceAttributes.K8S_POD_NAME: os.getenv("HOSTNAME", "unknown"),
                    
                    "gcp.gke.cluster_name": cluster_name,
                }
        
        return None


class GCPOTelIntegration:
    """
    GCP OpenTelemetry集成类
    
    提供一键初始化和GCP特定功能。
    
    Example:
        >>> config = GCPConfig(
        ...     service_name="my-gcp-app",
        ...     project_id="my-project",
        ...     enable_cloud_trace=True
        ... )
        >>> gcp_otel = GCPOTelIntegration(config)
        >>> gcp_otel.initialize()
        >>> 
        >>> tracer = gcp_otel.get_tracer(__name__)
        >>> with tracer.start_as_current_span("operation"):
        ...     # Your code here
        ...     pass
    """
    
    def __init__(self, config: GCPConfig):
        """
        初始化GCP OpenTelemetry集成
        
        Args:
            config: GCP配置
        """
        self.config = config
        self._resource: Optional[Resource] = None
        self._trace_provider: Optional[TracerProvider] = None
        self._meter_provider: Optional[MeterProvider] = None
        self._log_provider: Optional[LoggerProvider] = None
        self._is_initialized: bool = False
    
    def initialize(self):
        """初始化OpenTelemetry SDK，并应用GCP特定配置"""
        if self._is_initialized:
            logger.info("GCPOTelIntegration already initialized.")
            return
        
        logger.info(f"Initializing GCP OpenTelemetry Integration for service: {self.config.service_name}")
        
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
        logger.info("GCP OpenTelemetry Integration initialized successfully.")
    
    def _setup_resource(self) -> Resource:
        """聚合GCP和通用资源属性"""
        base_resource = Resource.create({
            ResourceAttributes.SERVICE_NAME: self.config.service_name,
            ResourceAttributes.SERVICE_VERSION: self.config.service_version,
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: self.config.deployment_environment,
            
            # GCP基础属性
            ResourceAttributes.CLOUD_PROVIDER: "gcp",
            ResourceAttributes.CLOUD_REGION: self.config.region,
            "gcp.project.id": self.config.project_id,
            
            **self.config.custom_resource_attributes
        })
        
        # 移除None值
        base_resource = Resource.create({
            k: v for k, v in base_resource.attributes.items() if v is not None
        })
        
        if self.config.auto_detect_resources:
            logger.info("Auto-detecting GCP resources...")
            detected_resource = GCPResourceDetector().detect()
            resource = base_resource.merge(detected_resource)
        else:
            resource = base_resource
        
        logger.debug(f"Final Resource Attributes: {resource.attributes}")
        return resource
    
    def _setup_trace_provider(self) -> TracerProvider:
        """配置TracerProvider和SpanExporter"""
        provider = TracerProvider(resource=self._resource)
        
        # Cloud Trace Exporter
        if self.config.enable_cloud_trace and _HAS_CLOUD_TRACE:
            if self.config.project_id:
                logger.info("Configuring Cloud Trace Exporter...")
                cloud_trace_exporter = CloudTraceSpanExporter(
                    project_id=self.config.project_id
                )
                provider.add_span_processor(BatchSpanProcessor(cloud_trace_exporter))
            else:
                logger.warning("Cloud Trace enabled but no project_id provided.")
        
        # OTLP Exporter (fallback or additional)
        if self.config.otlp_endpoint and _HAS_OTLP_GRPC:
            logger.info(f"Configuring OTLP Trace Exporter: {self.config.otlp_endpoint}")
            otlp_exporter = OTLPSpanExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        
        # Console Exporter (for debugging)
        if not self.config.enable_cloud_trace and not self.config.otlp_endpoint:
            logger.info("No exporters configured. Using ConsoleSpanExporter.")
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        
        return provider
    
    def _setup_meter_provider(self) -> MeterProvider:
        """配置MeterProvider和MetricExporter"""
        readers = []
        
        # Cloud Monitoring Exporter
        if self.config.enable_cloud_monitoring and _HAS_CLOUD_MONITORING:
            if self.config.project_id:
                logger.info("Configuring Cloud Monitoring Exporter...")
                cloud_monitoring_exporter = CloudMonitoringMetricsExporter(
                    project_id=self.config.project_id
                )
                readers.append(PeriodicExportingMetricReader(cloud_monitoring_exporter, export_interval_millis=60000))
        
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
        
        # OTLP Exporter
        if self.config.otlp_endpoint and _HAS_OTLP_GRPC:
            logger.info(f"Configuring OTLP Log Exporter: {self.config.otlp_endpoint}")
            otlp_exporter = OTLPLogExporter(
                endpoint=self.config.otlp_endpoint,
                insecure=True
            )
            provider.add_log_record_processor(BatchLogRecordProcessor(otlp_exporter))
        else:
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
        logger.info("Shutting down GCP OpenTelemetry Integration...")
        if self._trace_provider:
            self._trace_provider.shutdown()
        if self._meter_provider:
            self._meter_provider.shutdown()
        if self._log_provider:
            self._log_provider.shutdown()
        self._is_initialized = False
        logger.info("GCP OpenTelemetry Integration shutdown complete.")
    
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
    print("GCP OpenTelemetry Integration Example")
    print("=" * 80)
    print()
    
    # Example: Basic initialization
    print("1. Basic Initialization (Console Exporter)")
    print("-" * 80)
    
    gcp_config = GCPConfig(
        service_name="my-gcp-app",
        project_id="my-project-12345",
        region="us-central1",
        enable_cloud_trace=False,
        auto_detect_resources=False  # Disable for local testing
    )
    
    gcp_otel = GCPOTelIntegration(gcp_config)
    gcp_otel.initialize()
    
    tracer = gcp_otel.get_tracer(__name__)
    meter = gcp_otel.get_meter(__name__)
    
    # Create some telemetry
    request_counter = meter.create_counter(
        "http.server.requests",
        description="Total HTTP requests"
    )
    
    with tracer.start_as_current_span("http-request") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.route", "/api/users")
        span.set_attribute("cloud.provider", "gcp")
        request_counter.add(1, {"http.method": "GET", "http.status_code": 200})
        time.sleep(0.1)
        logger.info("Processing GCP request")
    
    gcp_otel.force_flush()
    gcp_otel.shutdown()
    
    print("\n" + "=" * 80)
    print("✅ GCP OpenTelemetry Integration Example Finished")
    print("=" * 80)
    print()
    print("To use Cloud Trace in production:")
    print("1. Install: pip install opentelemetry-exporter-gcp-trace")
    print("2. Set GCP_PROJECT or GOOGLE_CLOUD_PROJECT environment variable")
    print("3. Set enable_cloud_trace=True in GCPConfig")
    print("4. Ensure proper GCP authentication (Application Default Credentials)")

