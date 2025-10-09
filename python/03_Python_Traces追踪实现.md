# Python Traces 追踪实现完整指南

> **目标**: 掌握Traces完整实现、Span操作、Context传播  
> **难度**: ⭐⭐ 中级  
> **最后更新**: 2025年10月10日

## 核心概念

### Trace结构

```python
"""
Trace (追踪): 完整的分布式请求路径

结构:
Trace (trace_id: 128位)
  └── Root Span
       ├── Child Span 1
       │    └── Grandchild Span
       └── Child Span 2

特点:
- 树状结构 (DAG)
- 父子关系 (parent_span_id)
- 时间顺序 (start_time, end_time)
- 跨进程传播 (W3C Trace Context)
"""
```

## Span操作

### 创建和使用Span

```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__, "1.0.0")

# 方法1: with语句 (推荐)
with tracer.start_as_current_span("operation") as span:
    span.set_attribute("user.id", "user-123")
    span.add_event("Processing started")
    # 业务逻辑
    result = do_work()
    span.set_status(trace.Status(trace.StatusCode.OK))

# 方法2: 手动管理
span = tracer.start_span("operation")
try:
    # 设置为当前Span
    ctx = trace.set_span_in_context(span)
    token = context.attach(ctx)
    
    result = do_work()
    span.set_status(trace.Status(trace.StatusCode.OK))
finally:
    context.detach(token)
    span.end()
```

### Span属性

```python
from opentelemetry.trace import SpanKind

with tracer.start_as_current_span(
    name="HTTP GET /api/users",
    kind=SpanKind.SERVER,  # SERVER/CLIENT/INTERNAL/PRODUCER/CONSUMER
    attributes={
        "http.method": "GET",
        "http.route": "/api/users",
        "http.scheme": "https"
    }
) as span:
    # 运行时添加属性
    span.set_attribute("http.status_code", 200)
    span.set_attribute("http.response_content_length", 1024)
    
    # 数组属性
    span.set_attribute("http.request.header.accept", ["application/json"])
```

### Span事件

```python
import time

with tracer.start_as_current_span("process_order") as span:
    # 添加事件
    span.add_event("Order validation started")
    
    validate_order(order)
    
    span.add_event("Order validated", {
        "order.id": order.id,
        "validation.duration_ms": 50
    })
    
    # 异常事件
    try:
        process_payment(order)
    except Exception as e:
        span.record_exception(e)  # 自动添加exception事件
        span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
        raise
```

### Span链接

```python
from opentelemetry.trace import Link

# 场景: 批处理任务处理多个请求
def process_batch(request_trace_contexts):
    # 创建链接到所有输入请求
    links = [
        Link(context=ctx) for ctx in request_trace_contexts
    ]
    
    with tracer.start_as_current_span("batch_process", links=links) as span:
        # 处理所有请求
        for ctx in request_trace_contexts:
            process_single_request(ctx)
```

## Context传播

### 分布式追踪时序图

**HTTP请求的完整追踪流程**:

```mermaid
sequenceDiagram
    participant Client as 客户端应用
    participant ClientSDK as Client SDK
    participant HTTP as HTTP请求
    participant ServerSDK as Server SDK
    participant Server as 服务端应用
    participant Backend as 追踪后端
    
    Client->>ClientSDK: 创建Client Span
    ClientSDK->>ClientSDK: 生成trace_id/span_id
    ClientSDK->>HTTP: 注入 traceparent header
    Note over HTTP: traceparent: 00-{trace_id}-{span_id}-01
    
    HTTP->>ServerSDK: 提取 traceparent
    ServerSDK->>ServerSDK: 解析 trace_id/parent_span_id
    ServerSDK->>Server: 创建Server Span
    Note over Server: parent_id = Client's span_id
    
    Server->>Server: 处理请求
    Server->>ServerSDK: Span.end()
    ServerSDK->>Backend: 导出Server Span
    
    Server->>HTTP: 返回响应
    HTTP->>ClientSDK: 收到响应
    ClientSDK->>ClientSDK: Span.end()
    ClientSDK->>Backend: 导出Client Span
    
    Note over Backend: Trace树形结构<br/>Root: Client Span<br/>Child: Server Span
```

### HTTP传播

```python
from opentelemetry.propagate import inject, extract
import requests

# 客户端: 注入
def make_http_call(url: str):
    with tracer.start_as_current_span("http_request") as span:
        headers = {}
        inject(headers)  # 注入traceparent, tracestate, baggage
        
        response = requests.get(url, headers=headers)
        return response

# 服务端: 提取
from flask import Flask, request

app = Flask(__name__)

@app.route("/api/endpoint")
def handle_request():
    # 提取Context
    ctx = extract(request.headers)
    
    # 使用提取的Context创建Span
    with tracer.start_as_current_span("handle_request", context=ctx):
        return process_request()
```

### gRPC传播

```python
from opentelemetry.instrumentation.grpc import (
    GrpcInstrumentorClient,
    GrpcInstrumentorServer
)

# 自动插桩gRPC (推荐)
GrpcInstrumentorClient().instrument()
GrpcInstrumentorServer().instrument()

# 或手动传播
def grpc_call():
    with tracer.start_as_current_span("grpc_call") as span:
        metadata = []
        inject(dict, metadata)  # 注入到gRPC metadata
        
        channel = grpc.insecure_channel('localhost:50051')
        stub = MyServiceStub(channel)
        response = stub.MyMethod(request, metadata=metadata)
```

### 异步Context传播

```python
import asyncio
from opentelemetry import trace, context

tracer = trace.get_tracer(__name__)

async def async_operation():
    # Context自动传播到async/await边界
    with tracer.start_as_current_span("async_parent"):
        await async_child()

async def async_child():
    # 自动继承父Span的Context
    with tracer.start_as_current_span("async_child"):
        await asyncio.sleep(0.1)
        
# asyncio.gather传播
async def parallel_operations():
    with tracer.start_as_current_span("parallel"):
        # Context自动传播到所有task
        results = await asyncio.gather(
            async_operation_1(),
            async_operation_2(),
            async_operation_3()
        )
```

## SpanKind使用

### SERVER Span

```python
# HTTP服务端
with tracer.start_as_current_span("HTTP GET /users", kind=SpanKind.SERVER) as span:
    span.set_attribute("http.method", "GET")
    span.set_attribute("http.route", "/users")
    span.set_attribute("http.target", "/users?page=1")
    span.set_attribute("http.host", "api.example.com")
    span.set_attribute("http.scheme", "https")
    span.set_attribute("net.peer.ip", "192.168.1.100")
    
    result = handle_http_request()
    
    span.set_attribute("http.status_code", 200)
```

### CLIENT Span

```python
# HTTP客户端
with tracer.start_as_current_span("HTTP GET", kind=SpanKind.CLIENT) as span:
    span.set_attribute("http.method", "GET")
    span.set_attribute("http.url", "https://api.example.com/users")
    span.set_attribute("net.peer.name", "api.example.com")
    span.set_attribute("net.peer.port", 443)
    
    response = requests.get("https://api.example.com/users")
    
    span.set_attribute("http.status_code", response.status_code)
    span.set_attribute("http.response_content_length", len(response.content))
```

### PRODUCER/CONSUMER Span

```python
# Message Producer
with tracer.start_as_current_span("publish_message", kind=SpanKind.PRODUCER) as span:
    span.set_attribute("messaging.system", "kafka")
    span.set_attribute("messaging.destination", "user-events")
    span.set_attribute("messaging.destination_kind", "topic")
    
    # 注入Context到消息
    headers = {}
    inject(headers)
    
    producer.send("user-events", message, headers=headers)

# Message Consumer
def handle_message(message, headers):
    # 提取Context
    ctx = extract(headers)
    
    with tracer.start_as_current_span("process_message", kind=SpanKind.CONSUMER, context=ctx) as span:
        span.set_attribute("messaging.system", "kafka")
        span.set_attribute("messaging.source", "user-events")
        span.set_attribute("messaging.operation", "process")
        
        process_message(message)
```

## 高级技巧

### 装饰器实现

```python
from functools import wraps

def trace_function(name: str = None):
    """函数追踪装饰器"""
    def decorator(func):
        span_name = name or func.__name__
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            with tracer.start_as_current_span(span_name):
                return func(*args, **kwargs)
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            with tracer.start_as_current_span(span_name):
                return await func(*args, **kwargs)
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator

# 使用
@trace_function("process_user")
def process_user(user_id: int):
    # 自动创建Span
    return user_data

@trace_function()  # 使用函数名
async def async_operation():
    await asyncio.sleep(0.1)
```

### 上下文管理器

```python
from contextlib import contextmanager

@contextmanager
def traced_operation(name: str, **attributes):
    """上下文管理器"""
    with tracer.start_as_current_span(name) as span:
        for key, value in attributes.items():
            span.set_attribute(key, value)
        try:
            yield span
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR))
            raise

# 使用
with traced_operation("database_query", db_system="postgresql"):
    result = execute_query()
```

### 性能测量

```python
import time

def measure_performance(span_name: str):
    """性能测量装饰器"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with tracer.start_as_current_span(span_name) as span:
                start = time.perf_counter()
                
                try:
                    result = func(*args, **kwargs)
                    duration_ms = (time.perf_counter() - start) * 1000
                    
                    span.set_attribute("performance.duration_ms", duration_ms)
                    span.set_attribute("performance.status", "success")
                    
                    return result
                except Exception as e:
                    duration_ms = (time.perf_counter() - start) * 1000
                    span.set_attribute("performance.duration_ms", duration_ms)
                    span.set_attribute("performance.status", "error")
                    raise
        return wrapper
    return decorator

@measure_performance("expensive_operation")
def expensive_operation():
    time.sleep(0.5)
    return "result"
```

## 最佳实践

### Span命名

```python
# ✅ 推荐: 动词 + 资源
"GET /api/users"
"POST /api/orders"
"SELECT users"
"process_payment"

# ❌ 避免: 高基数名称
f"GET /api/users/{user_id}"  # user_id会导致过多唯一Span名
"query_12345"  # 包含ID

# 解决方案: 名称低基数,ID放属性
with tracer.start_as_current_span("GET /api/users") as span:
    span.set_attribute("user.id", user_id)  # 高基数放属性
```

### 错误处理

```python
with tracer.start_as_current_span("operation") as span:
    try:
        result = risky_operation()
        span.set_status(trace.Status(trace.StatusCode.OK))
        return result
    except ValueError as e:
        # 业务错误: 记录但不设置ERROR状态
        span.add_event("validation_error", {"error.message": str(e)})
        span.set_status(trace.Status(trace.StatusCode.OK))  # 业务逻辑正常
        raise
    except Exception as e:
        # 系统错误: 设置ERROR状态
        span.record_exception(e)
        span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
        raise
```

### 属性基数控制

```python
# ✅ 低基数属性 (适合聚合)
span.set_attribute("http.method", "GET")  # 枚举值
span.set_attribute("http.status_code", 200)  # 有限值
span.set_attribute("environment", "production")  # 几个值

# ❌ 高基数属性 (仅用于追踪,不用于聚合)
span.set_attribute("user.id", "user-123456")  # 百万级
span.set_attribute("request.id", "req-abc-def")  # 无限增长
span.set_attribute("session.id", "session-xyz")  # 大量唯一值

# 基数评估
"""
基数等级:
- 极低: <10个值 (environment, method)
- 低: 10-100个值 (status_code, service_name)
- 中: 100-1000个值 (endpoint, error_type)
- 高: 1000-10000个值 (user_type, tenant_id)
- 极高: >10000个值 (user_id, request_id)

建议:
- Span属性: 可以是任何基数
- Metric标签: 仅极低/低基数
- Resource属性: 极低/低基数
"""
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **下一步**: [04_Python_Metrics指标实现](./04_Python_Metrics指标实现.md)
