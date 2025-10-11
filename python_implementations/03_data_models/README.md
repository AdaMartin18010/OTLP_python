# 数据模型 (Data Models) - Python实现

> **对应文档**: `标准深度梳理_2025_10/03_数据模型/`  
> **状态**: ✅ 核心实现完成  
> **难度**: ⭐⭐⭐⭐ (高级)

---

## 📋 概述

本目录提供OpenTelemetry三大信号(Signals)的完整数据模型实现:

- ✅ **Traces**: 分布式追踪
- ✅ **Metrics**: 指标监控
- ✅ **Logs**: 日志记录

---

## 🎯 OpenTelemetry三大信号

### 1. Traces (追踪)

**用途**: 追踪请求在分布式系统中的完整路径

**核心概念**:

- **Span**: 单个操作的记录
- **Trace**: 一系列相关Span的集合
- **Context**: 在服务间传播的上下文信息

**示例**:

```python
with tracer.start_as_current_span("my-operation") as span:
    span.set_attribute("user.id", "123")
    span.add_event("processing_started")
    # 你的业务逻辑
    span.add_event("processing_completed")
```

### 2. Metrics (指标)

**用途**: 聚合的数值数据,用于监控系统性能

**核心概念**:

- **Counter**: 只增不减的计数器
- **UpDownCounter**: 可增可减的计数器
- **Histogram**: 值的分布
- **Gauge**: 当前值的快照

**示例**:

```python
# Counter: 请求总数
request_counter.add(1, {"endpoint": "/api/users"})

# Histogram: 请求延迟
request_duration.record(45.2, {"endpoint": "/api/users"})

# UpDownCounter: 活跃连接数
active_connections.add(1)  # 新连接
active_connections.add(-1)  # 连接关闭
```

### 3. Logs (日志)

**用途**: 记录离散事件,与Traces关联

**核心概念**:

- **LogRecord**: 单条日志记录
- **Structured Logging**: 结构化日志
- **Trace Correlation**: 日志与追踪关联

**示例**:

```python
logger.info("User logged in",
    extra={
        "user.id": "123",
        "login.method": "oauth"
    }
)
```

---

## 📂 目录结构

```text
03_data_models/
├── README.md                          # 本文件
├── traces/                            # Traces数据模型
│   ├── span_builder.py                # Span构建器
│   ├── w3c_propagator_example.py      # W3C Trace Context传播
│   └── trace_state_example.py         # TraceState示例 (规划中)
├── metrics/                           # Metrics数据模型
│   ├── metrics_example.py             # 完整Metrics示例
│   ├── counter_example.py             # Counter详解 (规划中)
│   └── histogram_example.py           # Histogram详解 (规划中)
└── logs/                              # Logs数据模型
    ├── structured_logging_example.py  # 结构化日志
    └── log_correlation_example.py     # 日志关联 (规划中)
```

---

## 🚀 快速开始

### 1. Traces示例

```bash
# Span构建器
python traces/span_builder.py

# W3C Trace Context传播
python traces/w3c_propagator_example.py
```

### 2. Metrics示例

```bash
# 完整Metrics示例
python metrics/metrics_example.py
```

### 3. Logs示例

```bash
# 结构化日志
python logs/structured_logging_example.py
```

---

## 📖 核心实现

### 1. Span构建器

**文件**: `traces/span_builder.py`

**特性**:

- ✅ 流畅的API设计
- ✅ 预配置的常见场景 (HTTP, DB, Messaging, RPC)
- ✅ 自动应用语义约定
- ✅ 简化的错误处理

**使用示例**:

```python
from traces.span_builder import SpanBuilder

# 创建HTTP客户端Span
with SpanBuilder("fetch-user", tracer) \
    .with_http_client("GET", "https://api.example.com/users/123") \
    .with_attribute("user.id", "123") \
    .start() as span:
    # HTTP请求代码
    span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, 200)

# 创建数据库Span
with SpanBuilder("query-users", tracer) \
    .with_database(
        system="postgresql",
        name="mydb",
        statement="SELECT * FROM users",
        operation="SELECT"
    ) \
    .start() as span:
    # 数据库查询代码
    pass
```

**便捷函数**:

```python
from traces.span_builder import (
    create_http_client_span,
    create_database_span,
    create_messaging_producer_span
)

# 快速创建HTTP Span
with create_http_client_span(tracer, "GET", "https://api.example.com"):
    # 你的代码
    pass
```

### 2. W3C Trace Context传播

**文件**: `traces/w3c_propagator_example.py`

**特性**:

- ✅ W3C标准的traceparent格式
- ✅ 自动注入和提取
- ✅ Baggage传播
- ✅ 服务间上下文传递

**核心概念**:

```text
traceparent格式:
00-{trace-id}-{parent-id}-{flags}
└─ 版本(固定00)
   └─ Trace ID (128 bits, 32位十六进制)
      └─ Parent Span ID (64 bits, 16位十六进制)
         └─ Flags (8 bits, 01=sampled)

示例:
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

**使用示例**:

```python
from opentelemetry.propagate import get_global_textmap

# 服务A: 注入上下文到HTTP headers
headers = {}
propagator = get_global_textmap()
propagator.inject(headers)
# headers现在包含: {"traceparent": "00-..."}

# 发送HTTP请求时包含headers
response = requests.get(url, headers=headers)

# 服务B: 从headers提取上下文
context = propagator.extract(headers)
with tracer.start_as_current_span("operation", context=context):
    # 这个Span将是服务A中Span的子Span
    pass
```

**Baggage传播**:

```python
from opentelemetry import baggage

# 设置baggage
ctx = baggage.set_baggage("user.id", "user-123")
ctx = baggage.set_baggage("tenant.id", "tenant-456", context=ctx)

# 注入到carrier
carrier = {}
propagator.inject(carrier, context=ctx)

# 在另一个服务中提取
context = propagator.extract(carrier)
user_id = baggage.get_baggage("user.id", context=context)
```

### 3. Metrics完整实现

**文件**: `metrics/metrics_example.py`

**涵盖所有Metrics类型**:

#### Counter (只增计数器)

```python
request_counter = meter.create_counter(
    name="http.requests.total",
    description="Total number of HTTP requests",
    unit="1"
)

request_counter.add(1, {
    "method": "GET",
    "endpoint": "/api/users"
})
```

**使用场景**:

- HTTP请求总数
- 错误总数
- 完成的任务数

#### UpDownCounter (可增可减计数器)

```python
active_connections = meter.create_up_down_counter(
    name="http.active_connections",
    description="Current number of active connections",
    unit="connections"
)

active_connections.add(1)   # 新连接
active_connections.add(-1)  # 连接关闭
```

**使用场景**:

- 当前连接数
- 队列大小
- 正在处理的请求数

#### Histogram (值的分布)

```python
request_duration = meter.create_histogram(
    name="http.request.duration",
    description="HTTP request duration",
    unit="ms"
)

request_duration.record(45.2, {
    "method": "GET",
    "endpoint": "/api/users"
})
```

**使用场景**:

- 请求延迟
- 响应大小
- 数据库查询时间

#### ObservableGauge (异步观察的当前值)

```python
def get_cpu_usage(options):
    return [Observation(get_current_cpu_usage())]

cpu_gauge = meter.create_observable_gauge(
    name="system.cpu.usage",
    callbacks=[get_cpu_usage],
    description="CPU usage percentage",
    unit="%"
)
```

**使用场景**:

- CPU使用率
- 内存使用量
- 磁盘空间

### 4. 结构化日志与Traces关联

**文件**: `logs/structured_logging_example.py`

**特性**:

- ✅ 自动关联trace_id和span_id
- ✅ 结构化日志格式
- ✅ 自定义formatter
- ✅ 业务事件记录

**日志格式**:

```json
{
  "timestamp": "2025-10-10T10:30:45.123Z",
  "level": "INFO",
  "message": "Order processed successfully",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "order_id": "order-123",
  "user_id": "user-456",
  "amount": 299.99
}
```

**使用示例**:

```python
from logs.structured_logging_example import StructuredLogger

logger = StructuredLogger("my-service")

with tracer.start_as_current_span("process-order"):
    logger.info("Order processing started",
        order_id="order-123",
        user_id="user-456",
        items_count=3
    )
    
    # 处理订单...
    
    logger.info("Order processed successfully",
        order_id="order-123",
        duration_ms=245
    )
```

---

## 🎯 最佳实践

### 1. Traces最佳实践

#### DO ✅

```python
# 使用语义约定
from opentelemetry.semconv.trace import SpanAttributes

span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
span.set_attribute(SpanAttributes.HTTP_URL, url)

# 记录重要事件
span.add_event("cache_hit", {"key": cache_key})

# 正确处理异常
try:
    result = process()
except Exception as e:
    span.record_exception(e)
    span.set_status(Status(StatusCode.ERROR, str(e)))
    raise
```

#### DON'T ❌

```python
# 不要使用非标准属性名
span.set_attribute("httpMethod", "GET")  # 错误

# 不要记录敏感数据
span.set_attribute("password", "secret")  # 危险

# 不要创建过多Span
for item in huge_list:  # 如果huge_list很大,会创建太多Span
    with tracer.start_as_current_span(f"process-{item}"):
        pass
```

### 2. Metrics最佳实践

#### 2.1 DO ✅

```python
# 使用合适的Metrics类型
request_counter.add(1)  # Counter用于计数
active_users.add(1)     # UpDownCounter用于可增可减
latency.record(45.2)    # Histogram用于分布

# 添加有意义的attributes
request_counter.add(1, {
    "method": "GET",
    "endpoint": "/api/users",
    "status": "200"
})

# 使用标准单位
duration.record(45.2)  # 使用ms而不是s
size.record(1024)      # 使用bytes
```

#### 2.2 DON'T ❌

```python
# 不要使用Counter记录可减少的值
connection_count.add(-1)  # 错误!应该用UpDownCounter

# 不要添加高基数attributes
request_counter.add(1, {
    "user_id": user_id  # 错误!user_id基数太高
})

# 不要频繁记录Histogram
for i in range(1000000):
    latency.record(i)  # 性能问题
```

### 3. Logs最佳实践

#### 3.1 DO ✅

```python
# 使用结构化日志
logger.info("Order created", 
    order_id="order-123",
    user_id="user-456",
    amount=299.99
)

# 关联trace context
# (使用我们的StructuredLogger自动完成)

# 记录业务事件
logger.info("Payment succeeded",
    event_type="payment_succeeded",
    payment_id="pay-789"
)
```

#### 3.2 DON'T ❌

```python
# 不要使用字符串拼接
logger.info(f"Order {order_id} created by {user_id}")  # 难以解析

# 不要记录敏感数据
logger.info("Login", password=password)  # 危险

# 不要过度记录
for item in items:
    logger.debug(f"Processing {item}")  # 太多日志
```

---

## 📊 数据模型对比

| 特性 | Traces | Metrics | Logs |
|------|--------|---------|------|
| **数据类型** | 事件序列 | 聚合数值 | 离散事件 |
| **时间粒度** | 微秒 | 秒/分钟 | 任意 |
| **存储成本** | 高 | 低 | 中 |
| **查询性能** | 慢 | 快 | 中 |
| **采样** | 必须 | 可选 | 可选 |
| **典型用途** | 调试、性能分析 | 监控、告警 | 审计、调试 |

---

## 🔗 相关资源

### 官方文档

- [OpenTelemetry Data Model](https://opentelemetry.io/docs/concepts/data-collection/)
- [Traces API](https://opentelemetry.io/docs/concepts/signals/traces/)
- [Metrics API](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [Logs API](https://opentelemetry.io/docs/concepts/signals/logs/)

### 本项目

- [Span构建器](./traces/span_builder.py)
- [W3C传播](./traces/w3c_propagator_example.py)
- [Metrics示例](./metrics/metrics_example.py)
- [结构化日志](./logs/structured_logging_example.py)
- [微服务实战](../06_use_cases/01_microservices_ecommerce/)

---

**最后更新**: 2025年10月10日  
**作者**: OTLP Python实现团队  
**状态**: ✅ 核心实现完成
