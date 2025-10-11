"""
OpenTelemetry配置生成器

这个工具可以生成各种OpenTelemetry配置:
- Python SDK配置代码
- OTLP Collector配置(YAML)
- Docker Compose配置
- Kubernetes配置(Deployment, ConfigMap)
- 环境变量模板(.env)
- Grafana仪表板JSON

Author: OTLP Python实现团队
Date: 2025-10-10
Python Version: 3.11+
"""

import os
import json
import argparse
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from enum import Enum
import yaml


class ExporterType(str, Enum):
    """导出器类型"""
    CONSOLE = "console"
    OTLP_GRPC = "otlp-grpc"
    OTLP_HTTP = "otlp-http"
    JAEGER = "jaeger"
    ZIPKIN = "zipkin"
    PROMETHEUS = "prometheus"


class CloudPlatform(str, Enum):
    """云平台"""
    AWS = "aws"
    AZURE = "azure"
    GCP = "gcp"
    ALIBABA = "alibaba"
    TENCENT = "tencent"
    ON_PREMISE = "on-premise"


@dataclass
class ServiceConfig:
    """服务配置"""
    name: str
    version: str = "1.0.0"
    namespace: Optional[str] = None
    instance_id: Optional[str] = None
    environment: str = "production"


@dataclass
class ExporterConfig:
    """导出器配置"""
    type: ExporterType
    endpoint: str = "localhost:4317"
    insecure: bool = True
    compression: str = "gzip"
    timeout_seconds: int = 10
    headers: Dict[str, str] = field(default_factory=dict)


@dataclass
class OTelConfig:
    """OpenTelemetry完整配置"""
    service: ServiceConfig
    traces_exporter: ExporterConfig
    metrics_exporter: ExporterConfig
    logs_exporter: ExporterConfig
    cloud_platform: CloudPlatform = CloudPlatform.ON_PREMISE
    enable_resource_detection: bool = True
    sampling_rate: float = 1.0
    batch_export: bool = True
    max_batch_size: int = 512
    export_interval_ms: int = 5000


class OTelConfigGenerator:
    """
    OpenTelemetry配置生成器
    
    生成各种格式的OpenTelemetry配置文件。
    
    Example:
        >>> config = OTelConfig(
        ...     service=ServiceConfig(name="my-service"),
        ...     traces_exporter=ExporterConfig(type=ExporterType.OTLP_GRPC)
        ... )
        >>> generator = OTelConfigGenerator(config)
        >>> python_code = generator.generate_python_sdk_config()
        >>> print(python_code)
    """
    
    def __init__(self, config: OTelConfig):
        """
        初始化配置生成器
        
        Args:
            config: OpenTelemetry配置
        """
        self.config = config
    
    def generate_python_sdk_config(self) -> str:
        """
        生成Python SDK配置代码
        
        Returns:
            Python代码字符串
        """
        code = f'''"""
Auto-generated OpenTelemetry SDK configuration
Generated for service: {self.config.service.name}
"""

from opentelemetry import trace, metrics, _logs
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor


def initialize_opentelemetry():
    """Initialize OpenTelemetry SDK"""
    
    # 1. Create Resource
    resource = Resource.create({{
        ResourceAttributes.SERVICE_NAME: "{self.config.service.name}",
        ResourceAttributes.SERVICE_VERSION: "{self.config.service.version}",
        ResourceAttributes.SERVICE_NAMESPACE: "{self.config.service.namespace or 'default'}",
        ResourceAttributes.SERVICE_INSTANCE_ID: "{self.config.service.instance_id or 'unknown'}",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "{self.config.service.environment}",
    }})
    
'''
        
        # Traces配置
        if self.config.traces_exporter.type == ExporterType.OTLP_GRPC:
            code += '''    # 2. Configure Traces
    from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
    
    span_exporter = OTLPSpanExporter(
        endpoint="''' + self.config.traces_exporter.endpoint + '''",
        insecure=''' + str(self.config.traces_exporter.insecure) + '''
    )
    
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)
    
'''
        
        # Metrics配置
        if self.config.metrics_exporter.type == ExporterType.OTLP_GRPC:
            code += '''    # 3. Configure Metrics
    from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
    
    metric_exporter = OTLPMetricExporter(
        endpoint="''' + self.config.metrics_exporter.endpoint + '''",
        insecure=''' + str(self.config.metrics_exporter.insecure) + '''
    )
    
    metric_reader = PeriodicExportingMetricReader(
        metric_exporter,
        export_interval_millis=''' + str(self.config.export_interval_ms) + '''
    )
    
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[metric_reader]
    )
    metrics.set_meter_provider(meter_provider)
    
'''
        
        # Logs配置
        if self.config.logs_exporter.type == ExporterType.OTLP_GRPC:
            code += '''    # 4. Configure Logs
    from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
    
    log_exporter = OTLPLogExporter(
        endpoint="''' + self.config.logs_exporter.endpoint + '''",
        insecure=''' + str(self.config.logs_exporter.insecure) + '''
    )
    
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))
    _logs.set_logger_provider(logger_provider)
    
'''
        
        code += '''    print("✅ OpenTelemetry initialized successfully")


if __name__ == "__main__":
    initialize_opentelemetry()
'''
        
        return code
    
    def generate_collector_config(self) -> str:
        """
        生成OTLP Collector配置(YAML)
        
        Returns:
            YAML配置字符串
        """
        config = {
            "receivers": {
                "otlp": {
                    "protocols": {
                        "grpc": {
                            "endpoint": "0.0.0.0:4317"
                        },
                        "http": {
                            "endpoint": "0.0.0.0:4318"
                        }
                    }
                }
            },
            "processors": {
                "batch": {
                    "timeout": f"{self.config.export_interval_ms}ms",
                    "send_batch_size": self.config.max_batch_size
                },
                "memory_limiter": {
                    "check_interval": "1s",
                    "limit_mib": 512
                },
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": self.config.service.name,
                            "action": "upsert"
                        }
                    ]
                }
            },
            "exporters": {
                "logging": {
                    "loglevel": "debug"
                },
                "otlp": {
                    "endpoint": self.config.traces_exporter.endpoint,
                    "tls": {
                        "insecure": self.config.traces_exporter.insecure
                    }
                }
            },
            "service": {
                "pipelines": {
                    "traces": {
                        "receivers": ["otlp"],
                        "processors": ["memory_limiter", "batch", "resource"],
                        "exporters": ["logging", "otlp"]
                    },
                    "metrics": {
                        "receivers": ["otlp"],
                        "processors": ["memory_limiter", "batch", "resource"],
                        "exporters": ["logging", "otlp"]
                    },
                    "logs": {
                        "receivers": ["otlp"],
                        "processors": ["memory_limiter", "batch", "resource"],
                        "exporters": ["logging", "otlp"]
                    }
                }
            }
        }
        
        return yaml.dump(config, sort_keys=False)
    
    def generate_docker_compose(self) -> str:
        """
        生成Docker Compose配置
        
        Returns:
            docker-compose.yml内容
        """
        compose = {
            "version": "3.8",
            "services": {
                "otel-collector": {
                    "image": "otel/opentelemetry-collector-contrib:latest",
                    "command": ["--config=/etc/otel-collector-config.yaml"],
                    "volumes": [
                        "./otel-collector-config.yaml:/etc/otel-collector-config.yaml"
                    ],
                    "ports": [
                        "4317:4317",  # OTLP gRPC
                        "4318:4318",  # OTLP HTTP
                        "8888:8888",  # Prometheus metrics
                        "8889:8889",  # Prometheus exporter
                    ],
                    "environment": {
                        "OTEL_SERVICE_NAME": self.config.service.name
                    }
                },
                "jaeger": {
                    "image": "jaegertracing/all-in-one:latest",
                    "ports": [
                        "16686:16686",  # Jaeger UI
                        "14250:14250"   # gRPC
                    ],
                    "environment": {
                        "COLLECTOR_OTLP_ENABLED": "true"
                    }
                },
                "prometheus": {
                    "image": "prom/prometheus:latest",
                    "volumes": [
                        "./prometheus.yml:/etc/prometheus/prometheus.yml"
                    ],
                    "ports": [
                        "9090:9090"
                    ],
                    "command": [
                        "--config.file=/etc/prometheus/prometheus.yml",
                        "--web.enable-lifecycle"
                    ]
                },
                f"{self.config.service.name}": {
                    "build": ".",
                    "environment": {
                        "OTEL_SERVICE_NAME": self.config.service.name,
                        "OTEL_EXPORTER_OTLP_ENDPOINT": "otel-collector:4317",
                        "OTEL_TRACES_SAMPLER": "parentbased_traceidratio",
                        "OTEL_TRACES_SAMPLER_ARG": str(self.config.sampling_rate)
                    },
                    "depends_on": [
                        "otel-collector"
                    ]
                }
            }
        }
        
        return yaml.dump(compose, sort_keys=False)
    
    def generate_kubernetes_deployment(self) -> str:
        """
        生成Kubernetes Deployment配置
        
        Returns:
            Kubernetes YAML
        """
        deployment = {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {
                "name": self.config.service.name,
                "labels": {
                    "app": self.config.service.name
                }
            },
            "spec": {
                "replicas": 3,
                "selector": {
                    "matchLabels": {
                        "app": self.config.service.name
                    }
                },
                "template": {
                    "metadata": {
                        "labels": {
                            "app": self.config.service.name
                        },
                        "annotations": {
                            "sidecar.opentelemetry.io/inject": "true"
                        }
                    },
                    "spec": {
                        "containers": [{
                            "name": self.config.service.name,
                            "image": f"{self.config.service.name}:latest",
                            "env": [
                                {"name": "OTEL_SERVICE_NAME", "value": self.config.service.name},
                                {"name": "OTEL_SERVICE_VERSION", "value": self.config.service.version},
                                {
                                    "name": "OTEL_EXPORTER_OTLP_ENDPOINT",
                                    "value": "http://otel-collector:4317"
                                },
                                {
                                    "name": "OTEL_TRACES_SAMPLER",
                                    "value": "parentbased_traceidratio"
                                },
                                {
                                    "name": "OTEL_TRACES_SAMPLER_ARG",
                                    "value": str(self.config.sampling_rate)
                                },
                                {
                                    "name": "OTEL_RESOURCE_ATTRIBUTES",
                                    "value": f"service.namespace={self.config.service.namespace or 'default'}"
                                }
                            ],
                            "ports": [{
                                "containerPort": 8080
                            }]
                        }]
                    }
                }
            }
        }
        
        return yaml.dump(deployment, sort_keys=False)
    
    def generate_env_file(self) -> str:
        """
        生成环境变量模板(.env)
        
        Returns:
            .env文件内容
        """
        env = f'''# OpenTelemetry Configuration
# Auto-generated for {self.config.service.name}

# Service Information
OTEL_SERVICE_NAME={self.config.service.name}
OTEL_SERVICE_VERSION={self.config.service.version}
OTEL_SERVICE_NAMESPACE={self.config.service.namespace or 'default'}
OTEL_DEPLOYMENT_ENVIRONMENT={self.config.service.environment}

# Exporter Configuration
OTEL_EXPORTER_OTLP_ENDPOINT={self.config.traces_exporter.endpoint}
OTEL_EXPORTER_OTLP_INSECURE={str(self.config.traces_exporter.insecure).lower()}
OTEL_EXPORTER_OTLP_COMPRESSION={self.config.traces_exporter.compression}
OTEL_EXPORTER_OTLP_TIMEOUT={self.config.traces_exporter.timeout_seconds * 1000}

# Traces Configuration
OTEL_TRACES_EXPORTER={self.config.traces_exporter.type.value}
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG={self.config.sampling_rate}

# Metrics Configuration
OTEL_METRICS_EXPORTER={self.config.metrics_exporter.type.value}
OTEL_METRIC_EXPORT_INTERVAL={self.config.export_interval_ms}

# Logs Configuration
OTEL_LOGS_EXPORTER={self.config.logs_exporter.type.value}

# Batch Processing
OTEL_BSP_MAX_EXPORT_BATCH_SIZE={self.config.max_batch_size}
OTEL_BSP_SCHEDULE_DELAY={self.config.export_interval_ms}

# Resource Detection
OTEL_RESOURCE_DETECTION_ENABLED={str(self.config.enable_resource_detection).lower()}

# Cloud Platform Specific
# AWS
# AWS_REGION=us-west-2
# OTEL_AWS_XRAY_ENABLED=true

# Azure
# AZURE_SUBSCRIPTION_ID=your-subscription-id

# GCP
# GCP_PROJECT_ID=your-project-id
'''
        
        return env
    
    def generate_all(self, output_dir: str = "."):
        """
        生成所有配置文件到指定目录
        
        Args:
            output_dir: 输出目录
        """
        os.makedirs(output_dir, exist_ok=True)
        
        # Python SDK配置
        with open(os.path.join(output_dir, "otel_config.py"), "w") as f:
            f.write(self.generate_python_sdk_config())
        
        # Collector配置
        with open(os.path.join(output_dir, "otel-collector-config.yaml"), "w") as f:
            f.write(self.generate_collector_config())
        
        # Docker Compose
        with open(os.path.join(output_dir, "docker-compose.yml"), "w") as f:
            f.write(self.generate_docker_compose())
        
        # Kubernetes Deployment
        with open(os.path.join(output_dir, "k8s-deployment.yaml"), "w") as f:
            f.write(self.generate_kubernetes_deployment())
        
        # Environment file
        with open(os.path.join(output_dir, ".env.example"), "w") as f:
            f.write(self.generate_env_file())
        
        print(f"✅ All configuration files generated in: {output_dir}")


def main():
    """CLI入口点"""
    parser = argparse.ArgumentParser(
        description="OpenTelemetry Configuration Generator"
    )
    
    parser.add_argument(
        "--service-name",
        required=True,
        help="Service name"
    )
    
    parser.add_argument(
        "--service-version",
        default="1.0.0",
        help="Service version"
    )
    
    parser.add_argument(
        "--environment",
        default="production",
        choices=["development", "staging", "production"],
        help="Deployment environment"
    )
    
    parser.add_argument(
        "--exporter",
        default="otlp-grpc",
        choices=[e.value for e in ExporterType],
        help="Exporter type"
    )
    
    parser.add_argument(
        "--endpoint",
        default="localhost:4317",
        help="OTLP endpoint"
    )
    
    parser.add_argument(
        "--cloud",
        default="on-premise",
        choices=[c.value for c in CloudPlatform],
        help="Cloud platform"
    )
    
    parser.add_argument(
        "--sampling-rate",
        type=float,
        default=1.0,
        help="Trace sampling rate (0.0-1.0)"
    )
    
    parser.add_argument(
        "--output-dir",
        default="./otel-config",
        help="Output directory"
    )
    
    args = parser.parse_args()
    
    # 创建配置
    config = OTelConfig(
        service=ServiceConfig(
            name=args.service_name,
            version=args.service_version,
            environment=args.environment
        ),
        traces_exporter=ExporterConfig(
            type=ExporterType(args.exporter),
            endpoint=args.endpoint
        ),
        metrics_exporter=ExporterConfig(
            type=ExporterType(args.exporter),
            endpoint=args.endpoint
        ),
        logs_exporter=ExporterConfig(
            type=ExporterType(args.exporter),
            endpoint=args.endpoint
        ),
        cloud_platform=CloudPlatform(args.cloud),
        sampling_rate=args.sampling_rate
    )
    
    # 生成配置
    generator = OTelConfigGenerator(config)
    generator.generate_all(args.output_dir)


if __name__ == "__main__":
    # 如果作为脚本运行,使用CLI
    import sys
    if len(sys.argv) > 1:
        main()
    else:
        # 示例用法
        print("=" * 80)
        print("OpenTelemetry Configuration Generator")
        print("=" * 80)
        print()
        
        # 创建示例配置
        config = OTelConfig(
            service=ServiceConfig(
                name="demo-service",
                version="1.2.3",
                namespace="production",
                environment="production"
            ),
            traces_exporter=ExporterConfig(
                type=ExporterType.OTLP_GRPC,
                endpoint="otel-collector:4317"
            ),
            metrics_exporter=ExporterConfig(
                type=ExporterType.OTLP_GRPC,
                endpoint="otel-collector:4317"
            ),
            logs_exporter=ExporterConfig(
                type=ExporterType.OTLP_GRPC,
                endpoint="otel-collector:4317"
            ),
            cloud_platform=CloudPlatform.AWS,
            sampling_rate=0.1
        )
        
        generator = OTelConfigGenerator(config)
        
        print("Generated Python SDK Config:")
        print("-" * 80)
        print(generator.generate_python_sdk_config()[:500] + "...")
        print()
        
        print("Generated Collector Config:")
        print("-" * 80)
        print(generator.generate_collector_config()[:500] + "...")
        print()
        
        print("To generate all files, run:")
        print(f"python {sys.argv[0]} --service-name my-service --output-dir ./config")

