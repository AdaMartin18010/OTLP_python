# Python 生产环境部署完整指南

> **目标**: 生产级部署、性能优化、配置管理  
> **难度**: ⭐⭐⭐ 高级  
> **最后更新**: 2025年10月10日

## 生产配置

### 生产环境部署架构图

**完整的生产级可观测性架构**:

```mermaid
flowchart TB
    subgraph "应用层"
        App1[Python应用实例1]
        App2[Python应用实例2]
        App3[Python应用实例N]
    end
    
    subgraph "SDK配置"
        Resource[Resource<br/>服务标识]
        Sampler[采样器<br/>10%采样]
        BatchProc[BatchProcessor<br/>批量处理]
    end
    
    subgraph "网络层"
        LB[负载均衡器]
    end
    
    subgraph "Collector集群"
        Collector1[OTEL Collector 1]
        Collector2[OTEL Collector 2]
        Collector3[OTEL Collector N]
    end
    
    subgraph "存储后端"
        Jaeger[(Jaeger<br/>追踪存储)]
        Prometheus[(Prometheus<br/>指标存储)]
        Loki[(Loki<br/>日志存储)]
    end
    
    subgraph "可视化层"
        Grafana[Grafana<br/>统一仪表板]
    end
    
    subgraph "告警系统"
        AlertManager[Alert Manager<br/>告警管理]
        PagerDuty[PagerDuty<br/>值班通知]
    end
    
    App1 -->|OTLP gRPC| LB
    App2 -->|OTLP gRPC| LB
    App3 -->|OTLP gRPC| LB
    
    Resource -.->|配置| App1
    Resource -.->|配置| App2
    Resource -.->|配置| App3
    
    Sampler -.->|10%| App1
    BatchProc -.->|批量| App1
    
    LB -->|分发| Collector1
    LB -->|分发| Collector2
    LB -->|分发| Collector3
    
    Collector1 -->|Traces| Jaeger
    Collector1 -->|Metrics| Prometheus
    Collector1 -->|Logs| Loki
    
    Collector2 -->|Traces| Jaeger
    Collector2 -->|Metrics| Prometheus
    Collector2 -->|Logs| Loki
    
    Collector3 -->|Traces| Jaeger
    Collector3 -->|Metrics| Prometheus
    Collector3 -->|Logs| Loki
    
    Jaeger -->|查询| Grafana
    Prometheus -->|查询| Grafana
    Loki -->|查询| Grafana
    
    Prometheus -->|告警规则| AlertManager
    AlertManager -->|通知| PagerDuty
    
    style App1 fill:#e1f5ff
    style App2 fill:#e1f5ff
    style App3 fill:#e1f5ff
    style LB fill:#fff4e1
    style Collector1 fill:#ffe1e1
    style Collector2 fill:#ffe1e1
    style Collector3 fill:#ffe1e1
    style Grafana fill:#e1ffe1
    
    classDef storage fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    class Jaeger,Prometheus,Loki storage
```

**生产部署关键点**:

- ✅ **应用实例**: 多实例部署,负载均衡
- ✅ **Collector集群**: 高可用,水平扩展
- ✅ **存储分离**: Traces/Metrics/Logs独立存储
- ✅ **统一可视化**: Grafana统一查询界面
- ✅ **告警系统**: 实时监控和通知
- ✅ **采样策略**: 10%采样降低成本
- ✅ **批量处理**: 减少网络开销

### 完整初始化模板

```python
# telemetry.py
import os
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
import logging

def init_telemetry():
    """生产环境遥测初始化"""
    
    # 1. Resource配置
    resource = Resource.create({
        SERVICE_NAME: os.getenv("SERVICE_NAME", "unknown-service"),
        "service.version": os.getenv("SERVICE_VERSION", "0.0.0"),
        "deployment.environment": os.getenv("ENVIRONMENT", "production"),
        "service.namespace": os.getenv("NAMESPACE", "default"),
    })
    
    # 2. 采样策略
    sample_rate = float(os.getenv("OTEL_TRACE_SAMPLE_RATE", "0.1"))
    sampler = ParentBased(root=TraceIdRatioBased(sample_rate))
    
    # 3. TracerProvider
    provider = TracerProvider(
        resource=resource,
        sampler=sampler
    )
    
    # 4. 导出器配置
    exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "localhost:4317"),
        insecure=os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "false") == "true",
        headers={
            "authorization": f"Bearer {os.getenv('OTEL_API_KEY', '')}"
        } if os.getenv('OTEL_API_KEY') else {}
    )
    
    # 5. 批处理配置
    processor = BatchSpanProcessor(
        exporter,
        max_queue_size=int(os.getenv("OTEL_BSP_MAX_QUEUE_SIZE", "2048")),
        schedule_delay_millis=int(os.getenv("OTEL_BSP_SCHEDULE_DELAY", "5000")),
        max_export_batch_size=int(os.getenv("OTEL_BSP_MAX_EXPORT_BATCH_SIZE", "512")),
        export_timeout_millis=int(os.getenv("OTEL_BSP_EXPORT_TIMEOUT", "30000"))
    )
    
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)
    
    # 6. 优雅关闭
    import atexit
    atexit.register(lambda: provider.shutdown())
    
    logging.info(f"OpenTelemetry initialized: {resource.attributes.get(SERVICE_NAME)}")

# main.py
from telemetry import init_telemetry

if __name__ == "__main__":
    init_telemetry()
    # 启动应用
```

## 环境变量配置

```bash
# .env.production
SERVICE_NAME=my-python-service
SERVICE_VERSION=1.0.0
ENVIRONMENT=production
NAMESPACE=production

# OpenTelemetry配置
OTEL_EXPORTER_OTLP_ENDPOINT=otel-collector:4317
OTEL_EXPORTER_OTLP_INSECURE=false
OTEL_API_KEY=your_api_key_here

# 采样率
OTEL_TRACE_SAMPLE_RATE=0.1  # 10%

# 批处理配置
OTEL_BSP_MAX_QUEUE_SIZE=4096
OTEL_BSP_SCHEDULE_DELAY=10000  # 10秒
OTEL_BSP_MAX_EXPORT_BATCH_SIZE=1024
OTEL_BSP_EXPORT_TIMEOUT=30000

# Resource属性
OTEL_RESOURCE_ATTRIBUTES=deployment.environment=production,k8s.cluster.name=prod-cluster
```

## Docker部署

```dockerfile
# Dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 环境变量
ENV PYTHONUNBUFFERED=1
ENV SERVICE_NAME=my-service
ENV OTEL_EXPORTER_OTLP_ENDPOINT=otel-collector:4317

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s \
  CMD python healthcheck.py || exit 1

# 启动
CMD ["python", "main.py"]
```

```yaml
# docker-compose.yml
version: '3.8'

services:
  app:
    build: .
    environment:
      - SERVICE_NAME=my-service
      - SERVICE_VERSION=1.0.0
      - ENVIRONMENT=production
      - OTEL_EXPORTER_OTLP_ENDPOINT=otel-collector:4317
      - OTEL_TRACE_SAMPLE_RATE=0.1
    depends_on:
      - otel-collector
  
  otel-collector:
    image: otel/opentelemetry-collector:0.90.0
    command: ["--config=/etc/otel-collector-config.yaml"]
    volumes:
      - ./otel-collector-config.yaml:/etc/otel-collector-config.yaml
    ports:
      - "4317:4317"  # OTLP gRPC
      - "4318:4318"  # OTLP HTTP
```

## Kubernetes部署

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-service
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: my-service
  template:
    metadata:
      labels:
        app: my-service
    spec:
      containers:
      - name: app
        image: my-service:1.0.0
        env:
        - name: SERVICE_NAME
          value: "my-service"
        - name: SERVICE_VERSION
          value: "1.0.0"
        - name: ENVIRONMENT
          value: "production"
        - name: OTEL_EXPORTER_OTLP_ENDPOINT
          value: "otel-collector.monitoring.svc.cluster.local:4317"
        - name: OTEL_TRACE_SAMPLE_RATE
          value: "0.1"
        - name: K8S_POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: K8S_NAMESPACE
          valueFrom:
            fieldRef:
              fieldPath: metadata.namespace
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
```

## 性能优化

### 批处理优化

```python
"""
批处理参数调优:

高吞吐量场景 (>10k spans/s):
- max_queue_size: 4096+
- schedule_delay_millis: 10000-30000
- max_export_batch_size: 1024-2048

低延迟场景 (<1s延迟):
- max_queue_size: 512-1024
- schedule_delay_millis: 1000-2000
- max_export_batch_size: 128-256

平衡场景 (推荐):
- max_queue_size: 2048
- schedule_delay_millis: 5000
- max_export_batch_size: 512
"""

# 动态配置
import psutil

def get_optimal_queue_size():
    """根据系统资源动态配置"""
    cpu_count = psutil.cpu_count()
    memory_gb = psutil.virtual_memory().total / (1024**3)
    
    # 基于资源调整
    if memory_gb > 8 and cpu_count >= 4:
        return 4096  # 高配置
    elif memory_gb > 4:
        return 2048  # 中配置
    else:
        return 1024  # 低配置
```

### 采样优化

```python
from opentelemetry.sdk.trace.sampling import (
    Sampler,
    Decision,
    SamplingResult
)

class AdaptiveSampler(Sampler):
    """自适应采样器"""
    
    def __init__(self, base_rate=0.1, error_rate=1.0):
        self.base_rate = base_rate
        self.error_rate = error_rate
    
    def should_sample(self, parent_context, trace_id, name, kind, attributes, links, trace_state):
        # ERROR始终采样
        if attributes and attributes.get("error"):
            return SamplingResult(Decision.RECORD_AND_SAMPLE)
        
        # 慢请求100%采样
        if attributes and attributes.get("slow_request"):
            return SamplingResult(Decision.RECORD_AND_SAMPLE)
        
        # 正常请求基础采样
        if (trace_id & 0xFFFFFFFF) < self.base_rate * 0x100000000:
            return SamplingResult(Decision.RECORD_AND_SAMPLE)
        
        return SamplingResult(Decision.DROP)
```

## 监控指标

### 应用指标

```python
from opentelemetry import metrics
import psutil
import time

meter = metrics.get_meter(__name__)

# 1. 系统资源
cpu_gauge = meter.create_observable_gauge(
    "system.cpu.usage",
    callbacks=[lambda: [(psutil.cpu_percent(), {})]],
    unit="%"
)

memory_gauge = meter.create_observable_gauge(
    "system.memory.usage",
    callbacks=[lambda: [(psutil.virtual_memory().percent, {})]],
    unit="%"
)

# 2. GC指标
import gc

gc_collections = meter.create_counter(
    "python.gc.collections",
    unit="1"
)

def track_gc():
    for gen in range(3):
        count = gc.get_count()[gen]
        gc_collections.add(count, {"generation": str(gen)})
```

## 故障排查

### 健康检查

```python
# healthcheck.py
from opentelemetry import trace
import sys

def health_check():
    """健康检查"""
    try:
        # 检查TracerProvider
        provider = trace.get_tracer_provider()
        if not provider:
            print("ERROR: TracerProvider not initialized")
            return False
        
        # 检查导出器
        # ... 检查逻辑
        
        print("OK: All health checks passed")
        return True
        
    except Exception as e:
        print(f"ERROR: Health check failed: {e}")
        return False

if __name__ == "__main__":
    if health_check():
        sys.exit(0)
    else:
        sys.exit(1)
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
