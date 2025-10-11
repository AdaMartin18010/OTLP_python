# 核心组件 (Core Components) - Python SDK封装

> **对应文档**: `标准深度梳理_2025_10/04_核心组件/`  
> **状态**: ✅ 核心实现完成  
> **难度**: ⭐⭐⭐⭐⭐ (专家级)

---

## 📋 概述

本目录提供OpenTelemetry Python SDK核心组件的封装和增强,包括:

- ✅ **统一SDK**: 一键初始化所有遥测
- ✅ **资源检测**: 自动识别运行环境
- ✅ **多种导出器**: 支持Console、OTLP、Jaeger、Prometheus等
- ✅ **灵活配置**: 环境变量、代码、配置文件
- ✅ **生产就绪**: 包含最佳实践和性能优化

---

## 🎯 核心组件

### 1. TelemetrySDK - 统一遥测SDK

**文件**: `telemetry_sdk.py`

**核心特性**:

```python
✅ 一键初始化: 一个函数调用配置所有遥测
✅ 自动资源检测: 收集服务、主机、容器等信息
✅ 多种导出器: Console、OTLP(gRPC/HTTP)、Jaeger、Prometheus
✅ 环境变量配置: 符合OpenTelemetry标准
✅ 性能优化: BatchProcessor、合理的缓冲区大小
✅ 生命周期管理: start()、shutdown()、force_flush()
```

**快速使用**:

```python
from telemetry_sdk import init_telemetry

# 一键初始化
sdk = init_telemetry(
    service_name="my-service",
    service_version="1.0.0",
    exporter="otlp-grpc",
    endpoint="localhost:4317"
)

# 获取遥测工具
tracer = sdk.get_tracer(__name__)
meter = sdk.get_meter(__name__)

# 使用
with tracer.start_as_current_span("operation"):
    # 你的业务逻辑
    pass

# 清理
sdk.shutdown()
```

**完整配置**:

```python
from telemetry_sdk import TelemetryConfig, TelemetrySDK

config = TelemetryConfig(
    # Service信息
    service_name="my-service",
    service_version="2.0.0",
    service_namespace="production",
    deployment_environment="prod",
    
    # Traces配置
    enable_traces=True,
    trace_exporter="otlp-grpc",
    trace_endpoint="collector:4317",
    
    # Metrics配置
    enable_metrics=True,
    metric_exporter="prometheus",
    metric_export_interval_millis=30000,  # 30秒
    
    # Logs配置
    enable_logs=True,
    log_exporter="otlp-http",
    log_endpoint="http://collector:4318/v1/logs",
    
    # 资源检测
    auto_detect_resources=True,
    custom_resource_attributes={
        "team": "platform",
        "component": "api"
    },
    
    # 性能优化
    batch_export=True,
    max_export_batch_size=512,
    max_queue_size=2048,
)

sdk = TelemetrySDK(config)
sdk.start()
```

**环境变量配置**:

```bash
# Service信息
export OTEL_SERVICE_NAME=my-service
export SERVICE_VERSION=1.0.0
export OTEL_SERVICE_NAMESPACE=production
export OTEL_DEPLOYMENT_ENVIRONMENT=prod

# Traces配置
export OTEL_TRACES_ENABLED=true
export OTEL_TRACES_EXPORTER=otlp-grpc
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=localhost:4317

# Metrics配置
export OTEL_METRICS_ENABLED=true
export OTEL_METRICS_EXPORTER=otlp-grpc
export OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=localhost:4317

# Logs配置
export OTEL_LOGS_ENABLED=true
export OTEL_LOGS_EXPORTER=otlp-http
export OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://localhost:4318/v1/logs

# 从环境变量加载
from telemetry_sdk import TelemetryConfig, TelemetrySDK

config = TelemetryConfig.from_env()
sdk = TelemetrySDK(config).start()
```

### 2. Resource Detection - 资源自动检测

**文件**: `resource_detection_example.py`

**核心特性**:

```python
✅ 进程信息: PID, 命令行, 运行时
✅ 主机信息: 主机名, OS, 架构
✅ 容器信息: Docker, Kubernetes
✅ 云环境: AWS EC2/ECS/Lambda, GCP, Azure
✅ 自定义检测: 业务相关信息
```

**内置检测器**:

| 检测器 | 检测内容 | 属性示例 |
|--------|---------|---------|
| **ProcessResourceDetector** | 进程信息 | `process.pid`, `process.command` |
| **OTELResourceDetector** | 环境变量 | `OTEL_RESOURCE_ATTRIBUTES` |
| **DockerDetector** | Docker容器 | `container.id`, `container.name` |
| **KubernetesDetector** | K8s环境 | `k8s.pod.name`, `k8s.namespace.name` |
| **AWSDetector** | AWS环境 | `cloud.provider`, `cloud.platform` |

**基础使用**:

```python
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes

# 手动创建Resource
resource = Resource.create({
    ResourceAttributes.SERVICE_NAME: "my-service",
    ResourceAttributes.SERVICE_VERSION: "1.0.0",
    ResourceAttributes.HOST_NAME: "server-01",
})
```

**自动检测**:

```python
from opentelemetry.sdk.resources import (
    Resource,
    ProcessResourceDetector,
    OTELResourceDetector,
)

# 基础Resource
base = Resource.create({
    ResourceAttributes.SERVICE_NAME: "my-service",
})

# 自动检测进程信息
process = ProcessResourceDetector().detect()

# 自动检测环境变量
otel = OTELResourceDetector().detect()

# 合并
final_resource = base.merge(process).merge(otel)
```

**自定义检测器**:

```python
from opentelemetry.sdk.resources import ResourceDetector, Resource

class CustomDetector(ResourceDetector):
    """自定义资源检测器"""
    
    def detect(self) -> Resource:
        attributes = {
            "custom.team": "platform",
            "custom.component": "api",
            "custom.datacenter": "us-east-1",
        }
        return Resource.create(attributes)

# 使用
custom = CustomDetector().detect()
resource = base.merge(custom)
```

**容器检测器示例**:

```python
class DockerDetector(ResourceDetector):
    """Docker容器检测器"""
    
    def detect(self) -> Resource:
        attributes = {}
        
        # 检查是否在Docker中
        if os.path.exists("/.dockerenv"):
            attributes[ResourceAttributes.CONTAINER_RUNTIME] = "docker"
            
            # 读取容器ID
            with open("/proc/self/cgroup", "r") as f:
                for line in f:
                    if "docker" in line:
                        container_id = line.strip().split("/")[-1]
                        attributes[ResourceAttributes.CONTAINER_ID] = container_id
                        break
        
        return Resource.create(attributes)
```

**Kubernetes检测器示例**:

```python
class KubernetesDetector(ResourceDetector):
    """Kubernetes环境检测器"""
    
    def detect(self) -> Resource:
        attributes = {}
        
        # 从环境变量读取(Downward API)
        if pod_name := os.getenv("POD_NAME"):
            attributes[ResourceAttributes.K8S_POD_NAME] = pod_name
        
        if namespace := os.getenv("POD_NAMESPACE"):
            attributes[ResourceAttributes.K8S_NAMESPACE_NAME] = namespace
        
        if node := os.getenv("NODE_NAME"):
            attributes[ResourceAttributes.K8S_NODE_NAME] = node
        
        return Resource.create(attributes)
```

---

## 📂 目录结构

```text
04_core_components/
├── README.md                        # 本文件
├── telemetry_sdk.py                 # 统一遥测SDK
├── resource_detection_example.py    # 资源检测示例
├── context_propagation.py           # 上下文传播 (规划中)
└── instrumentation_helper.py        # 自动插桩助手 (规划中)
```

---

## 🚀 快速开始

### 1. 最简单的方式

```python
from telemetry_sdk import init_telemetry

# 一行代码初始化
sdk = init_telemetry("my-service")

# 获取tracer并使用
tracer = sdk.get_tracer(__name__)
with tracer.start_as_current_span("operation"):
    print("Hello OpenTelemetry!")

sdk.shutdown()
```

### 2. 使用OTLP导出到Collector

```python
from telemetry_sdk import init_telemetry

sdk = init_telemetry(
    service_name="my-service",
    exporter="otlp-grpc",
    endpoint="localhost:4317"
)

tracer = sdk.get_tracer(__name__)
meter = sdk.get_meter(__name__)

# 创建Span
with tracer.start_as_current_span("http-request"):
    # 记录Metrics
    counter = meter.create_counter("requests.total")
    counter.add(1, {"endpoint": "/api"})

sdk.shutdown()
```

### 3. 完整配置示例

```python
from telemetry_sdk import TelemetryConfig, TelemetrySDK

# 详细配置
config = TelemetryConfig(
    service_name="production-api",
    service_version="2.1.0",
    deployment_environment="production",
    
    # 使用OTLP导出
    trace_exporter="otlp-grpc",
    trace_endpoint="otel-collector:4317",
    
    # 使用Prometheus
    metric_exporter="prometheus",
    
    # 自定义Resource
    custom_resource_attributes={
        "team": "platform",
        "cost_center": "engineering"
    },
    
    # 性能优化
    max_export_batch_size=1024,
    schedule_delay_millis=3000,
)

sdk = TelemetrySDK(config)
sdk.start()

# 你的应用代码...

sdk.shutdown()
```

### 4. 资源检测示例

```bash
# 运行示例
python resource_detection_example.py
```

---

## 🎯 支持的导出器

### Traces导出器

| 导出器 | 配置值 | 端点示例 | 安装包 |
|--------|--------|---------|--------|
| **Console** | `console` | - | (内置) |
| **OTLP gRPC** | `otlp-grpc` | `localhost:4317` | `opentelemetry-exporter-otlp-proto-grpc` |
| **OTLP HTTP** | `otlp-http` | `http://localhost:4318/v1/traces` | `opentelemetry-exporter-otlp-proto-http` |
| **Jaeger** | `jaeger` | `localhost:6831` | `opentelemetry-exporter-jaeger` |

### Metrics导出器

| 导出器 | 配置值 | 端点示例 | 安装包 |
|--------|--------|---------|--------|
| **Console** | `console` | - | (内置) |
| **OTLP gRPC** | `otlp-grpc` | `localhost:4317` | `opentelemetry-exporter-otlp-proto-grpc` |
| **OTLP HTTP** | `otlp-http` | `http://localhost:4318/v1/metrics` | `opentelemetry-exporter-otlp-proto-http` |
| **Prometheus** | `prometheus` | `:8000/metrics` | `opentelemetry-exporter-prometheus` |

### Logs导出器

| 导出器 | 配置值 | 端点示例 | 安装包 |
|--------|--------|---------|--------|
| **Console** | `console` | - | (内置) |
| **OTLP gRPC** | `otlp-grpc` | `localhost:4317` | `opentelemetry-exporter-otlp-proto-grpc` |
| **OTLP HTTP** | `otlp-http` | `http://localhost:4318/v1/logs` | `opentelemetry-exporter-otlp-proto-http` |

---

## 💡 最佳实践

### 1. SDK初始化

**DO ✅**:

```python
# 应用启动时初始化一次
sdk = init_telemetry("my-service")

# 应用关闭时清理
import atexit
atexit.register(sdk.shutdown)

# 或在主函数中
if __name__ == "__main__":
    sdk = init_telemetry("my-service")
    try:
        main()
    finally:
        sdk.shutdown()
```

**DON'T ❌**:

```python
# 不要在每个请求中初始化
@app.route("/api")
def api():
    sdk = init_telemetry("my-service")  # 错误!
    # ...
```

### 2. Resource配置

**DO ✅**:

```python
# 使用标准属性
resource = Resource.create({
    ResourceAttributes.SERVICE_NAME: "my-service",
    ResourceAttributes.SERVICE_VERSION: "1.0.0",
    ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "production",
})

# 启用自动检测
config = TelemetryConfig(
    auto_detect_resources=True,
    # ...
)
```

**DON'T ❌**:

```python
# 不要使用非标准属性名
resource = Resource.create({
    "serviceName": "my-service",  # 错误!应该用service.name
    "version": "1.0.0",           # 错误!应该用service.version
})

# 不要禁用自动检测(除非有特殊原因)
config = TelemetryConfig(
    auto_detect_resources=False,  # 通常不推荐
)
```

### 3. 导出器选择

**开发环境**:

```python
sdk = init_telemetry("my-service", exporter="console")
```

**生产环境**:

```python
sdk = init_telemetry(
    "my-service",
    exporter="otlp-grpc",
    endpoint="otel-collector:4317"
)
```

**混合使用**:

```python
config = TelemetryConfig(
    trace_exporter="otlp-grpc",  # Traces用OTLP
    metric_exporter="prometheus",  # Metrics用Prometheus
    log_exporter="otlp-http",     # Logs用HTTP
)
```

### 4. 性能优化

```python
config = TelemetryConfig(
    # 批处理
    batch_export=True,
    
    # 调整缓冲区大小(根据流量)
    max_export_batch_size=512,    # 每批最多512个span
    max_queue_size=2048,           # 队列最多2048个span
    
    # 调整导出频率
    schedule_delay_millis=5000,   # 每5秒导出一次
    
    # Metrics导出间隔
    metric_export_interval_millis=60000,  # 每60秒导出一次
)
```

**流量特征对照表**:

| 流量特征 | batch_size | queue_size | delay_millis |
|---------|------------|------------|--------------|
| 低流量 (<10 req/s) | 128 | 512 | 10000 (10s) |
| 中流量 (10-100 req/s) | 512 | 2048 | 5000 (5s) |
| 高流量 (>100 req/s) | 1024 | 4096 | 2000 (2s) |

---

## 📊 架构图

### TelemetrySDK架构

```text
┌─────────────────────────────────────────────────────────┐
│                    TelemetrySDK                         │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌──────────────┐  ┌──────────────┐  ┌─────────────┐  │
│  │TracerProvider│  │MeterProvider │  │LogProvider  │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬──────┘  │
│         │                 │                  │         │
│         │                 │                  │         │
│  ┌──────▼─────────────────▼──────────────────▼──────┐  │
│  │            Resource (auto-detected)            │  │
│  │  - service.name                                 │  │
│  │  - service.version                              │  │
│  │  - host.name                                    │  │
│  │  - container.id                                 │  │
│  │  - k8s.pod.name                                 │  │
│  └─────────────────────────────────────────────────┘  │
│                                                         │
│  ┌─────────────────────────────────────────────────┐  │
│  │              Exporters                          │  │
│  ├─────────────────────────────────────────────────┤  │
│  │  Console │ OTLP-gRPC │ OTLP-HTTP │ Jaeger │ ... │  │
│  └─────────────────────────────────────────────────┘  │
│                                                         │
└─────────────────────────────────────────────────────────┘
            │                 │                 │
            ▼                 ▼                 ▼
     ┌──────────┐      ┌──────────┐      ┌──────────┐
     │ Jaeger   │      │Prometheus│      │  Loki    │
     └──────────┘      └──────────┘      └──────────┘
```

### Resource检测流程

```text
┌──────────────────────────────────────────────────┐
│             Base Resource                        │
│  (service.name, service.version)                 │
└────────────────┬─────────────────────────────────┘
                 │
        ┌────────▼────────┐
        │  Auto Detection  │
        └────────┬─────────┘
                 │
        ┌────────▼────────────────────────────┐
        │  Try each detector:                 │
        │  1. ProcessResourceDetector         │
        │  2. OTELResourceDetector            │
        │  3. DockerDetector                  │
        │  4. KubernetesDetector              │
        │  5. AWSDetector                     │
        │  6. CustomDetector                  │
        └────────┬────────────────────────────┘
                 │
        ┌────────▼────────┐
        │   Merge all     │
        │   resources     │
        └────────┬────────┘
                 │
        ┌────────▼────────────────────────────┐
        │     Final Resource                  │
        │  (includes all detected attributes) │
        └─────────────────────────────────────┘
```

---

## 🔧 配置参考

### 环境变量完整列表

```bash
# === Service信息 ===
OTEL_SERVICE_NAME=my-service
SERVICE_VERSION=1.0.0
OTEL_SERVICE_NAMESPACE=production
OTEL_DEPLOYMENT_ENVIRONMENT=prod

# === Traces ===
OTEL_TRACES_ENABLED=true
OTEL_TRACES_EXPORTER=otlp-grpc
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=localhost:4317

# === Metrics ===
OTEL_METRICS_ENABLED=true
OTEL_METRICS_EXPORTER=otlp-grpc
OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=localhost:4317

# === Logs ===
OTEL_LOGS_ENABLED=true
OTEL_LOGS_EXPORTER=otlp-http
OTEL_EXPORTER_OTLP_LOGS_ENDPOINT=http://localhost:4318/v1/logs

# === Resource ===
OTEL_RESOURCE_ATTRIBUTES=team=platform,component=api

# === Debug ===
OTEL_DEBUG=false
```

---

## 🔗 相关资源

### 官方文档

- [OpenTelemetry Python SDK](https://opentelemetry-python.readthedocs.io/)
- [Resource Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/resource/)
- [SDK Configuration](https://opentelemetry.io/docs/languages/sdk-configuration/)

### 本项目

- [数据模型](../03_data_models/)
- [采样策略](../05_sampling_performance/)
- [微服务实战](../06_use_cases/01_microservices_ecommerce/)

---

**最后更新**: 2025年10月10日  
**作者**: OTLP Python实现团队  
**状态**: ✅ 核心实现完成
