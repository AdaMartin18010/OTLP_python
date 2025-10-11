"""
资源自动检测示例

展示如何自动检测和收集运行环境的资源信息,包括:
- 进程信息 (PID, 命令行等)
- 主机信息 (主机名, OS等)
- 容器信息 (Docker, Kubernetes)
- 云环境 (AWS, GCP, Azure等)
- 自定义资源

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import os
import platform
import socket
import psutil
from typing import Dict, Any

from opentelemetry.sdk.resources import Resource, ResourceDetector
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor


class CustomResourceDetector(ResourceDetector):
    """
    自定义资源检测器
    
    可以检测任何你需要的资源信息
    """
    
    def detect(self) -> Resource:
        """检测资源"""
        attributes = {}
        
        # 系统信息
        attributes["custom.os.type"] = platform.system()
        attributes["custom.os.version"] = platform.version()
        attributes["custom.python.version"] = platform.python_version()
        
        # 硬件信息
        try:
            attributes["custom.cpu.count"] = psutil.cpu_count()
            attributes["custom.memory.total"] = psutil.virtual_memory().total
        except Exception:
            pass
        
        # 网络信息
        try:
            attributes["custom.hostname"] = socket.gethostname()
            attributes["custom.ip"] = socket.gethostbyname(socket.gethostname())
        except Exception:
            pass
        
        return Resource.create(attributes)


class DockerDetector(ResourceDetector):
    """
    Docker容器检测器
    
    检测是否运行在Docker容器中,以及容器信息
    """
    
    def detect(self) -> Resource:
        """检测Docker环境"""
        attributes = {}
        
        # 检查是否在Docker中
        if os.path.exists("/.dockerenv"):
            attributes[ResourceAttributes.CONTAINER_RUNTIME] = "docker"
            
            # 尝试获取容器ID
            try:
                with open("/proc/self/cgroup", "r") as f:
                    for line in f:
                        if "docker" in line:
                            # 提取容器ID (最后一个字段)
                            container_id = line.strip().split("/")[-1]
                            if container_id:
                                attributes[ResourceAttributes.CONTAINER_ID] = container_id
                            break
            except Exception:
                pass
            
            # Docker环境变量
            if hostname := os.getenv("HOSTNAME"):
                attributes[ResourceAttributes.CONTAINER_NAME] = hostname
        
        return Resource.create(attributes)


class KubernetesDetector(ResourceDetector):
    """
    Kubernetes环境检测器
    
    检测Kubernetes环境信息
    """
    
    def detect(self) -> Resource:
        """检测Kubernetes环境"""
        attributes = {}
        
        # 检查是否在Kubernetes中
        if os.path.exists("/var/run/secrets/kubernetes.io"):
            attributes["k8s.detected"] = True
            
            # Pod信息 (通常通过环境变量或Downward API获取)
            if pod_name := os.getenv("POD_NAME"):
                attributes[ResourceAttributes.K8S_POD_NAME] = pod_name
            
            if pod_namespace := os.getenv("POD_NAMESPACE"):
                attributes[ResourceAttributes.K8S_NAMESPACE_NAME] = pod_namespace
            
            if pod_uid := os.getenv("POD_UID"):
                attributes[ResourceAttributes.K8S_POD_UID] = pod_uid
            
            # Node信息
            if node_name := os.getenv("NODE_NAME"):
                attributes[ResourceAttributes.K8S_NODE_NAME] = node_name
            
            # Deployment信息
            if deployment := os.getenv("DEPLOYMENT_NAME"):
                attributes[ResourceAttributes.K8S_DEPLOYMENT_NAME] = deployment
            
            # Cluster信息
            if cluster := os.getenv("CLUSTER_NAME"):
                attributes[ResourceAttributes.K8S_CLUSTER_NAME] = cluster
        
        return Resource.create(attributes)


class AWSDetector(ResourceDetector):
    """
    AWS环境检测器
    
    检测AWS EC2、ECS、Lambda等环境
    """
    
    def detect(self) -> Resource:
        """检测AWS环境"""
        attributes = {}
        
        # 检查AWS环境变量
        if os.getenv("AWS_REGION"):
            attributes[ResourceAttributes.CLOUD_PROVIDER] = "aws"
            attributes[ResourceAttributes.CLOUD_REGION] = os.getenv("AWS_REGION")
        
        # ECS检测
        if os.getenv("ECS_CONTAINER_METADATA_URI_V4"):
            attributes[ResourceAttributes.CLOUD_PLATFORM] = "aws_ecs"
            
            if task_arn := os.getenv("ECS_TASK_ARN"):
                attributes["aws.ecs.task.arn"] = task_arn
            
            if cluster := os.getenv("ECS_CLUSTER"):
                attributes["aws.ecs.cluster"] = cluster
        
        # Lambda检测
        if os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
            attributes[ResourceAttributes.CLOUD_PLATFORM] = "aws_lambda"
            attributes[ResourceAttributes.FAAS_NAME] = os.getenv("AWS_LAMBDA_FUNCTION_NAME")
            attributes[ResourceAttributes.FAAS_VERSION] = os.getenv("AWS_LAMBDA_FUNCTION_VERSION")
            
            if request_id := os.getenv("AWS_REQUEST_ID"):
                attributes["aws.lambda.request_id"] = request_id
        
        # EC2检测 (需要访问metadata服务,这里简化)
        if os.getenv("AWS_EXECUTION_ENV") and "EC2" in os.getenv("AWS_EXECUTION_ENV", ""):
            attributes[ResourceAttributes.CLOUD_PLATFORM] = "aws_ec2"
        
        return Resource.create(attributes)


def basic_resource_example():
    """基础资源示例"""
    print("\n=== Basic Resource Example ===")
    
    # 手动创建Resource
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "my-service",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
        ResourceAttributes.SERVICE_INSTANCE_ID: "instance-123",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "production",
        ResourceAttributes.HOST_NAME: socket.gethostname(),
    })
    
    print("Resource attributes:")
    for key, value in resource.attributes.items():
        print(f"  {key}: {value}")


def auto_detection_example():
    """自动检测示例"""
    print("\n=== Auto Detection Example ===")
    
    # 使用内置检测器
    from opentelemetry.sdk.resources import (
        ProcessResourceDetector,
        OTELResourceDetector,
    )
    
    # 基础Resource
    base_resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "auto-detect-service",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    # 自动检测进程信息
    process_resource = ProcessResourceDetector().detect()
    print("\nProcess Resource:")
    for key, value in process_resource.attributes.items():
        print(f"  {key}: {value}")
    
    # 自动检测OTEL环境变量
    otel_resource = OTELResourceDetector().detect()
    print("\nOTEL Resource:")
    for key, value in otel_resource.attributes.items():
        print(f"  {key}: {value}")
    
    # 合并所有Resource
    final_resource = base_resource.merge(process_resource).merge(otel_resource)
    
    print("\nFinal merged Resource:")
    for key, value in final_resource.attributes.items():
        print(f"  {key}: {value}")


def custom_detector_example():
    """自定义检测器示例"""
    print("\n=== Custom Detector Example ===")
    
    # 基础Resource
    base_resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "custom-detect-service",
    })
    
    # 应用自定义检测器
    custom_resource = CustomResourceDetector().detect()
    print("\nCustom detected Resource:")
    for key, value in custom_resource.attributes.items():
        print(f"  {key}: {value}")
    
    # 合并
    final_resource = base_resource.merge(custom_resource)
    print("\nMerged Resource:")
    for key, value in final_resource.attributes.items():
        print(f"  {key}: {value}")


def container_detection_example():
    """容器环境检测示例"""
    print("\n=== Container Detection Example ===")
    
    # Docker检测
    docker_resource = DockerDetector().detect()
    print("\nDocker Resource:")
    if docker_resource.attributes:
        for key, value in docker_resource.attributes.items():
            print(f"  {key}: {value}")
    else:
        print("  Not running in Docker")
    
    # Kubernetes检测
    k8s_resource = KubernetesDetector().detect()
    print("\nKubernetes Resource:")
    if k8s_resource.attributes:
        for key, value in k8s_resource.attributes.items():
            print(f"  {key}: {value}")
    else:
        print("  Not running in Kubernetes")


def cloud_detection_example():
    """云环境检测示例"""
    print("\n=== Cloud Detection Example ===")
    
    # AWS检测
    aws_resource = AWSDetector().detect()
    print("\nAWS Resource:")
    if aws_resource.attributes:
        for key, value in aws_resource.attributes.items():
            print(f"  {key}: {value}")
    else:
        print("  Not running in AWS")


def complete_detection_example():
    """完整检测示例 - 使用所有检测器"""
    print("\n=== Complete Detection Example ===")
    
    # 基础Resource
    base_resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "complete-service",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: os.getenv("ENVIRONMENT", "development"),
    })
    
    # 收集所有检测器
    detectors = [
        CustomResourceDetector(),
        DockerDetector(),
        KubernetesDetector(),
        AWSDetector(),
    ]
    
    # 尝试内置检测器
    try:
        from opentelemetry.sdk.resources import ProcessResourceDetector
        detectors.append(ProcessResourceDetector())
    except ImportError:
        pass
    
    # 应用所有检测器
    final_resource = base_resource
    for detector in detectors:
        try:
            detected = detector.detect()
            if detected.attributes:
                final_resource = final_resource.merge(detected)
                print(f"\n✅ {detector.__class__.__name__} detected:")
                for key, value in detected.attributes.items():
                    print(f"  {key}: {value}")
        except Exception as e:
            print(f"\n❌ {detector.__class__.__name__} failed: {e}")
    
    print("\n" + "=" * 80)
    print("Final Resource (all detectors merged):")
    print("=" * 80)
    for key, value in sorted(final_resource.attributes.items()):
        print(f"  {key}: {value}")
    
    return final_resource


def resource_with_tracing_example():
    """Resource与Tracing集成示例"""
    print("\n=== Resource with Tracing Example ===")
    
    # 创建带完整Resource的TracerProvider
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "resource-tracing-demo",
        ResourceAttributes.SERVICE_VERSION: "2.0.0",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "staging",
        ResourceAttributes.HOST_NAME: socket.gethostname(),
        "custom.team": "platform",
        "custom.component": "api",
    })
    
    # 合并自动检测的Resource
    custom_resource = CustomResourceDetector().detect()
    resource = resource.merge(custom_resource)
    
    # 创建TracerProvider
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    # 创建Span
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("demo-operation") as span:
        span.set_attribute("operation.type", "resource-demo")
        print("\nCreated span with resource")
        print("Resource will be exported with span:")
        for key, value in resource.attributes.items():
            print(f"  {key}: {value}")
    
    # 清理
    provider.force_flush()


def main():
    """主函数"""
    print("=" * 80)
    print("资源自动检测示例")
    print("=" * 80)
    
    # 1. 基础Resource
    print("\n1. Basic Resource")
    print("-" * 80)
    basic_resource_example()
    
    # 2. 自动检测
    print("\n2. Auto Detection")
    print("-" * 80)
    auto_detection_example()
    
    # 3. 自定义检测器
    print("\n3. Custom Detector")
    print("-" * 80)
    custom_detector_example()
    
    # 4. 容器检测
    print("\n4. Container Detection")
    print("-" * 80)
    container_detection_example()
    
    # 5. 云环境检测
    print("\n5. Cloud Detection")
    print("-" * 80)
    cloud_detection_example()
    
    # 6. 完整检测
    print("\n6. Complete Detection (All Detectors)")
    print("-" * 80)
    complete_detection_example()
    
    # 7. 与Tracing集成
    print("\n7. Resource with Tracing")
    print("-" * 80)
    resource_with_tracing_example()
    
    print("\n" + "=" * 80)
    print("✅ All resource detection examples completed!")
    print("=" * 80)
    print("\nResource检测最佳实践:")
    print("1. 使用Resource.merge()合并多个Resource")
    print("2. 自动检测器按需添加,避免不必要的开销")
    print("3. 自定义检测器用于特定业务信息")
    print("4. 在容器/云环境中使用对应的检测器")
    print("5. Resource在整个应用生命周期中保持不变")
    
    print("\nResource属性类别:")
    print("- service.*: 服务信息 (名称、版本、实例ID)")
    print("- host.*: 主机信息 (主机名、OS、架构)")
    print("- process.*: 进程信息 (PID、命令行、运行时)")
    print("- container.*: 容器信息 (ID、名称、运行时)")
    print("- k8s.*: Kubernetes信息 (Pod、Namespace、Deployment)")
    print("- cloud.*: 云环境信息 (提供商、区域、平台)")
    print("- deployment.*: 部署信息 (环境、版本)")


if __name__ == "__main__":
    main()

