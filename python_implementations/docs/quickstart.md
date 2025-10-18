# 快速开始

本指南将帮助您在5分钟内开始使用OTLP Python。

---

## 前置要求

- Python 3.11+ (推荐 3.12)
- pip 或 uv 包管理器
- 基本的Python编程知识

---

## 安装

### 方式1: 使用 uv (推荐)

`uv`是一个高性能的Python包管理器，比pip快10-100倍。

```bash
# 安装 uv
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows用户
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 安装OTLP Python
cd python_implementations
uv pip install -r requirements.txt
```

### 方式2: 使用 pip

```bash
pip install opentelemetry-api>=1.28.0
pip install opentelemetry-sdk>=1.28.0
pip install opentelemetry-exporter-otlp>=1.28.0
```

### 方式3: 从源码安装

```bash
git clone https://github.com/otlp-python/otlp-python.git
cd otlp-python/python_implementations
pip install -e .
```

---

## 第一个示例

### 1. 基础追踪

创建 `hello_tracing.py`:

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from opentelemetry.sdk.resources import Resource

# 创建Resource (标识你的服务)
resource = Resource.create({
    "service.name": "hello-service",
    "service.version": "1.0.0"
})

# 创建TracerProvider
provider = TracerProvider(resource=resource)

# 添加Exporter (输出到控制台)
exporter = ConsoleSpanExporter()
processor = SimpleSpanProcessor(exporter)
provider.add_span_processor(processor)

# 设置全局Provider
trace.set_tracer_provider(provider)

# 获取Tracer
tracer = trace.get_tracer(__name__)

# 创建Span
with tracer.start_as_current_span("say-hello") as span:
    span.set_attribute("greeting", "Hello, World!")
    print("Hello, OpenTelemetry!")

# 清理
provider.shutdown()
```

运行：

```bash
python hello_tracing.py
```

输出：

```json
{
  "name": "say-hello",
  "context": {
    "trace_id": "0x...",
    "span_id": "0x...",
    "trace_state": "[]"
  },
  "kind": "SpanKind.INTERNAL",
  "parent_id": null,
  "start_time": "2025-10-18T12:00:00.000000Z",
  "end_time": "2025-10-18T12:00:00.100000Z",
  "attributes": {
    "greeting": "Hello, World!"
  }
}
```

---

## 连接到OTLP Collector

### 1. 启动Collector

使用Docker快速启动：

```bash
docker run -d \
  --name otel-collector \
  -p 4317:4317 \
  -p 4318:4318 \
  otel/opentelemetry-collector-contrib:latest
```

### 2. 使用OTLP Exporter

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# 创建Provider
provider = TracerProvider()
trace.set_tracer_provider(provider)

# 配置OTLP Exporter
exporter = OTLPSpanExporter(
    endpoint="http://localhost:4317",
    insecure=True
)

# 添加批量处理器 (生产环境推荐)
processor = BatchSpanProcessor(exporter)
provider.add_span_processor(processor)

# 使用tracer
tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("my-operation"):
    print("Data sent to collector!")

# 确保数据发送完成
provider.force_flush()
provider.shutdown()
```

---

## FastAPI集成

快速集成到FastAPI应用：

```python
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

# 创建FastAPI应用
app = FastAPI()

# 配置OpenTelemetry
provider = TracerProvider()
trace.set_tracer_provider(provider)

exporter = OTLPSpanExporter(endpoint="http://localhost:4317")
provider.add_span_processor(BatchSpanProcessor(exporter))

# 自动instrumentation
FastAPIInstrumentor.instrument_app(app)

@app.get("/")
async def root():
    return {"message": "Hello World"}

@app.get("/api/users/{user_id}")
async def get_user(user_id: int):
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("get-user-details"):
        # 模拟数据库查询
        return {"user_id": user_id, "name": "John Doe"}
```

启动应用：

```bash
uvicorn main:app --reload
```

---

## 使用Profiles性能分析

新功能：持续性能分析！

```python
from profiles_signal import ProfilesProvider, get_profiler

# 初始化
provider = ProfilesProvider(
    resource={"service.name": "my-app"}
)

# 获取profiler
profiler = get_profiler(__name__)

# 使用context manager
with profiler.profile_context():
    # 你的代码 - 自动性能分析
    result = sum(i**2 for i in range(1000000))
    print(f"Result: {result}")

# Profile数据自动导出到OTLP Collector
provider.shutdown()
```

---

## 完整示例：微服务追踪

### 服务A (Frontend)

```python
# service_a.py
from opentelemetry import trace, propagate
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor
import requests

# 配置
provider = TracerProvider()
trace.set_tracer_provider(provider)
exporter = OTLPSpanExporter(endpoint="http://localhost:4317")
provider.add_span_processor(BatchSpanProcessor(exporter))

tracer = trace.get_tracer("service-a")

def call_service_b():
    with tracer.start_as_current_span("call-service-b") as span:
        # 准备propagation headers
        headers = {}
        propagate.inject(headers)
        
        # 调用服务B
        response = requests.get(
            "http://localhost:8001/api/data",
            headers=headers
        )
        
        span.set_attribute("http.status_code", response.status_code)
        return response.json()

if __name__ == "__main__":
    result = call_service_b()
    print(result)
    provider.shutdown()
```

### 服务B (Backend)

```python
# service_b.py
from fastapi import FastAPI, Request
from opentelemetry import trace, propagate
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# 配置
provider = TracerProvider()
trace.set_tracer_provider(provider)
exporter = OTLPSpanExporter(endpoint="http://localhost:4317")
provider.add_span_processor(BatchSpanProcessor(exporter))

app = FastAPI()
tracer = trace.get_tracer("service-b")

@app.get("/api/data")
async def get_data(request: Request):
    # 提取trace context
    ctx = propagate.extract(dict(request.headers))
    
    with tracer.start_as_current_span("process-data", context=ctx):
        # 处理数据
        return {"data": "from service B"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
```

---

## Docker环境快速启动

使用我们提供的Docker Compose快速启动完整测试环境：

```bash
cd python_implementations
docker-compose -f docker-compose.test.yml up -d
```

这将启动：

- ✅ OTLP Collector (4317/4318)
- ✅ Jaeger UI (16686)
- ✅ Prometheus (9090)
- ✅ Redis, PostgreSQL, MongoDB
- ✅ RabbitMQ, Elasticsearch

访问 http://localhost:16686 查看Jaeger UI。

---

## 下一步

现在您已经掌握了基础用法，可以继续学习：

<div class="grid cards" markdown>

-   :material-book-open-variant:{ .lg .middle } **核心概念**

    ---

    深入了解OTLP协议和数据模型

    [:octicons-arrow-right-24: 学习核心概念](core/otlp-protocol.md)

-   :material-api:{ .lg .middle } **API文档**

    ---

    查看完整的API参考

    [:octicons-arrow-right-24: 浏览API](api/traces.md)

-   :material-book:{ .lg .middle } **框架集成**

    ---

    集成到FastAPI、Django、Flask

    [:octicons-arrow-right-24: 查看集成指南](guides/frameworks/fastapi.md)

-   :material-code-tags:{ .lg .middle } **实战案例**

    ---

    学习真实场景的完整实现

    [:octicons-arrow-right-24: 查看案例](examples/microservices-ecommerce.md)

</div>

---

## 常见问题

??? question "如何查看我的traces？"
    
    使用Jaeger UI: http://localhost:16686
    
    或者使用Console Exporter输出到终端。

??? question "性能开销是多少？"
    
    CPU开销约3%，内存占用约35MB。
    
    使用BatchSpanProcessor可以进一步降低开销。

??? question "如何在生产环境使用？"
    
    查看[生产部署指南](deployment/production.md)。

??? question "支持哪些Python版本？"
    
    Python 3.11+ (推荐3.12)。

---

## 获取帮助

- 📖 [完整文档](index.md)
- 💬 [GitHub Discussions](https://github.com/otlp-python/otlp-python/discussions)
- 🐛 [报告问题](https://github.com/otlp-python/otlp-python/issues)

---

**祝你使用愉快！** 🎉

