# Python OpenTelemetry 速查表 ⚡

> **快速参考**: 最常用的API和配置  
> **适合**: 已完成基础学习的开发者  
> **最后更新**: 2025年10月10日

---

## 📦 快速安装

### 核心包

```bash
# 最小安装
pip install opentelemetry-api==1.25.0 \
            opentelemetry-sdk==1.25.0 \
            opentelemetry-exporter-otlp==1.25.0

# 完整安装 (含自动插桩)
pip install opentelemetry-api==1.25.0 \
            opentelemetry-sdk==1.25.0 \
            opentelemetry-exporter-otlp==1.25.0 \
            opentelemetry-instrumentation==0.46b0 \
            opentelemetry-instrumentation-fastapi==0.46b0 \
            opentelemetry-instrumentation-requests==0.46b0
```

---

## ⚡ 5分钟快速开始

### 最简示例

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# 初始化
resource = Resource.create({"service.name": "my-service"})
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(OTLPSpanExporter())
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

# 使用
tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("operation"):
    print("Hello, OpenTelemetry!")
```

---

## 🎯 Traces API 速查

### 创建Span

```python
# 方法1: with语句 (推荐)
with tracer.start_as_current_span("operation") as span:
    # 业务逻辑
    pass

# 方法2: 装饰器
@trace_function("operation")
def my_function():
    pass
```

### 设置属性

```python
span.set_attribute("key", "value")            # 字符串
span.set_attribute("count", 42)               # 整数
span.set_attribute("enabled", True)           # 布尔
span.set_attribute("items", ["a", "b", "c"])  # 数组
```

### 添加事件

```python
span.add_event("event_name")
span.add_event("event_name", {"key": "value"})
```

### 记录异常

```python
try:
    risky_operation()
except Exception as e:
    span.record_exception(e)
    span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
    raise
```

### SpanKind

```python
from opentelemetry.trace import SpanKind

SpanKind.SERVER      # HTTP服务端
SpanKind.CLIENT      # HTTP客户端
SpanKind.PRODUCER    # 消息生产者
SpanKind.CONSUMER    # 消息消费者
SpanKind.INTERNAL    # 内部操作 (默认)
```

---

## 📊 Metrics API 速查

### 创建Meter

```python
from opentelemetry import metrics

meter = metrics.get_meter(__name__)
```

### Counter (只增)

```python
counter = meter.create_counter("http.requests", unit="1")
counter.add(1, {"method": "GET", "status": 200})
```

### UpDownCounter (可增可减)

```python
connections = meter.create_up_down_counter("connections.active")
connections.add(1)   # 连接建立
connections.add(-1)  # 连接关闭
```

### Histogram (分布)

```python
duration = meter.create_histogram("http.duration", unit="ms")
duration.record(123.45, {"method": "GET"})
```

### ObservableGauge (异步)

```python
import psutil

def get_cpu_usage():
    return [(psutil.cpu_percent(), {})]

cpu_gauge = meter.create_observable_gauge(
    "system.cpu.usage",
    callbacks=[get_cpu_usage]
)
```

---

## 📝 Logs API 速查

### 集成Python logging

```python
from opentelemetry._logs import set_logger_provider
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
import logging

# 初始化
logger_provider = LoggerProvider()
set_logger_provider(logger_provider)

# 添加Handler
handler = LoggingHandler(logger_provider=logger_provider)
logging.getLogger().addHandler(handler)

# 使用 (自动关联Trace)
logging.info("User login", extra={"user.id": "123"})
```

---

## 🔗 Context传播速查

### HTTP传播

```python
from opentelemetry.propagate import inject, extract

# 客户端: 注入
headers = {}
inject(headers)
requests.get(url, headers=headers)

# 服务端: 提取
ctx = extract(request.headers)
with tracer.start_as_current_span("handle", context=ctx):
    pass
```

### Baggage

```python
from opentelemetry import baggage

# 设置
ctx = baggage.set_baggage("user.id", "123")

# 获取
user_id = baggage.get_baggage("user.id")
```

---

## 🛠️ 框架集成速查

### FastAPI

```python
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)  # 一行搞定!
```

### Django

```python
from opentelemetry.instrumentation.django import DjangoInstrumentor

DjangoInstrumentor().instrument()  # 在manage.py中
```

### Flask

```python
from flask import Flask
from opentelemetry.instrumentation.flask import FlaskInstrumentor

app = Flask(__name__)
FlaskInstrumentor().instrument_app(app)
```

### Requests

```python
from opentelemetry.instrumentation.requests import RequestsInstrumentor

RequestsInstrumentor().instrument()  # 自动追踪所有requests
```

### SQLAlchemy

```python
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

SQLAlchemyInstrumentor().instrument(engine=engine)
```

---

## ⚙️ 配置速查

### 环境变量

```bash
# Service信息
export OTEL_SERVICE_NAME="my-service"
export OTEL_RESOURCE_ATTRIBUTES="service.version=1.0.0,deployment.environment=prod"

# Exporter配置
export OTEL_EXPORTER_OTLP_ENDPOINT="http://localhost:4317"
export OTEL_EXPORTER_OTLP_INSECURE="true"

# 采样率
export OTEL_TRACE_SAMPLE_RATE="0.1"  # 10%

# SDK禁用
export OTEL_SDK_DISABLED="false"
```

### 采样器

```python
from opentelemetry.sdk.trace.sampling import (
    TraceIdRatioBased,
    ParentBased,
    ALWAYS_ON,
    ALWAYS_OFF
)

# 10%采样
sampler = TraceIdRatioBased(0.1)

# 父级决策
sampler = ParentBased(root=TraceIdRatioBased(0.1))
```

### 批处理器

```python
from opentelemetry.sdk.trace.export import BatchSpanProcessor

processor = BatchSpanProcessor(
    exporter,
    max_queue_size=2048,        # 队列大小
    schedule_delay_millis=5000, # 批次间隔
    max_export_batch_size=512   # 批次大小
)
```

---

## 🐛 常见问题速查

### 问题1: Span不导出

**症状**: 代码运行正常,但Span不出现在后端

**解决方案**:

```python
# 1. 检查是否设置了TracerProvider
trace.get_tracer_provider()  # 不应该是NoOpTracerProvider

# 2. 检查采样
provider = TracerProvider(sampler=ALWAYS_ON)  # 测试时全采样

# 3. 确保优雅关闭
import atexit
atexit.register(lambda: trace.get_tracer_provider().shutdown())
```

---

### 问题2: Context未传播

**症状**: 分布式追踪断开,没有父子关系

**解决方案**:

```python
# 1. 确保Propagator已配置
from opentelemetry.propagate import set_global_textmap
from opentelemetry.trace.propagation.tracecontext import (
    TraceContextTextMapPropagator
)
set_global_textmap(TraceContextTextMapPropagator())

# 2. 手动注入/提取
headers = {}
inject(headers)  # 发送前
ctx = extract(headers)  # 接收后
```

---

### 问题3: 高内存使用

**症状**: 应用内存持续增长

**解决方案**:

```python
# 1. 降低队列大小
processor = BatchSpanProcessor(
    exporter,
    max_queue_size=512  # 从2048降低
)

# 2. 增加采样率
sampler = TraceIdRatioBased(0.01)  # 1%采样

# 3. 设置Span限制
from opentelemetry.sdk.trace import SpanLimits
limits = SpanLimits(
    max_attributes=128,
    max_events=128
)
provider = TracerProvider(span_limits=limits)
```

---

### 问题4: 异步Context丢失

**症状**: async函数中Span没有父子关系

**解决方案**:

```python
# ✅ 正确: 使用with语句
async def async_func():
    with tracer.start_as_current_span("async_op"):
        await asyncio.sleep(0.1)

# ✅ 正确: asyncio.gather自动传播
async def parallel():
    with tracer.start_as_current_span("parent"):
        await asyncio.gather(
            async_func1(),
            async_func2()
        )

# ❌ 错误: create_task需要手动传播
# 使用: asyncio.create_task(..., context=context.get_current())
```

---

### 问题5: 性能影响大

**症状**: 启用追踪后性能显著下降

**解决方案**:

```python
# 1. 使用批处理 (不要用Simple)
processor = BatchSpanProcessor(exporter)  # ✅
# processor = SimpleSpanProcessor(exporter)  # ❌

# 2. 采样
sampler = TraceIdRatioBased(0.1)  # 10%

# 3. 异步导出
processor = BatchSpanProcessor(
    exporter,
    schedule_delay_millis=5000  # 5秒批次
)

# 4. 限制属性数量
span_limits = SpanLimits(max_attributes=64)
```

---

## 📋 最佳实践清单

### ✅ 初始化

- [ ] 设置service.name
- [ ] 配置合适的采样率
- [ ] 使用BatchSpanProcessor
- [ ] 注册优雅关闭

### ✅ Span使用

- [ ] 使用with语句 (不手动end)
- [ ] Span名称低基数 (不含ID)
- [ ] 记录错误到Span
- [ ] 设置正确的SpanKind

### ✅ 属性

- [ ] 遵循语义约定
- [ ] 控制属性基数
- [ ] 使用正确的类型
- [ ] 不记录敏感信息

### ✅ 性能

- [ ] 使用批处理导出
- [ ] 设置合理的采样率
- [ ] 限制Span属性数量
- [ ] 监控内存使用

### ✅ 生产环境

- [ ] 配置TLS
- [ ] 添加认证
- [ ] 设置超时
- [ ] 启用压缩
- [ ] 配置监控

---

## 🔧 调试技巧

### Console导出器

```python
from opentelemetry.sdk.trace.export import ConsoleSpanExporter

# 调试时输出到控制台
processor = SimpleSpanProcessor(ConsoleSpanExporter())
provider.add_span_processor(processor)
```

### 内存导出器

```python
from opentelemetry.sdk.trace.export import InMemorySpanExporter

# 测试时收集Span
memory_exporter = InMemorySpanExporter()
processor = SimpleSpanProcessor(memory_exporter)

# 获取导出的Span
spans = memory_exporter.get_finished_spans()
assert len(spans) == 1
assert spans[0].name == "operation"
```

### 日志调试

```python
import logging

# 启用OpenTelemetry日志
logging.basicConfig(level=logging.DEBUG)
logging.getLogger("opentelemetry").setLevel(logging.DEBUG)
```

---

## 📚 延伸阅读

### 核心文档

- [01_核心概念与架构](./01_Python_OTLP核心概念与架构.md) - 深入理解
- [02_SDK完整指南](./02_Python_OpenTelemetry_SDK完整指南.md) - 详细配置
- [09_生产环境部署](./09_Python_生产环境部署.md) - 部署指南

### 框架集成

- [06_框架集成指南](./06_Python_框架集成指南.md) - 详细集成
- [08_异步编程](./08_Python_异步编程可观测性.md) - asyncio追踪

### 故障排查

- [附录B_故障排查手册](./附录B_故障排查手册.md) - 完整故障排查

---

## 🎯 下一步

**刚开始学习?**
→ [README.md](./README.md) → [01_核心概念](./01_Python_OTLP核心概念与架构.md)

**准备集成?**
→ [06_框架集成指南](./06_Python_框架集成指南.md) → [10_实战案例](./10_Python_实战案例集.md)

**生产部署?**
→ [09_生产环境部署](./09_Python_生产环境部署.md) → [附录B_故障排查](./附录B_故障排查手册.md)

---

**最后更新**: 2025年10月10日  
**维护者**: Python OpenTelemetry文档团队  
**反馈**: 如有问题请提交Issue

**⭐ 记得给项目Star! ⭐**-
