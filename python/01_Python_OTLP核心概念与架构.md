# Python OpenTelemetry 核心概念与架构

> **目标**: 建立完整的知识体系，理解概念定义、属性关系、架构设计  
> **难度**: ⭐ 入门  
> **阅读时间**: 2小时  
> **最后更新**: 2025年10月10日

---

## 目录

- [Python OpenTelemetry 核心概念与架构](#python-opentelemetry-核心概念与架构)
  - [目录](#目录)
  - [1. 核心概念体系](#1-核心概念体系)
    - [1.1 OpenTelemetry三大支柱](#11-opentelemetry三大支柱)
    - [1.2 概念关系图](#12-概念关系图)
    - [1.3 形式化定义](#13-形式化定义)
  - [2. OTLP协议核心](#2-otlp协议核心)
    - [2.1 协议定义](#21-协议定义)
    - [2.2 传输层](#22-传输层)
    - [2.3 编码格式](#23-编码格式)
  - [3. Python SDK架构](#3-python-sdk架构)
    - [3.1 整体架构](#31-整体架构)
    - [3.2 核心组件](#32-核心组件)
    - [3.3 数据流](#33-数据流)
  - [4. 知识概念详解](#4-知识概念详解)
    - [4.1 Traces追踪](#41-traces追踪)
    - [4.2 Metrics指标](#42-metrics指标)
    - [4.3 Logs日志](#43-logs日志)
    - [4.4 Profiles性能分析](#44-profiles性能分析)
  - [5. 属性与关系模型](#5-属性与关系模型)
    - [5.1 Resource资源](#51-resource资源)
    - [5.2 Attributes属性](#52-attributes属性)
    - [5.3 Context上下文](#53-context上下文)
  - [6. Python实现特点](#6-python实现特点)
    - [6.1 语言特性](#61-语言特性)
    - [6.2 包结构](#62-包结构)
    - [6.3 版本兼容性](#63-版本兼容性)
  - [小结](#小结)

---

## 1. 核心概念体系

### 1.1 OpenTelemetry三大支柱

**OpenTelemetry (OTel)** 是云原生计算基金会(CNCF)的可观测性框架，提供统一的API、SDK和工具。

```text
┌────────────────────────────────────────────────────────────┐
│                     OpenTelemetry                          │
│                    (可观测性统一框架)                       │
└────────────────────────────────────────────────────────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
   ┌────▼────┐         ┌────▼────┐        ┌────▼────┐
   │ Traces  │         │ Metrics │        │  Logs   │
   │  追踪    │         │  指标   │        │  日志   │
   └────┬────┘         └────┬────┘        └────┬────┘
        │                   │                   │
   ┌────▼──────────────────────────────────────▼────┐
   │            OTLP (传输协议)                      │
   │         gRPC / HTTP + Protobuf                 │
   └────────────────────────────────────────────────┘
                            │
   ┌────────────────────────▼────────────────────────┐
   │        Backend (存储与分析)                      │
   │  Jaeger / Prometheus / Loki / Tempo / ...       │
   └─────────────────────────────────────────────────┘
```

**核心价值**:

```python
# 统一的可观测性 = Traces + Metrics + Logs
observability = {
    "traces": "分布式追踪 - 请求在系统中的完整路径",
    "metrics": "指标监控 - 系统的量化度量",
    "logs": "日志记录 - 离散事件的详细信息"
}

# 为什么需要三者结合？
# 1. Traces: 回答"在哪里出错？"
# 2. Metrics: 回答"什么时候出错？"
# 3. Logs: 回答"为什么出错？"
```

### 1.2 概念关系图

**实体关系模型 (Entity-Relationship Model)**:

```text
┌─────────────┐
│  Resource   │ 1:N   ┌──────────────┐
│   资源      ├──────▶│   Signal     │
└─────────────┘       │   信号       │
                      └───────┬──────┘
                              │
           ┌──────────────────┼──────────────────┐
           │                  │                  │
      ┌────▼────┐        ┌────▼────┐       ┌────▼────┐
      │  Trace  │        │ Metric  │       │   Log   │
      │         │        │         │       │         │
      └────┬────┘        └─────────┘       └─────────┘
           │ 1:N
      ┌────▼────┐
      │  Span   │
      │         │
      └────┬────┘
           │ 1:N
      ┌────▼────┐
      │  Event  │
      │  Link   │
      └─────────┘

关系说明:
- Resource (1) → Signal (N): 一个资源产生多个信号
- Trace (1) → Span (N): 一个追踪包含多个Span
- Span (1) → Event/Link (N): 一个Span包含多个事件/链接
```

**核心实体定义**:

```python
from typing import Dict, List, Optional
from dataclasses import dataclass
from enum import Enum

# 1. Resource: 标识产生遥测数据的实体
@dataclass
class Resource:
    """资源 - 描述产生遥测数据的服务/进程/主机"""
    attributes: Dict[str, any]  # service.name, host.name等
    schema_url: Optional[str] = None
    
    # 示例
    # Resource(attributes={
    #     "service.name": "user-service",
    #     "service.version": "1.0.0",
    #     "deployment.environment": "production",
    #     "host.name": "ip-10-0-1-42"
    # })

# 2. Attributes: 键值对元数据
Attributes = Dict[str, any]  # 可以是字符串、数字、布尔、数组

# 3. Context: 传播上下文
@dataclass
class TraceContext:
    """W3C Trace Context"""
    trace_id: str     # 128位，32字符十六进制
    span_id: str      # 64位，16字符十六进制
    trace_flags: int  # 采样标志
    trace_state: Optional[str] = None  # 厂商特定状态
```

### 1.3 形式化定义

**OpenTelemetry形式化系统**:

```text
定义 1 (OpenTelemetry系统):
OTel = (R, S, A, C, E)

其中:
R: Resources = {(name, attributes)} 
   资源集合，每个资源有名称和属性

S: Signals = Traces ∪ Metrics ∪ Logs ∪ Profiles
   信号集合，四种信号类型的并集

A: Attributes = {(key, value, type)}
   属性集合，键值对及类型

C: Context = {(trace_id, span_id, flags, state)}
   上下文集合，追踪上下文信息

E: Exporters = {(protocol, endpoint, encoding)}
   导出器集合，定义如何发送数据

约束条件:
1. ∀s ∈ S, ∃!r ∈ R: belongs_to(s, r)
   每个信号属于唯一的资源

2. ∀c ∈ C: trace_id ≠ 0 ∧ span_id ≠ 0
   上下文标识符必须非零

3. ∀a ∈ A: is_valid_type(a.type)
   属性值必须是合法类型
```

**Traces形式化定义**:

```text
定义 2 (Trace追踪):
Trace = (tid, S, R)

其中:
- tid ∈ TraceID = {0,1}^128 \ {0^128}
  追踪ID，128位非零
  
- S = {s₁, s₂, ..., sₙ} where sᵢ is Span
  Span集合
  
- R ⊆ S × S is parent-child relation
  父子关系，有向无环图(DAG)

Span定义:
Span = (sid, pid, name, kind, t_start, t_end, attrs, events, links, status)

约束:
1. ∀s ∈ S: s.trace_id = tid
   所有Span属于同一trace

2. (R, S) is DAG
   父子关系构成有向无环图

3. ∀s ∈ S: t_start ≤ t_end
   开始时间不晚于结束时间
```

**Python类型系统映射**:

```python
from typing import Protocol, runtime_checkable
from abc import ABC, abstractmethod

@runtime_checkable
class Telemetry(Protocol):
    """遥测数据协议"""
    resource: Resource
    instrumentation_scope: 'InstrumentationScope'
    schema_url: Optional[str]

class Span(Telemetry):
    """Span实现遥测数据协议"""
    trace_id: bytes  # 16字节
    span_id: bytes   # 8字节
    parent_span_id: Optional[bytes]
    name: str
    kind: 'SpanKind'
    start_time: int  # 纳秒时间戳
    end_time: int
    attributes: Attributes
    events: List['Event']
    links: List['Link']
    status: 'Status'

# 类型安全保证
def process_telemetry(data: Telemetry) -> None:
    """类型安全的遥测数据处理"""
    assert isinstance(data, Telemetry)
    assert data.resource is not None
```

---

## 2. OTLP协议核心

### 2.1 协议定义

**OTLP (OpenTelemetry Protocol)** 是用于传输遥测数据的标准协议。

```text
OTLP = (Transport, Encoding, Signals)

Transport ∈ {gRPC, HTTP/1.1, HTTP/2}
Encoding ∈ {Protobuf, JSON}
Signals ∈ {Traces, Metrics, Logs, Profiles}

协议栈:
┌─────────────────────────────────────┐
│  Application Layer                  │
│  TracesData / MetricsData / LogData │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│  Presentation Layer                 │
│  Protocol Buffers / JSON            │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│  Session Layer                      │
│  OTLP Request/Response              │
└─────────────────┬───────────────────┘
                  │
┌─────────────────▼───────────────────┐
│  Transport Layer                    │
│  gRPC (HTTP/2) or HTTP/1.1          │
└─────────────────────────────────────┘
```

**Python中的OTLP**:

```python
# OTLP导出器选择
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter as GrpcSpanExporter
)
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter as HttpSpanExporter
)

# gRPC导出器 (默认，推荐)
grpc_exporter = GrpcSpanExporter(
    endpoint="localhost:4317",    # gRPC端口
    insecure=True,                # 开发环境
    # headers={"api-key": "secret"}  # 认证
)

# HTTP导出器 (更广泛兼容)
http_exporter = HttpSpanExporter(
    endpoint="http://localhost:4318/v1/traces",  # HTTP端点
    # timeout=10,  # 超时设置
)

# 性能对比
"""
gRPC vs HTTP:
┌──────────────┬─────────┬─────────┬──────────┐
│ 维度         │ gRPC    │ HTTP    │ 说明     │
├──────────────┼─────────┼─────────┼──────────┤
│ 延迟         │ 3ms     │ 5ms     │ gRPC更快 │
│ 吞吐量       │ 25k/s   │ 15k/s   │ gRPC更高 │
│ 数据大小     │ 1KB     │ 2.5KB   │ 二进制   │
│ 兼容性       │ 中      │ 高      │ HTTP广泛 │
│ 复杂度       │ 高      │ 低      │ gRPC复杂 │
└──────────────┴─────────┴─────────┴──────────┘

推荐:
- 生产环境高吞吐: gRPC + Protobuf
- 快速集成/调试: HTTP + JSON
"""
```

### 2.2 传输层

**gRPC传输 (推荐)**:

```python
# gRPC服务定义 (自动生成)
"""
service TraceService {
  rpc Export(ExportTraceServiceRequest) 
    returns (ExportTraceServiceResponse) {}
}

message ExportTraceServiceRequest {
  repeated ResourceSpans resource_spans = 1;
}

message ExportTraceServiceResponse {
  PartialSuccess partial_success = 1;
}
"""

# Python使用示例
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter
)

# 配置gRPC导出器
exporter = OTLPSpanExporter(
    endpoint="otel-collector:4317",
    insecure=False,  # 生产环境使用TLS
    credentials=None,  # TLS凭证
    headers={
        "authorization": "Bearer YOUR_TOKEN"
    },
    timeout=15,  # 请求超时(秒)
    compression="gzip",  # 压缩算法
)

# 批处理器(性能优化)
processor = BatchSpanProcessor(
    exporter,
    max_queue_size=2048,       # 队列大小
    schedule_delay_millis=5000, # 5秒批次
    max_export_batch_size=512,  # 批次大小
    export_timeout_millis=30000 # 导出超时
)

provider = TracerProvider()
provider.add_span_processor(processor)
```

**HTTP传输**:

```python
from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter
)

# HTTP/Protobuf (性能好)
exporter = OTLPSpanExporter(
    endpoint="http://otel-collector:4318/v1/traces",
    headers={"Content-Type": "application/x-protobuf"},
)

# HTTP/JSON (易调试)
import json
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult

class JSONSpanExporter(SpanExporter):
    """自定义JSON导出器"""
    
    def export(self, spans):
        """导出为JSON"""
        data = {
            "resourceSpans": [{
                "resource": self._serialize_resource(span.resource),
                "scopeSpans": [{
                    "scope": self._serialize_scope(span.instrumentation_scope),
                    "spans": [self._serialize_span(span) for span in spans]
                }]
            }]
        }
        
        # HTTP POST
        response = requests.post(
            "http://collector:4318/v1/traces",
            json=data,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            return SpanExportResult.SUCCESS
        return SpanExportResult.FAILURE
```

### 2.3 编码格式

**Protocol Buffers (默认)**:

```python
# Protobuf编码示例
"""
message Span {
  bytes trace_id = 1;          // 16字节
  bytes span_id = 2;           // 8字节
  string trace_state = 3;      // 可选
  bytes parent_span_id = 4;    // 8字节
  string name = 5;             // Span名称
  SpanKind kind = 6;           // Span类型
  fixed64 start_time_unix_nano = 7;  // 开始时间
  fixed64 end_time_unix_nano = 8;    // 结束时间
  repeated KeyValue attributes = 9;   // 属性
  ...
}
"""

# Python自动序列化
from opentelemetry.proto.trace.v1.trace_pb2 import Span as PbSpan

span_pb = PbSpan(
    trace_id=b'\x5B\x8E\xFF\xF7\x98\x03\x81\x03...',  # 16字节
    span_id=b'\xEE\xE1\x9B\x7E\xC3\xC1\xB1\x74',      # 8字节
    name="GET /api/users",
    kind=SpanKind.SERVER,
    start_time_unix_nano=1728518400000000000,
    end_time_unix_nano=1728518400050000000,
)

# 序列化为二进制
binary_data = span_pb.SerializeToString()  # 高效紧凑
```

**JSON编码 (v1.1.0+)**:

```python
# JSON编码示例
import json

span_json = {
    "traceId": "5B8EFFF798038103D269B633813FC60C",  # 十六进制字符串
    "spanId": "EEE19B7EC3C1B174",
    "name": "GET /api/users",
    "kind": "SPAN_KIND_SERVER",
    "startTimeUnixNano": "1728518400000000000",  # 字符串表示大整数
    "endTimeUnixNano": "1728518400050000000",
    "attributes": [
        {"key": "http.method", "value": {"stringValue": "GET"}},
        {"key": "http.status_code", "value": {"intValue": "200"}}
    ]
}

json_str = json.dumps(span_json)  # 人类可读
```

**编码选择决策树**:

```text
需要选择编码格式？
        │
        ├─ 生产环境？─ Yes ─> Protobuf (性能最优)
        │                      ├─ 数据大小: -60%
        │                      ├─ 序列化: 快3-5倍
        │                      └─ CPU: 节省30%
        │
        ├─ 开发调试？─ Yes ─> JSON (易读)
        │                      ├─ 人类可读
        │                      ├─ 浏览器支持
        │                      └─ 调试友好
        │
        └─ 浏览器？─ Yes ─> JSON (必须)
                             └─ fetch() API原生支持
```

---

## 3. Python SDK架构

### 3.1 整体架构

**OpenTelemetry Python架构全景图**:

```mermaid
graph TB
    subgraph "Application Layer"
        App[Your Application]
    end
    
    subgraph "OpenTelemetry API"
        TracerAPI[Tracer API]
        MeterAPI[Meter API]
        LoggerAPI[Logger API]
    end
    
    subgraph "OpenTelemetry SDK"
        TracerProvider[TracerProvider]
        MeterProvider[MeterProvider]
        LoggerProvider[LoggerProvider]
        
        SpanProcessor[SpanProcessor]
        MetricReader[MetricReader]
        LogProcessor[LogRecordProcessor]
    end
    
    subgraph "Exporters"
        OTLPExporter[OTLP Exporter]
        ConsoleExporter[Console Exporter]
        CustomExporter[Custom Exporter]
    end
    
    subgraph "Backends"
        Jaeger[Jaeger]
        Prometheus[Prometheus]
        Loki[Loki]
        Collector[OTEL Collector]
    end
    
    App -->|使用| TracerAPI
    App -->|使用| MeterAPI
    App -->|使用| LoggerAPI
    
    TracerAPI -->|实现| TracerProvider
    MeterAPI -->|实现| MeterProvider
    LoggerAPI -->|实现| LoggerProvider
    
    TracerProvider -->|处理| SpanProcessor
    MeterProvider -->|读取| MetricReader
    LoggerProvider -->|处理| LogProcessor
    
    SpanProcessor -->|导出| OTLPExporter
    MetricReader -->|导出| OTLPExporter
    LogProcessor -->|导出| OTLPExporter
    
    SpanProcessor -.->|调试| ConsoleExporter
    
    OTLPExporter -->|gRPC/HTTP| Collector
    Collector -->|转发| Jaeger
    Collector -->|转发| Prometheus
    Collector -->|转发| Loki
    
    style App fill:#e1f5ff
    style TracerProvider fill:#ffe1e1
    style MeterProvider fill:#e1ffe1
    style LoggerProvider fill:#f0e1ff
    style OTLPExporter fill:#fff4e1
```

**OpenTelemetry Python架构**:

```text
┌─────────────────────────────────────────────────────────────┐
│                  Application Code                           │
│           (使用 opentelemetry-api)                           │
└────────────────────────┬────────────────────────────────────┘
                         │ 依赖抽象接口
┌────────────────────────▼────────────────────────────────────┐
│                  opentelemetry-api                          │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │  Tracer  │  │  Meter   │  │  Logger  │  │ Context  │   │
│  │   API    │  │   API    │  │   API    │  │   API    │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ 实现接口
┌────────────────────────▼────────────────────────────────────┐
│                  opentelemetry-sdk                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │TracerProvider│  │MeterProvider │  │LoggerProvider│     │
│  │    ├─Tracer  │  │   ├─Meter    │  │   ├─Logger   │     │
│  │    ├─Sampler │  │   ├─Reader   │  │   ├─Processor│     │
│  │    ├─Processor│ │   └─Views    │  │   └─Exporter │     │
│  │    └─Exporter│  └──────────────┘  └──────────────┘     │
│  └──────────────┘                                           │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │   Resource   │  │  ID Generator│  │  Propagator  │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└────────────────────────┬────────────────────────────────────┘
                         │ 导出数据
┌────────────────────────▼────────────────────────────────────┐
│               opentelemetry-exporter-*                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐   │
│  │   OTLP   │  │  Jaeger  │  │  Zipkin  │  │ Console  │   │
│  │ gRPC/HTTP│  │          │  │          │  │  (Debug) │   │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘   │
└────────────────────────┬────────────────────────────────────┘
                         │ 网络传输
┌────────────────────────▼────────────────────────────────────┐
│                   Backend Systems                           │
│     Jaeger / Prometheus / Loki / Tempo / ...               │
└─────────────────────────────────────────────────────────────┘
```

**包依赖关系**:

```python
# requirements.txt 示例
opentelemetry-api==1.25.0           # 核心API (必需)
opentelemetry-sdk==1.25.0           # SDK实现 (必需)
opentelemetry-exporter-otlp==1.25.0 # OTLP导出器

# 可选: 自动插桩
opentelemetry-instrumentation==0.46b0
opentelemetry-instrumentation-requests==0.46b0
opentelemetry-instrumentation-fastapi==0.46b0

# 可选: 其他导出器
opentelemetry-exporter-jaeger==1.25.0
opentelemetry-exporter-prometheus==0.46b0
```

### 3.2 核心组件

**1. TracerProvider (追踪提供者)**:

```python
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource

# 创建Resource
resource = Resource.create({
    "service.name": "my-service",
    "service.version": "1.0.0",
    "deployment.environment": "production"
})

# 创建TracerProvider
provider = TracerProvider(resource=resource)

# 设置为全局Provider
from opentelemetry import trace
trace.set_tracer_provider(provider)

# 获取Tracer
tracer = trace.get_tracer(
    instrumenting_module_name="my-app",
    instrumenting_library_version="1.0.0"
)
```

**2. SpanProcessor (Span处理器)**:

```python
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    SimpleSpanProcessor,
    ConsoleSpanExporter
)

# SimpleSpanProcessor: 同步导出(开发/调试)
simple_processor = SimpleSpanProcessor(ConsoleSpanExporter())
provider.add_span_processor(simple_processor)

# BatchSpanProcessor: 批量导出(生产)
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

batch_processor = BatchSpanProcessor(
    OTLPSpanExporter(endpoint="localhost:4317"),
    max_queue_size=2048,        # 最大队列
    schedule_delay_millis=5000, # 批次延迟
    max_export_batch_size=512,  # 批次大小
)
provider.add_span_processor(batch_processor)
```

**3. Sampler (采样器)**:

```python
from opentelemetry.sdk.trace.sampling import (
    TraceIdRatioBased,      # 基于比例
    AlwaysOn,               # 全量采样
    AlwaysOff,              # 不采样
    ParentBased,            # 父级决策
)

# 10%采样率
sampler = TraceIdRatioBased(0.1)

# 父级决策采样器
parent_based_sampler = ParentBased(
    root=TraceIdRatioBased(0.1),  # 根Span 10%
    # 如果父Span被采样，则采样
    # 如果父Span未被采样，则不采样
)

provider = TracerProvider(
    resource=resource,
    sampler=parent_based_sampler
)
```

### 3.3 数据流

**Span生命周期数据流**:

```text
1. 创建Span
   tracer.start_span("operation") 
        ↓
   ┌─────────────────┐
   │   Span Created  │
   │  (CREATED状态)  │
   └────────┬────────┘
            │
2. 活跃状态
   span.set_attribute()
   span.add_event()
        ↓
   ┌─────────────────┐
   │   Span Active   │
   │  (ACTIVE状态)   │
   └────────┬────────┘
            │
3. 结束Span
   span.end()
        ↓
   ┌─────────────────┐
   │   Span Ended    │
   │  (ENDED状态)    │
   └────────┬────────┘
            │
4. 采样决策
   Sampler.should_sample()
        ↓
   ┌─────────────────┐
   │  Sampling Check │
   └────────┬────────┘
            │
     ┌──────┴──────┐
     │             │
   采样      不采样(丢弃)
     │
5. Processor处理
   SpanProcessor.on_end()
        ↓
   ┌─────────────────┐
   │  Batch Queue    │
   │  (等待批次)     │
   └────────┬────────┘
            │
6. 导出
   Exporter.export()
        ↓
   ┌─────────────────┐
   │  OTLP Export    │
   │ (gRPC/HTTP)     │
   └────────┬────────┘
            │
7. Backend存储
        ↓
   ┌─────────────────┐
   │   Jaeger/Tempo  │
   │   (追踪后端)    │
   └─────────────────┘
```

**Python代码示例**:

```python
import time
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def process_request(user_id: int):
    """完整的数据流示例"""
    
    # 1. 创建Span
    with tracer.start_as_current_span("process_request") as span:
        # 2. 设置属性
        span.set_attribute("user.id", user_id)
        span.set_attribute("operation.type", "user_processing")
        
        # 3. 添加事件
        span.add_event("Processing started", {
            "timestamp": time.time()
        })
        
        try:
            # 业务逻辑
            result = expensive_operation(user_id)
            
            # 4. 记录成功
            span.set_status(trace.Status(trace.StatusCode.OK))
            span.add_event("Processing completed")
            
        except Exception as e:
            # 5. 记录异常
            span.record_exception(e)
            span.set_status(
                trace.Status(
                    trace.StatusCode.ERROR,
                    str(e)
                )
            )
            raise
        
        # 6. Span自动结束 (with语句)
        # → Sampler决策
        # → Processor处理
        # → Exporter导出
        
        return result
```

---

## 4. 知识概念详解

### 4.1 Traces追踪

**核心概念**:

```python
"""
Trace (追踪): 分布式请求的完整路径

结构:
Trace
  ├── Root Span (根Span)
  │     ├── Child Span 1
  │     │     ├── Child Span 1.1
  │     │     └── Child Span 1.2
  │     └── Child Span 2
  │           └── Child Span 2.1
  └── ...

特点:
1. 树状结构: 父子关系
2. 因果关系: 先后顺序
3. 跨进程: 分布式追踪
"""

from opentelemetry import trace
from opentelemetry.trace import SpanKind

tracer = trace.get_tracer(__name__)

def handle_request():
    """HTTP请求处理"""
    # Root Span (SERVER类型)
    with tracer.start_as_current_span(
        "HTTP GET /api/users",
        kind=SpanKind.SERVER  # 服务端Span
    ) as server_span:
        
        server_span.set_attribute("http.method", "GET")
        server_span.set_attribute("http.route", "/api/users")
        
        # Child Span 1: 数据库查询
        with tracer.start_as_current_span(
            "db.query",
            kind=SpanKind.CLIENT  # 客户端Span
        ) as db_span:
            db_span.set_attribute("db.system", "postgresql")
            db_span.set_attribute("db.statement", "SELECT * FROM users")
            # 执行查询
            users = query_database()
        
        # Child Span 2: 缓存操作
        with tracer.start_as_current_span(
            "cache.set",
            kind=SpanKind.CLIENT
        ) as cache_span:
            cache_span.set_attribute("cache.system", "redis")
            # 缓存结果
            cache_users(users)
        
        return users
```

**Span类型 (SpanKind)**:

```python
from opentelemetry.trace import SpanKind

"""
SpanKind枚举:
1. INTERNAL: 内部操作 (默认)
2. SERVER: 服务端接收请求
3. CLIENT: 客户端发起请求
4. PRODUCER: 消息生产者
5. CONSUMER: 消息消费者
"""

# 示例: 完整的微服务调用链
def microservice_call():
    # Service A: SERVER (接收HTTP请求)
    with tracer.start_as_current_span("service_a", kind=SpanKind.SERVER):
        
        # Service A: CLIENT (调用Service B)
        with tracer.start_as_current_span("call_service_b", kind=SpanKind.CLIENT):
            response_b = call_service_b()
        
        # Service B: SERVER (接收HTTP请求)
        # (在Service B进程中创建)
        
        # Service A: PRODUCER (发送消息到队列)
        with tracer.start_as_current_span("publish_event", kind=SpanKind.PRODUCER):
            publish_to_queue(message)
        
        # Service C: CONSUMER (从队列消费)
        # (在Service C进程中创建)
```

### 4.2 Metrics指标

**核心概念**:

```python
"""
Metrics (指标): 系统的量化度量

类型:
1. Counter: 只增不减的计数器
2. UpDownCounter: 可增可减的计数器
3. Histogram: 值的分布统计
4. Gauge: 当前瞬时值
5. ObservableGauge: 异步观测值
6. ObservableCounter: 异步计数器
"""

from opentelemetry import metrics
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import (
    PeriodicExportingMetricReader,
    ConsoleMetricExporter
)

# 初始化
reader = PeriodicExportingMetricReader(
    ConsoleMetricExporter(),
    export_interval_millis=5000  # 5秒导出
)
provider = MeterProvider(metric_readers=[reader])
metrics.set_meter_provider(provider)

# 获取Meter
meter = metrics.get_meter(__name__)

# 1. Counter: 请求计数
request_counter = meter.create_counter(
    name="http.server.requests",
    description="Total HTTP requests",
    unit="1"
)

def handle_http_request(method: str, route: str):
    request_counter.add(1, {
        "http.method": method,
        "http.route": route
    })

# 2. Histogram: 请求延迟分布
request_duration = meter.create_histogram(
    name="http.server.duration",
    description="HTTP request duration",
    unit="ms"
)

import time
def timed_request():
    start = time.time()
    # 处理请求
    duration = (time.time() - start) * 1000  # 毫秒
    request_duration.record(duration, {
        "http.method": "GET"
    })

# 3. UpDownCounter: 活跃连接数
active_connections = meter.create_up_down_counter(
    name="http.server.active_connections",
    description="Number of active connections",
    unit="1"
)

def on_connection_open():
    active_connections.add(1)

def on_connection_close():
    active_connections.add(-1)

# 4. ObservableGauge: CPU使用率
import psutil

def get_cpu_usage():
    return psutil.cpu_percent()

cpu_gauge = meter.create_observable_gauge(
    name="system.cpu.usage",
    callbacks=[lambda options: [(get_cpu_usage(), {})]],
    description="CPU usage percentage",
    unit="%"
)
```

### 4.3 Logs日志

**核心概念**:

```python
"""
Logs (日志): 离散事件的详细记录

特点:
1. 结构化: 键值对 + 元数据
2. 关联Trace: 通过TraceID/SpanID关联
3. 多级别: DEBUG/INFO/WARN/ERROR
4. 高基数: 包含详细上下文
"""

from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import (
    OTLPLogExporter
)
import logging

# 初始化Logs
logger_provider = LoggerProvider()
set_logger_provider(logger_provider)

# 添加处理器
exporter = OTLPLogExporter(endpoint="localhost:4317")
logger_provider.add_log_record_processor(
    BatchLogRecordProcessor(exporter)
)

# 集成Python logging
handler = LoggingHandler(
    level=logging.INFO,
    logger_provider=logger_provider
)
logging.getLogger().addHandler(handler)
logging.getLogger().setLevel(logging.INFO)

# 使用 (自动关联Trace)
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def process_user(user_id: int):
    with tracer.start_as_current_span("process_user") as span:
        # 日志自动包含 trace_id 和 span_id
        logging.info(
            "Processing user",
            extra={
                "user.id": user_id,
                "user.type": "premium"
            }
        )
        
        try:
            result = do_something(user_id)
        except Exception as e:
            # 错误日志关联到Span
            logging.error(
                "User processing failed",
                exc_info=True,
                extra={"user.id": user_id}
            )
            span.record_exception(e)
            raise
```

### 4.4 Profiles性能分析

**核心概念 (OTLP v1.3.0新增)**:

```python
"""
Profiles (性能分析): 连续性能剖析

类型:
1. CPU Profile: CPU使用情况
2. Memory Profile: 内存分配
3. Goroutine Profile: 协程(线程)状态
4. Block Profile: 阻塞情况

Python支持:
- cProfile集成
- py-spy集成
- memory_profiler集成
"""

# 示例: CPU Profiling
import cProfile
import pstats
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def profile_function():
    """带性能分析的函数"""
    with tracer.start_as_current_span("profiled_operation") as span:
        profiler = cProfile.Profile()
        profiler.enable()
        
        # 执行业务逻辑
        expensive_computation()
        
        profiler.disable()
        
        # 分析结果
        stats = pstats.Stats(profiler)
        stats.sort_stats('cumulative')
        
        # 记录到Span
        span.add_event("profile_complete", {
            "profile.cpu.total_time": stats.total_tt,
            "profile.cpu.n_calls": stats.total_calls
        })
        
        # TODO: OTLP Profiles导出 (实验性)
        # 未来版本将支持直接导出Profile数据
```

---

## 5. 属性与关系模型

### 5.1 Resource资源

**定义**:

```python
"""
Resource: 标识产生遥测数据的实体

层次:
服务 (Service)
  ├── 实例 (Instance)
  │     ├── 进程 (Process)
  │     └── 容器 (Container)
  └── 部署环境 (Deployment)
        ├── 主机 (Host)
        └── 云平台 (Cloud)
"""

from opentelemetry.sdk.resources import Resource

# 1. 手动创建Resource
resource = Resource.create({
    # 服务标识
    "service.name": "user-service",
    "service.version": "1.0.0",
    "service.namespace": "production",
    "service.instance.id": "instance-1",
    
    # 部署环境
    "deployment.environment": "production",
    
    # 主机信息
    "host.name": "ip-10-0-1-42",
    "host.type": "t3.medium",
    
    # 容器信息
    "container.name": "user-service-pod-1",
    "container.id": "abc123",
    
    # Kubernetes
    "k8s.cluster.name": "prod-cluster",
    "k8s.namespace.name": "default",
    "k8s.pod.name": "user-service-6f4b7c8d9-abc12",
})

# 2. 自动检测Resource
from opentelemetry.sdk.resources import (
    Resource,
    ProcessResourceDetector,
    OsResourceDetector,
    SERVICE_NAME,
    SERVICE_VERSION
)

resource = Resource.create({
    SERVICE_NAME: "my-service",
    SERVICE_VERSION: "1.0.0"
}).merge(
    ProcessResourceDetector().detect()  # 进程信息
).merge(
    OsResourceDetector().detect()       # 操作系统信息
)

# 3. 云平台自动检测
from opentelemetry.sdk.resources import (
    AwsEc2ResourceDetector,      # AWS EC2
    AwsEksResourceDetector,      # AWS EKS
    GcpResourceDetector,         # GCP
    AzureVmResourceDetector,     # Azure VM
)

cloud_resource = AwsEc2ResourceDetector().detect()
# 自动检测: cloud.provider, cloud.region, host.id等
```

**Semantic Conventions (语义约定)**:

```python
# 常用Resource属性
RESOURCE_ATTRIBUTES = {
    # 服务 (必需)
    "service.name": str,           # 服务名称
    "service.version": str,        # 服务版本
    "service.namespace": str,      # 命名空间
    "service.instance.id": str,    # 实例ID
    
    # 部署
    "deployment.environment": str, # dev/staging/production
    
    # 进程
    "process.pid": int,            # 进程ID
    "process.executable.name": str,# 可执行文件名
    "process.command": str,        # 命令行
    "process.runtime.name": str,   # python
    "process.runtime.version": str,# 3.11.0
    
    # 主机
    "host.name": str,              # 主机名
    "host.id": str,                # 主机ID
    "host.type": str,              # 主机类型
    "host.arch": str,              # x86_64/arm64
    
    # 操作系统
    "os.type": str,                # linux/windows/darwin
    "os.description": str,         # Ubuntu 22.04
    "os.version": str,             # 22.04
    
    # 容器
    "container.name": str,         # 容器名
    "container.id": str,           # 容器ID
    "container.image.name": str,   # 镜像名
    "container.image.tag": str,    # 镜像标签
    
    # Kubernetes
    "k8s.cluster.name": str,       # 集群名
    "k8s.namespace.name": str,     # 命名空间
    "k8s.pod.name": str,           # Pod名
    "k8s.deployment.name": str,    # Deployment名
    "k8s.node.name": str,          # Node名
    
    # 云平台 (AWS)
    "cloud.provider": str,         # aws/gcp/azure
    "cloud.account.id": str,       # 账号ID
    "cloud.region": str,           # us-east-1
    "cloud.availability_zone": str,# us-east-1a
    "cloud.platform": str,         # aws_ec2/aws_eks
}
```

### 5.2 Attributes属性

**类型系统**:

```python
"""
Attribute Value Types:
1. string: 字符串
2. boolean: 布尔值
3. int: 整数 (64位)
4. double: 浮点数
5. array: 同质数组 (string[]/int[]/double[]/boolean[])
"""

from typing import Union, List
from opentelemetry.trace import Span

# 类型定义
AttributeValue = Union[
    str,
    bool,
    int,
    float,
    List[str],
    List[bool],
    List[int],
    List[float]
]

Attributes = Dict[str, AttributeValue]

# 设置属性
span: Span
span.set_attribute("string_attr", "value")         # string
span.set_attribute("bool_attr", True)              # boolean
span.set_attribute("int_attr", 42)                 # int
span.set_attribute("float_attr", 3.14)             # double
span.set_attribute("array_attr", ["a", "b", "c"])  # string[]

# ❌ 错误: 不支持的类型
# span.set_attribute("dict_attr", {"key": "value"})  # 字典不支持
# span.set_attribute("mixed_array", [1, "a"])        # 混合数组不支持
# span.set_attribute("nested_array", [[1, 2]])       # 嵌套数组不支持
```

**命名规范**:

```python
"""
属性命名规范:
1. 小写字母 + 下划线: http_method ✅
2. 命名空间前缀: http.method ✅
3. 避免驼峰: httpMethod ❌
4. 避免全大写: HTTP_METHOD ❌

命名空间:
- http.*: HTTP相关
- db.*: 数据库相关
- messaging.*: 消息队列相关
- rpc.*: RPC相关
- net.*: 网络相关
"""

# ✅ 推荐
span.set_attribute("http.method", "GET")
span.set_attribute("http.status_code", 200)
span.set_attribute("db.system", "postgresql")
span.set_attribute("db.statement", "SELECT * FROM users")

# ❌ 不推荐
span.set_attribute("httpMethod", "GET")        # 驼峰
span.set_attribute("HTTP_METHOD", "GET")       # 全大写
span.set_attribute("method", "GET")            # 缺少命名空间
```

**基数控制**:

```python
"""
基数 (Cardinality): 属性的唯一值数量

问题:
- 高基数属性 → 指标爆炸 → 存储成本↑
- 例如: user_id (百万级) → 不适合作为Metric标签

解决:
1. Traces: 可以高基数 (只有采样的trace)
2. Metrics: 必须低基数 (所有数据)
3. Logs: 可以高基数
"""

# ✅ Traces: 高基数OK
with tracer.start_as_current_span("user_action") as span:
    span.set_attribute("user.id", "user-123456")  # 百万级唯一值
    span.set_attribute("session.id", "session-abc")

# ✅ Metrics: 低基数
request_counter.add(1, {
    "http.method": "GET",      # 枚举值: GET/POST/PUT/DELETE
    "http.status_code": 200,   # 有限值: 100-599
    "service.name": "api",     # 有限值: 几十个服务
})

# ❌ Metrics: 高基数 (错误!)
request_counter.add(1, {
    "user.id": "user-123456",  # 百万级 → 指标爆炸!
    "request.id": "req-abc",   # 无限增长 → 存储爆炸!
})

# 💡 解决方案: 使用Exemplars链接
from opentelemetry.sdk.metrics import Exemplar

# Metric保持低基数
request_counter.add(1, {"http.method": "GET"})

# 高基数信息放在Trace
with tracer.start_as_current_span("request") as span:
    span.set_attribute("user.id", "user-123456")
    span.set_attribute("request.id", "req-abc")
    # Metric的Exemplar指向这个Span
```

### 5.3 Context上下文

**定义**:

```python
"""
Context (上下文): 跨边界传播追踪信息

类型:
1. TraceContext: W3C Trace Context标准
2. Baggage: 用户自定义键值对

传播方式:
- HTTP Headers
- gRPC Metadata
- 消息队列Headers
- 进程内传递
"""

# W3C Trace Context
"""
HTTP Headers:
traceparent: 00-{trace_id}-{span_id}-{flags}
tracestate: vendor1=value1,vendor2=value2

示例:
traceparent: 00-5B8EFFF798038103D269B633813FC60C-EEE19B7EC3C1B174-01
             ││  └─ trace_id (32字符)          └─ span_id (16字符)  └─ flags
             │└─ version (00)
             └─ format
"""

from opentelemetry import trace, baggage
from opentelemetry.propagate import inject, extract

# 1. 提取上下文 (服务端)
carrier = {
    "traceparent": "00-5B8EFFF798038103D269B633813FC60C-EEE19B7EC3C1B174-01"
}
ctx = extract(carrier)

# 使用提取的上下文
with tracer.start_as_current_span("handle_request", context=ctx) as span:
    # 这个Span会继承trace_id
    pass

# 2. 注入上下文 (客户端)
carrier = {}
inject(carrier)  # 自动注入当前上下文

# 发送HTTP请求
import requests
requests.get("http://api/endpoint", headers=carrier)

# 3. Baggage传播
from opentelemetry.baggage import set_baggage, get_baggage

# 设置Baggage
ctx = set_baggage("user.id", "user-123", context=ctx)
ctx = set_baggage("tenant.id", "tenant-456", context=ctx)

# 传播Baggage
carrier = {}
inject(carrier)  # 同时注入TraceContext和Baggage

# 获取Baggage
user_id = get_baggage("user.id")  # "user-123"
```

**Propagator配置**:

```python
from opentelemetry.propagate import set_global_textmap
from opentelemetry.propagators.composite import CompositePropagator
from opentelemetry.propagators.b3 import B3MultiFormat
from opentelemetry.propagators.jaeger import JaegerPropagator
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator
)
from opentelemetry.baggage.propagation import W3CBaggagePropagator

# 默认: W3C Trace Context + Baggage
set_global_textmap(
    CompositePropagator([
        TraceContextTextMapPropagator(),  # traceparent/tracestate
        W3CBaggagePropagator()            # baggage
    ])
)

# 多格式支持 (兼容遗留系统)
set_global_textmap(
    CompositePropagator([
        TraceContextTextMapPropagator(),  # W3C标准
        B3MultiFormat(),                  # Zipkin B3
        JaegerPropagator(),               # Jaeger
        W3CBaggagePropagator()
    ])
)
```

---

## 6. Python实现特点

### 6.1 语言特性

**Python与OpenTelemetry**:

```python
"""
Python语言特性对OpenTelemetry的影响:

1. GIL (全局解释器锁)
   - 影响: 多线程性能受限
   - 解决: BatchSpanProcessor使用异步导出

2. 动态类型
   - 优势: 灵活的属性设置
   - 劣势: 运行时类型错误

3. 上下文管理器
   - with语句: 自动Span生命周期管理
   - 简洁: 无需手动调用end()

4. 装饰器
   - 简化: 函数级追踪
   - 声明式: @trace装饰器

5. 异步编程
   - asyncio支持: 完整的协程追踪
   - async/await: 上下文自动传播
"""

# 1. with语句 (推荐)
with tracer.start_as_current_span("operation"):
    # Span自动开始和结束
    do_work()

# 2. 手动管理 (不推荐)
span = tracer.start_span("operation")
try:
    do_work()
finally:
    span.end()  # 必须手动调用

# 3. 装饰器
from opentelemetry.trace import get_tracer

tracer = get_tracer(__name__)

def trace_function(name: str):
    """函数追踪装饰器"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            with tracer.start_as_current_span(name):
                return func(*args, **kwargs)
        return wrapper
    return decorator

@trace_function("process_user")
def process_user(user_id: int):
    # 自动创建Span
    pass

# 4. 异步支持
import asyncio

@trace_function("async_operation")
async def async_operation():
    await asyncio.sleep(0.1)
    # Context自动在await边界传播
    
    async with tracer.start_as_current_span("sub_operation"):
        await another_async_operation()
```

### 6.2 包结构

**核心包**:

```text
opentelemetry-python/
├── opentelemetry-api/                # API规范
│   ├── opentelemetry/
│   │   ├── trace/                    # Trace API
│   │   │   ├── __init__.py
│   │   │   ├── span.py
│   │   │   ├── tracer.py
│   │   │   └── ...
│   │   ├── metrics/                  # Metrics API
│   │   ├── _logs/                    # Logs API
│   │   ├── context/                  # Context API
│   │   ├── propagate/                # Propagators
│   │   └── baggage/                  # Baggage API
│
├── opentelemetry-sdk/                # SDK实现
│   ├── opentelemetry/sdk/
│   │   ├── trace/                    # Trace SDK
│   │   │   ├── __init__.py
│   │   │   ├── _span.py
│   │   │   ├── sampling.py
│   │   │   ├── export/
│   │   │   │   ├── __init__.py
│   │   │   │   └── in_memory_span_exporter.py
│   │   │   └── ...
│   │   ├── metrics/                  # Metrics SDK
│   │   ├── _logs/                    # Logs SDK
│   │   └── resources/                # Resource Detection
│
├── opentelemetry-exporter-otlp/      # OTLP导出器
│   ├── opentelemetry/exporter/otlp/
│   │   ├── proto/
│   │   │   ├── grpc/                 # gRPC导出器
│   │   │   └── http/                 # HTTP导出器
│
└── opentelemetry-instrumentation/    # 自动插桩
    ├── opentelemetry-instrumentation-requests/
    ├── opentelemetry-instrumentation-fastapi/
    ├── opentelemetry-instrumentation-django/
    └── ...
```

**导入约定**:

```python
# ✅ 推荐: 从API导入
from opentelemetry import trace
from opentelemetry import metrics
from opentelemetry import baggage

# ✅ SDK配置导入
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import (
    OTLPSpanExporter
)

# ❌ 避免: 直接从内部模块导入
# from opentelemetry.sdk.trace._span import Span  # 私有模块
```

### 6.3 版本兼容性

**Python版本**:

```python
"""
Python版本支持矩阵:

┌─────────┬──────────┬──────────┬──────────┬──────────┐
│ Python  │ OTel SDK │  状态    │  推荐度  │   说明   │
├─────────┼──────────┼──────────┼──────────┼──────────┤
│ 3.12    │  ✅      │  Stable  │  ⭐⭐⭐⭐⭐ │ 最新     │
│ 3.11    │  ✅      │  Stable  │  ⭐⭐⭐⭐⭐ │ 推荐     │
│ 3.10    │  ✅      │  Stable  │  ⭐⭐⭐⭐  │ LTS      │
│ 3.9     │  ✅      │  Stable  │  ⭐⭐⭐   │ 稳定     │
│ 3.8     │  ✅      │  Stable  │  ⭐⭐    │ 最低版本  │
│ 3.7     │  ⚠️      │  EOL     │  ❌      │ 不推荐   │
└─────────┴──────────┴──────────┴──────────┴──────────┘

特性差异:
- Python 3.8+: 必需 (typing.Protocol)
- Python 3.9+: dict[str, str] 语法
- Python 3.10+: match-case语句
- Python 3.11+: 性能提升 (faster CPython)
- Python 3.12+: 更好的性能和错误消息
"""

import sys

# 版本检查
if sys.version_info < (3, 8):
    raise RuntimeError("OpenTelemetry requires Python 3.8+")

# 条件导入 (Python 3.9+特性)
if sys.version_info >= (3, 9):
    from typing import Annotated  # 3.9+
else:
    from typing_extensions import Annotated

# 类型注解兼容
if sys.version_info >= (3, 10):
    Attributes = dict[str, str | int | float]  # 3.10+ 语法
else:
    from typing import Dict, Union
    Attributes = Dict[str, Union[str, int, float]]  # 旧语法
```

**包版本兼容**:

```python
"""
OpenTelemetry包版本兼容性:

规则:
1. API版本独立于SDK版本
2. 向后兼容: 新SDK支持旧API
3. 语义化版本: MAJOR.MINOR.PATCH

当前 (2025年10月):
- opentelemetry-api: 1.25.0
- opentelemetry-sdk: 1.25.0
- opentelemetry-exporter-otlp: 1.25.0
- instrumentation包: 0.46b0 (beta)

兼容性矩阵:
API 1.x.x <─┬─> SDK 1.x.x  ✅ 兼容
            └─> SDK 1.(x-1).x  ✅ 兼容
            └─> SDK 1.(x-2).x  ⚠️ 功能受限
            └─> SDK 2.x.x  ❌ 不兼容 (未来)
"""

# requirements.txt 推荐写法
"""
# 固定Major和Minor版本,允许Patch更新
opentelemetry-api~=1.25.0
opentelemetry-sdk~=1.25.0
opentelemetry-exporter-otlp~=1.25.0

# 或: 范围版本
opentelemetry-api>=1.25.0,<2.0.0
opentelemetry-sdk>=1.25.0,<2.0.0

# 避免: 固定Patch版本 (除非有特殊需求)
# opentelemetry-api==1.25.0  # 太严格
"""

# 运行时版本检查
from opentelemetry import __version__ as otel_version
print(f"OpenTelemetry version: {otel_version}")

# 检查最低版本
from packaging import version
if version.parse(otel_version) < version.parse("1.20.0"):
    raise RuntimeError("Requires OpenTelemetry 1.20.0+")
```

---

## 小结

本文建立了Python OpenTelemetry的完整知识体系:

**核心概念**:

- ✅ OpenTelemetry三大支柱 (Traces/Metrics/Logs)
- ✅ OTLP协议 (gRPC/HTTP + Protobuf/JSON)
- ✅ 实体关系模型 (Resource/Signal/Attributes/Context)

**架构设计**:

- ✅ Python SDK架构 (API/SDK/Exporter分层)
- ✅ 核心组件 (Provider/Processor/Exporter)
- ✅ 数据流 (从创建到导出完整流程)

**Python特性**:

- ✅ 语言特性 (with/decorator/async)
- ✅ 包结构 (导入约定)
- ✅ 版本兼容性 (3.8-3.12)

**下一步**:
→ [02_Python_OpenTelemetry_SDK完整指南](./02_Python_OpenTelemetry_SDK完整指南.md) - 深入SDK使用

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **维护者**: Python OTel文档团队
- **最后更新**: 2025年10月10日
