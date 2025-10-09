# Python OpenTelemetry SDK 完整指南

> **目标**: 掌握SDK使用、配置、最佳实践  
> **难度**: ⭐⭐ 中级  
> **阅读时间**: 3小时  
> **最后更新**: 2025年10月10日

---

## 目录

- [1. SDK架构深入](#1-sdk架构深入)
- [2. TracerProvider配置](#2-tracerprovider配置)
- [3. Span处理器](#3-span处理器)
- [4. Span导出器](#4-span导出器)
- [5. 采样策略](#5-采样策略)
- [6. Resource管理](#6-resource管理)
- [7. Context传播](#7-context传播)
- [8. MeterProvider配置](#8-meterprovider配置)
- [9. LoggerProvider配置](#9-loggerprovider配置)
- [10. 最佳实践](#10-最佳实践)

---

## 1. SDK架构深入

### SDK核心组件关系图

**Provider、Processor、Exporter三层架构**:

```mermaid
graph TB
    subgraph "应用代码层"
        App[应用代码]
    end
    
    subgraph "API层 (稳定接口)"
        TracerAPI[Tracer API]
        MeterAPI[Meter API]
        LoggerAPI[Logger API]
    end
    
    subgraph "SDK层 (实现)"
        TracerProvider[TracerProvider<br/>追踪提供者]
        MeterProvider[MeterProvider<br/>指标提供者]
        LoggerProvider[LoggerProvider<br/>日志提供者]
        
        Resource[Resource<br/>服务标识]
        Sampler[Sampler<br/>采样器]
        IDGenerator[IDGenerator<br/>ID生成器]
    end
    
    subgraph "Processor层 (处理)"
        BatchSpan[BatchSpanProcessor<br/>批量Span处理]
        SimpleSpan[SimpleSpanProcessor<br/>即时Span处理]
        MetricReader[MetricReader<br/>指标读取器]
        LogProcessor[LogRecordProcessor<br/>日志处理器]
    end
    
    subgraph "Exporter层 (导出)"
        OTLPExp[OTLP Exporter]
        ConsoleExp[Console Exporter]
        JaegerExp[Jaeger Exporter]
        PrometheusExp[Prometheus Exporter]
    end
    
    subgraph "后端"
        Collector[OTEL Collector]
        Jaeger[Jaeger]
        Prometheus[Prometheus]
    end
    
    App -->|使用| TracerAPI
    App -->|使用| MeterAPI
    App -->|使用| LoggerAPI
    
    TracerAPI -->|获取| TracerProvider
    MeterAPI -->|获取| MeterProvider
    LoggerAPI -->|获取| LoggerProvider
    
    Resource -->|配置| TracerProvider
    Resource -->|配置| MeterProvider
    Resource -->|配置| LoggerProvider
    
    Sampler -->|配置| TracerProvider
    IDGenerator -->|配置| TracerProvider
    
    TracerProvider -->|添加| BatchSpan
    TracerProvider -->|添加| SimpleSpan
    MeterProvider -->|添加| MetricReader
    LoggerProvider -->|添加| LogProcessor
    
    BatchSpan -->|使用| OTLPExp
    SimpleSpan -->|使用| ConsoleExp
    MetricReader -->|使用| OTLPExp
    MetricReader -->|使用| PrometheusExp
    LogProcessor -->|使用| OTLPExp
    
    OTLPExp -->|推送| Collector
    JaegerExp -->|推送| Jaeger
    PrometheusExp -->|拉取| Prometheus
    
    style App fill:#e1f5ff
    style TracerProvider fill:#ffe1e1
    style MeterProvider fill:#e1ffe1
    style LoggerProvider fill:#f0e1ff
    style Resource fill:#fff4e1
    style OTLPExp fill:#ffe4e1
    
    classDef apiLayer fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    classDef sdkLayer fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    classDef processorLayer fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    classDef exporterLayer fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    
    class TracerAPI,MeterAPI,LoggerAPI apiLayer
    class BatchSpan,SimpleSpan,MetricReader,LogProcessor processorLayer
    class OTLPExp,ConsoleExp,JaegerExp,PrometheusExp exporterLayer
```

**关键关系**:

- ✅ **API与SDK分离**: API保持稳定,SDK可替换
- ✅ **Provider管理组件**: 每个Provider管理对应的Processor
- ✅ **Processor处理数据**: 批量或即时处理
- ✅ **Exporter多样化**: 支持多种后端(OTLP/Jaeger/Prometheus等)
- ✅ **Resource统一配置**: 所有Provider共享服务信息

### 完整初始化示例

```python
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter
)
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter
)
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

# 1. 创建Resource
resource = Resource.create({
    SERVICE_NAME: "my-python-service",
    "service.version": "1.0.0",
    "deployment.environment": "production"
})

# 2. 创建TracerProvider
provider = TracerProvider(
    resource=resource,
    sampler=TraceIdRatioBased(0.1),  # 10%采样
    active_span_processor=None,
    id_generator=None,  # 使用默认
)

# 3. 添加Processor
otlp_exporter = OTLPSpanExporter(
    endpoint="localhost:4317",
    insecure=True
)
provider.add_span_processor(
    BatchSpanProcessor(otlp_exporter)
)

# 4. 设置为全局Provider
trace.set_tracer_provider(provider)

# 5. 获取Tracer
tracer = trace.get_tracer(
    __name__,
    "1.0.0"
)

# 6. 使用
with tracer.start_as_current_span("operation"):
    print("Traced operation")
```

### 组件关系图

```text
Application
     ↓ 使用
  Tracer (from API)
     ↓ 委托
TracerProvider (SDK)
     ├── Resource
     ├── Sampler
     ├── IDGenerator
     └── SpanProcessors []
             ├── SimpleSpanProcessor
             └── BatchSpanProcessor
                     ↓ 导出
                  Exporter
                     ├── OTLPSpanExporter
                     ├── ConsoleSpanExporter
                     └── InMemorySpanExporter
```

---

## 2. TracerProvider配置

### 基本配置

```python
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.sampling import (
    TraceIdRatioBased,
    ParentBased,
    ALWAYS_ON,
    ALWAYS_OFF
)
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator

provider = TracerProvider(
    # Resource: 服务标识
    resource=Resource.create({
        "service.name": "my-service",
        "service.version": "1.0.0"
    }),
    
    # Sampler: 采样策略
    sampler=ParentBased(
        root=TraceIdRatioBased(0.1)  # 根Span 10%
    ),
    
    # IDGenerator: ID生成器
    id_generator=RandomIdGenerator(),
    
    # Shutdown timeout
    shutdown_on_exit=True,
    
    # Limits
    span_limits=trace.SpanLimits(
        max_attributes=128,
        max_events=128,
        max_links=128,
        max_attribute_length=1024
    )
)
```

### SpanLimits配置

```python
from opentelemetry.sdk.trace import SpanLimits

# 自定义限制
limits = SpanLimits(
    max_attributes=256,           # 最多256个属性
    max_events=256,               # 最多256个事件
    max_links=128,                # 最多128个链接
    max_attribute_length=2048,    # 属性值最大长度
    max_span_attribute_length=None  # 不限制
)

provider = TracerProvider(span_limits=limits)

# 为什么需要限制？
"""
1. 内存保护: 防止OOM
2. 性能: 序列化成本
3. 存储: 后端限制
4. 网络: 传输大小

推荐值:
- 生产环境: 128-256个属性
- 开发环境: 更高限制或无限制
"""
```

---

## 3. Span处理器

### SimpleSpanProcessor

```python
from opentelemetry.sdk.trace.export import (
    SimpleSpanProcessor,
    ConsoleSpanExporter
)

# 同步导出 - 每个Span立即导出
processor = SimpleSpanProcessor(
    ConsoleSpanExporter()
)

provider.add_span_processor(processor)

# 适用场景:
# ✅ 开发调试
# ✅ 单元测试
# ✅ 低延迟要求 (但性能差)
# ❌ 生产环境 (阻塞主线程)
```

### BatchSpanProcessor (推荐)

```python
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter
)

# 批量异步导出
processor = BatchSpanProcessor(
    span_exporter=OTLPSpanExporter(
        endpoint="localhost:4317"
    ),
    
    # 批次配置
    max_queue_size=2048,           # 队列大小
    schedule_delay_millis=5000,    # 5秒批次间隔
    max_export_batch_size=512,     # 每批最多512个
    export_timeout_millis=30000,   # 30秒导出超时
)

provider.add_span_processor(processor)

# 性能特点:
"""
吞吐量: 25,000+ spans/s
延迟: 0-5秒 (取决于批次间隔)
内存: ~50MB (队列大小2048)
CPU: <3%
"""

# 调优建议:
"""
高吞吐场景:
- max_queue_size: 4096+
- max_export_batch_size: 1024+
- schedule_delay_millis: 10000+

低延迟场景:
- max_queue_size: 512-1024
- max_export_batch_size: 128-256
- schedule_delay_millis: 1000-2000
"""
```

### 多Processor配置

```python
# 同时导出到多个后端
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor
)

# Processor 1: OTLP导出到Collector
otlp_processor = BatchSpanProcessor(
    OTLPSpanExporter(endpoint="collector:4317")
)

# Processor 2: 控制台输出 (调试)
console_processor = SimpleSpanProcessor(
    ConsoleSpanExporter()
)

# Processor 3: 内存导出 (测试)
from opentelemetry.sdk.trace.export import InMemorySpanExporter
memory_exporter = InMemorySpanExporter()
memory_processor = SimpleSpanProcessor(memory_exporter)

provider.add_span_processor(otlp_processor)
provider.add_span_processor(console_processor)  # 仅开发环境
provider.add_span_processor(memory_processor)   # 仅测试环境
```

---

## 4. Span导出器

### OTLP/gRPC导出器

```python
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter
)

exporter = OTLPSpanExporter(
    # 端点
    endpoint="otel-collector:4317",
    
    # TLS配置
    insecure=False,  # 生产环境使用TLS
    credentials=grpc.ssl_channel_credentials(
        root_certificates=open('ca.pem', 'rb').read(),
        private_key=open('key.pem', 'rb').read(),
        certificate_chain=open('cert.pem', 'rb').read()
    ),
    
    # 认证
    headers={
        "authorization": "Bearer YOUR_API_KEY",
        "x-tenant-id": "tenant-123"
    },
    
    # 超时
    timeout=15,  # 秒
    
    # 压缩
    compression=Compression.Gzip,
    # 或 Compression.NoCompression / Compression.Deflate
)

# 性能对比:
"""
无压缩:
- 速度: 最快 (0ms压缩开销)
- 带宽: 最大 (10KB/span)
- CPU: 最低

Gzip:
- 速度: 快 (2-5ms压缩开销)
- 带宽: 中 (2-3KB/span, -70%)
- CPU: 中

Deflate:
- 速度: 中 (5-10ms压缩开销)
- 带宽: 最小 (1.5-2KB/span, -80%)
- CPU: 高

推荐: Gzip (性价比最高)
"""
```

### OTLP/HTTP导出器

```python
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter
)

exporter = OTLPSpanExporter(
    # HTTP端点
    endpoint="https://collector:4318/v1/traces",
    
    # Headers
    headers={
        "Content-Type": "application/x-protobuf",
        "Authorization": "Bearer TOKEN"
    },
    
    # 超时
    timeout=10,
    
    # 会话 (连接池)
    session=None,  # 使用默认
)

# gRPC vs HTTP选择:
"""
gRPC (推荐):
✅ 性能更好 (延迟-40%, 吞吐+50%)
✅ 双向流
✅ 更好的错误处理
❌ 配置复杂
❌ 防火墙可能阻止

HTTP:
✅ 广泛兼容
✅ 简单
✅ 防火墙友好
❌ 性能较差
❌ 单向请求

决策:
- 内网/高性能: gRPC
- 公网/简单: HTTP
"""
```

### 自定义导出器

```python
from opentelemetry.sdk.trace.export import (
    SpanExporter,
    SpanExportResult
)
from typing import Sequence
from opentelemetry.sdk.trace import ReadableSpan

class CustomSpanExporter(SpanExporter):
    """自定义导出器示例"""
    
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        """导出Span"""
        try:
            for span in spans:
                # 自定义处理逻辑
                self._send_to_backend(span)
            
            return SpanExportResult.SUCCESS
            
        except Exception as e:
            print(f"Export failed: {e}")
            return SpanExportResult.FAILURE
    
    def shutdown(self) -> None:
        """清理资源"""
        # 关闭连接等
        pass
    
    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """强制刷新"""
        # 确保所有数据已导出
        return True
    
    def _send_to_backend(self, span: ReadableSpan):
        """发送到后端"""
        data = {
            "trace_id": span.context.trace_id.to_bytes(16, 'big').hex(),
            "span_id": span.context.span_id.to_bytes(8, 'big').hex(),
            "name": span.name,
            "start_time": span.start_time,
            "end_time": span.end_time,
            "attributes": dict(span.attributes) if span.attributes else {}
        }
        
        # 发送逻辑
        # requests.post("http://backend/traces", json=data)
```

---

## 5. 采样策略

### 内置采样器

```python
from opentelemetry.sdk.trace.sampling import (
    # 1. 始终采样
    ALWAYS_ON,
    
    # 2. 始终不采样
    ALWAYS_OFF,
    
    # 3. 基于TraceID的比例采样
    TraceIdRatioBased,
    
    # 4. 父级决策采样
    ParentBased,
)

# 1. ALWAYS_ON: 全量采样
sampler = ALWAYS_ON
# 适用: 开发/调试环境

# 2. ALWAYS_OFF: 不采样
sampler = ALWAYS_OFF
# 适用: 禁用追踪

# 3. TraceIdRatioBased: 比例采样
sampler = TraceIdRatioBased(0.1)  # 10%
# 特点: 
# - 基于TraceID哈希
# - 同一Trace的所有Span采样决策一致
# - 无状态 (分布式友好)

# 4. ParentBased: 父级决策
sampler = ParentBased(
    root=TraceIdRatioBased(0.1),  # 根Span采样策略
    remote_parent_sampled=ALWAYS_ON,       # 远程父Span已采样
    remote_parent_not_sampled=ALWAYS_OFF,  # 远程父Span未采样
    local_parent_sampled=ALWAYS_ON,        # 本地父Span已采样
    local_parent_not_sampled=ALWAYS_OFF,   # 本地父Span未采样
)
# 适用: 生产环境 (最推荐)
```

### 自定义采样器

```python
from opentelemetry.sdk.trace.sampling import (
    Sampler,
    Decision,
    SamplingResult
)
from opentelemetry.trace import SpanKind, Link
from opentelemetry.util.types import Attributes
from typing import Optional, Sequence

class CustomSampler(Sampler):
    """自定义采样器: 基于属性的采样"""
    
    def __init__(self, base_ratio: float = 0.1):
        self.base_ratio = base_ratio
    
    def should_sample(
        self,
        parent_context: Optional["Context"],
        trace_id: int,
        name: str,
        kind: Optional[SpanKind] = None,
        attributes: Attributes = None,
        links: Sequence[Link] = None,
        trace_state: "TraceState" = None,
    ) -> SamplingResult:
        """采样决策"""
        
        # 1. 错误Span始终采样
        if attributes and attributes.get("error"):
            return SamplingResult(
                Decision.RECORD_AND_SAMPLE,
                attributes={"sampling.reason": "error"}
            )
        
        # 2. 特定用户100%采样 (VIP)
        if attributes and attributes.get("user.tier") == "premium":
            return SamplingResult(
                Decision.RECORD_AND_SAMPLE,
                attributes={"sampling.reason": "premium_user"}
            )
        
        # 3. 慢请求采样
        if attributes and attributes.get("http.route") == "/api/slow":
            return SamplingResult(
                Decision.RECORD_AND_SAMPLE,
                attributes={"sampling.reason": "slow_endpoint"}
            )
        
        # 4. 其他: 基于比例
        if (trace_id & 0xFFFFFFFF) < self.base_ratio * 0x100000000:
            return SamplingResult(Decision.RECORD_AND_SAMPLE)
        else:
            return SamplingResult(Decision.DROP)
    
    def get_description(self) -> str:
        return f"CustomSampler(base={self.base_ratio})"

# 使用
provider = TracerProvider(
    sampler=CustomSampler(base_ratio=0.1)
)
```

### 多层采样策略

```python
class MultiTierSampler(Sampler):
    """多层采样: 不同服务/环境不同策略"""
    
    def __init__(self):
        self.rules = [
            # (条件函数, 采样率, 原因)
            (lambda attrs: attrs.get("service.name") == "critical-service", 1.0, "critical"),
            (lambda attrs: attrs.get("deployment.environment") == "production", 0.1, "prod"),
            (lambda attrs: attrs.get("deployment.environment") == "staging", 0.5, "staging"),
            (lambda attrs: attrs.get("deployment.environment") == "dev", 1.0, "dev"),
        ]
        self.default_ratio = 0.01  # 默认1%
    
    def should_sample(self, parent_context, trace_id, name, kind, attributes, links, trace_state):
        if not attributes:
            attributes = {}
        
        # 应用规则
        for condition, ratio, reason in self.rules:
            if condition(attributes):
                if (trace_id & 0xFFFFFFFF) < ratio * 0x100000000:
                    return SamplingResult(
                        Decision.RECORD_AND_SAMPLE,
                        attributes={"sampling.reason": reason, "sampling.rate": ratio}
                    )
                else:
                    return SamplingResult(Decision.DROP)
        
        # 默认策略
        if (trace_id & 0xFFFFFFFF) < self.default_ratio * 0x100000000:
            return SamplingResult(Decision.RECORD_AND_SAMPLE)
        return SamplingResult(Decision.DROP)
```

---

## 6. Resource管理

### 自动检测Resource

```python
from opentelemetry.sdk.resources import (
    Resource,
    ResourceDetector,
    ProcessResourceDetector,
    OSResourceDetector
)

# 1. Process检测器
process_resource = ProcessResourceDetector().detect()
# 检测: process.pid, process.executable.name, process.command等

# 2. OS检测器
os_resource = OSResourceDetector().detect()
# 检测: os.type, os.description, os.version

# 3. 合并Resource
base_resource = Resource.create({
    "service.name": "my-service",
    "service.version": "1.0.0"
})

full_resource = base_resource.merge(process_resource).merge(os_resource)

provider = TracerProvider(resource=full_resource)

# 检测到的Resource示例:
"""
{
    "service.name": "my-service",
    "service.version": "1.0.0",
    "process.pid": 12345,
    "process.executable.name": "python",
    "process.runtime.name": "cpython",
    "process.runtime.version": "3.11.0",
    "os.type": "linux",
    "os.description": "Ubuntu 22.04",
    "host.name": "server-001"
}
"""
```

### 云平台Resource检测

```python
# AWS
from opentelemetry.sdk.resources import (
    AwsEc2ResourceDetector,
    AwsEcsResourceDetector,
    AwsEksResourceDetector,
    AwsLambdaResourceDetector
)

# AWS EC2
ec2_resource = AwsEc2ResourceDetector().detect()
# 检测: cloud.provider=aws, cloud.platform=aws_ec2, host.id, cloud.region等

# AWS ECS
ecs_resource = AwsEcsResourceDetector().detect()
# 检测: container.id, cloud.platform=aws_ecs等

# AWS EKS
eks_resource = AwsEksResourceDetector().detect()
# 检测: k8s.*属性

# AWS Lambda
lambda_resource = AwsLambdaResourceDetector().detect()
# 检测: faas.*, cloud.platform=aws_lambda

# 合并
cloud_resource = Resource.get_empty().merge(
    AwsEc2ResourceDetector().detect()
).merge(
    AwsEksResourceDetector().detect()
)
```

### 环境变量配置Resource

```python
import os

# 方法1: 手动从环境变量
resource = Resource.create({
    "service.name": os.getenv("SERVICE_NAME", "unknown"),
    "service.version": os.getenv("SERVICE_VERSION", "0.0.0"),
    "deployment.environment": os.getenv("ENVIRONMENT", "dev"),
})

# 方法2: 使用OTEL_RESOURCE_ATTRIBUTES环境变量
"""
export OTEL_RESOURCE_ATTRIBUTES="service.name=my-service,service.version=1.0.0,deployment.environment=production"
"""

# SDK自动读取
from opentelemetry.sdk.resources import Resource
resource = Resource.create()  # 自动从OTEL_RESOURCE_ATTRIBUTES读取

# 方法3: 组合
manual_resource = Resource.create({
    "service.name": "my-service"
})
env_resource = Resource.create()  # 从环境变量
final_resource = manual_resource.merge(env_resource)
```

---

## 7. Context传播

### W3C Trace Context

```python
from opentelemetry.propagate import inject, extract
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

# 客户端: 注入Context
def make_http_request():
    with tracer.start_as_current_span("http_request") as span:
        # 创建carrier (HTTP Headers)
        carrier = {}
        
        # 注入当前Context
        inject(carrier)
        
        # carrier现在包含:
        # {
        #     "traceparent": "00-5B8EFFF7...-EEE19B7E...-01",
        #     "tracestate": "vendor=value"
        # }
        
        # 发送HTTP请求
        import requests
        response = requests.get(
            "http://api/endpoint",
            headers=carrier  # 传播Context
        )
        return response

# 服务端: 提取Context
def handle_http_request(headers: dict):
    # 提取Context
    ctx = extract(headers)
    
    # 使用提取的Context
    with tracer.start_as_current_span("handle_request", context=ctx) as span:
        # 这个Span会继承trace_id
        span.set_attribute("http.method", "GET")
        process_request()
```

### Baggage传播

```python
from opentelemetry import baggage
from opentelemetry.propagate import inject, extract

# 设置Baggage
from opentelemetry import context

ctx = context.get_current()
ctx = baggage.set_baggage("user.id", "user-123", context=ctx)
ctx = baggage.set_baggage("tenant.id", "tenant-456", context=ctx)
context.attach(ctx)

# 注入 (同时注入TraceContext和Baggage)
carrier = {}
inject(carrier)
# carrier包含:
# {
#     "traceparent": "...",
#     "baggage": "user.id=user-123,tenant.id=tenant-456"
# }

# 提取
ctx = extract(carrier)

# 读取Baggage
user_id = baggage.get_baggage("user.id", context=ctx)  # "user-123"
tenant_id = baggage.get_baggage("tenant.id", context=ctx)  # "tenant-456"

# 在Span中使用Baggage
with tracer.start_as_current_span("operation", context=ctx) as span:
    user_id = baggage.get_baggage("user.id")
    span.set_attribute("user.id", user_id)
```

### 自定义Propagator

```python
from opentelemetry.propagators.textmap import (
    TextMapPropagator,
    CarrierT,
    Getter,
    Setter
)
from opentelemetry.context import Context
from typing import Optional

class CustomPropagator(TextMapPropagator):
    """自定义传播器"""
    
    def extract(
        self,
        carrier: CarrierT,
        context: Optional[Context] = None,
        getter: Getter = default_getter,
    ) -> Context:
        """从carrier提取Context"""
        if context is None:
            context = Context()
        
        # 提取自定义header
        custom_header = getter.get(carrier, "x-custom-trace-id")
        if custom_header:
            # 解析并设置到Context
            # ...
            pass
        
        return context
    
    def inject(
        self,
        carrier: CarrierT,
        context: Optional[Context] = None,
        setter: Setter = default_setter,
    ) -> None:
        """注入Context到carrier"""
        if context is None:
            context = Context()
        
        # 获取当前span
        span = trace.get_current_span(context)
        if span and span.get_span_context().is_valid:
            # 注入自定义header
            trace_id = format(span.get_span_context().trace_id, '032x')
            setter.set(carrier, "x-custom-trace-id", trace_id)
    
    @property
    def fields(self) -> set:
        return {"x-custom-trace-id"}

# 使用
from opentelemetry.propagate import set_global_textmap
set_global_textmap(CustomPropagator())
```

---

## 8. MeterProvider配置

### 8.1 基本配置

```python
from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
    ConsoleMetricExporter
)
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import (
    OTLPMetricExporter
)

# 创建Reader
otlp_exporter = OTLPMetricExporter(endpoint="localhost:4317")
reader = PeriodicExportingMetricReader(
    exporter=otlp_exporter,
    export_interval_millis=60000,  # 60秒导出间隔
    export_timeout_millis=30000     # 30秒超时
)

# 创建MeterProvider
provider = MeterProvider(
    resource=resource,
    metric_readers=[reader],
    views=[]  # Views配置
)

metrics.set_meter_provider(provider)

# 获取Meter
meter = metrics.get_meter(__name__, "1.0.0")
```

### Views配置 (聚合控制)

```python
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.view import View
from opentelemetry.sdk.metrics.aggregation import (
    ExplicitBucketHistogramAggregation,
    LastValueAggregation
)

# View 1: 自定义Histogram桶边界
histogram_view = View(
    instrument_name="http.server.duration",
    aggregation=ExplicitBucketHistogramAggregation(
        boundaries=[
            10, 50, 100, 200, 500,  # 毫秒
            1000, 2000, 5000, 10000
        ]
    )
)

# View 2: 属性过滤 (降低基数)
filtered_view = View(
    instrument_name="http.server.requests",
    attribute_keys=["http.method", "http.status_code"],
    # 只保留这两个属性,忽略其他
)

# View 3: LastValue聚合
last_value_view = View(
    instrument_name="system.cpu.usage",
    aggregation=LastValueAggregation()
)

provider = MeterProvider(
    metric_readers=[reader],
    views=[histogram_view, filtered_view, last_value_view]
)
```

---

## 9. LoggerProvider配置

### 9.1 基本配置

```python
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import (
    OTLPLogExporter
)
import logging

# 创建LoggerProvider
logger_provider = LoggerProvider(resource=resource)
set_logger_provider(logger_provider)

# 添加Processor
exporter = OTLPLogExporter(endpoint="localhost:4317")
processor = BatchLogRecordProcessor(
    exporter,
    max_queue_size=2048,
    schedule_delay_millis=5000,
    max_export_batch_size=512
)
logger_provider.add_log_record_processor(processor)

# 集成Python logging
handler = LoggingHandler(
    level=logging.INFO,
    logger_provider=logger_provider
)

# 配置root logger
root_logger = logging.getLogger()
root_logger.addHandler(handler)
root_logger.setLevel(logging.INFO)

# 使用 (自动关联Trace)
logging.info("User login successful", extra={"user.id": "user-123"})
```

---

## 10. 最佳实践

### 完整初始化模板

```python
# init_telemetry.py
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.sampling import ParentBased, TraceIdRatioBased
import os

def init_telemetry():
    """初始化OpenTelemetry"""
    
    # 1. Resource
    resource = Resource.create({
        SERVICE_NAME: os.getenv("SERVICE_NAME", "unknown-service"),
        "service.version": os.getenv("SERVICE_VERSION", "0.0.0"),
        "deployment.environment": os.getenv("ENVIRONMENT", "dev")
    })
    
    # 2. Sampler
    sample_rate = float(os.getenv("OTEL_TRACE_SAMPLE_RATE", "0.1"))
    sampler = ParentBased(root=TraceIdRatioBased(sample_rate))
    
    # 3. TracerProvider
    provider = TracerProvider(resource=resource, sampler=sampler)
    
    # 4. Exporter & Processor
    exporter = OTLPSpanExporter(
        endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "localhost:4317"),
        insecure=os.getenv("OTEL_EXPORTER_OTLP_INSECURE", "true") == "true"
    )
    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)
    
    # 5. 设置全局
    trace.set_tracer_provider(provider)
    
    print(f"OpenTelemetry initialized: {resource.attributes.get(SERVICE_NAME)}")

# main.py
from init_telemetry import init_telemetry

init_telemetry()
```

### 错误处理

```python
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

tracer = trace.get_tracer(__name__)

def handle_request():
    with tracer.start_as_current_span("request") as span:
        try:
            result = risky_operation()
            span.set_status(Status(StatusCode.OK))
            return result
            
        except ValueError as e:
            # 记录异常
            span.record_exception(e)
            span.set_status(
                Status(StatusCode.ERROR, "Invalid input")
            )
            span.set_attribute("error.type", "ValueError")
            raise
            
        except Exception as e:
            span.record_exception(e)
            span.set_status(Status(StatusCode.ERROR, str(e)))
            raise
```

### 优雅关闭

```python
import atexit
from opentelemetry import trace

provider = trace.get_tracer_provider()

def shutdown():
    """优雅关闭"""
    print("Shutting down OpenTelemetry...")
    if hasattr(provider, 'shutdown'):
        provider.shutdown()
    print("OpenTelemetry shutdown complete")

# 注册退出处理器
atexit.register(shutdown)

# 或在应用退出时显式调用
# shutdown()
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **维护者**: Python OTel文档团队
