# 🚀 OpenTelemetry Python - 快速开始指南

> 5分钟快速上手OpenTelemetry Python实现

---

## 📋 目录

- [🚀 OpenTelemetry Python - 快速开始指南](#-opentelemetry-python---快速开始指南)
  - [📋 目录](#-目录)
  - [🎯 最简示例](#-最简示例)
    - [1. 安装依赖](#1-安装依赖)
    - [2. 基础追踪 (30秒上手)](#2-基础追踪-30秒上手)
    - [3. 一行初始化 (推荐)](#3-一行初始化-推荐)
  - [🎨 核心场景](#-核心场景)
    - [场景1: HTTP服务追踪](#场景1-http服务追踪)
    - [场景2: 数据库操作追踪](#场景2-数据库操作追踪)
    - [场景3: 微服务调用追踪](#场景3-微服务调用追踪)
    - [场景4: AWS Lambda追踪](#场景4-aws-lambda追踪)
    - [场景5: 敏感数据过滤](#场景5-敏感数据过滤)
  - [🛠️ 常用命令](#️-常用命令)
    - [Docker Compose](#docker-compose)
    - [微服务示例](#微服务示例)
    - [配置生成](#配置生成)
  - [🔍 故障排查](#-故障排查)
    - [问题1: 追踪数据未显示](#问题1-追踪数据未显示)
    - [问题2: 导入错误](#问题2-导入错误)
    - [问题3: 性能问题](#问题3-性能问题)
    - [问题4: 内存使用过高](#问题4-内存使用过高)
  - [📚 快速参考](#-快速参考)
    - [Span属性 (常用)](#span属性-常用)
    - [事件和异常](#事件和异常)
    - [Metrics类型](#metrics类型)
  - [🎯 下一步](#-下一步)
  - [💡 最佳实践](#-最佳实践)
    - [✅ DO (推荐)](#-do-推荐)
    - [❌ DON'T (避免)](#-dont-避免)
  - [📞 获取帮助](#-获取帮助)

---

## 🎯 最简示例

### 1. 安装依赖

```bash
pip install opentelemetry-api opentelemetry-sdk
pip install opentelemetry-exporter-otlp-proto-grpc
```

### 2. 基础追踪 (30秒上手)

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor

# 初始化
provider = TracerProvider()
provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
trace.set_tracer_provider(provider)

# 使用
tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("hello-world"):
    print("Hello, OpenTelemetry!")
```

### 3. 一行初始化 (推荐)

```python
from telemetry_sdk import TelemetrySDK

# 一行初始化
sdk = TelemetrySDK(service_name="my-app", otlp_endpoint="localhost:4317")
sdk.initialize()

# 开始使用
tracer = sdk.get_tracer(__name__)
with tracer.start_as_current_span("operation"):
    # Your code here
    pass
```

---

## 🎨 核心场景

### 场景1: HTTP服务追踪

```python
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)

@app.get("/users/{user_id}")
async def get_user(user_id: int):
    # 自动追踪
    return {"user_id": user_id, "name": "John"}
```

### 场景2: 数据库操作追踪

```python
with tracer.start_as_current_span("db-query") as span:
    span.set_attribute("db.system", "postgresql")
    span.set_attribute("db.statement", "SELECT * FROM users")
    
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    results = cursor.fetchall()
```

### 场景3: 微服务调用追踪

```python
import httpx
from opentelemetry.propagate import inject

headers = {}
inject(headers)  # 自动注入trace context

async with httpx.AsyncClient() as client:
    response = await client.get(
        "http://order-service/orders",
        headers=headers  # 传播trace context
    )
```

### 场景4: AWS Lambda追踪

```python
from faas.lambda_example import LambdaInvocation, setup_lambda_telemetry

def lambda_handler(event, context):
    tracer = setup_lambda_telemetry(context.function_name)
    invocation = LambdaInvocation(tracer, context)
    
    with invocation.trace_invocation(event) as span:
        # 自动添加FaaS属性
        return process_event(event)
```

### 场景5: 敏感数据过滤

```python
from sensitive_data_filter import SensitiveDataFilter

filter = SensitiveDataFilter(
    mask_email=True,
    mask_credit_card=True
)

# 自动掩码
safe_data = filter.mask_dict({
    "email": "user@example.com",       # → "***********m.com"
    "card": "1234-5678-9012-3456"      # → "****-****-****-3456"
})
```

---

## 🛠️ 常用命令

### Docker Compose

```bash
# 启动所有服务
docker-compose up -d

# 查看日志
docker-compose logs -f

# 重启服务
docker-compose restart <service-name>

# 停止所有服务
docker-compose down

# 查看服务状态
docker-compose ps
```

### 微服务示例

```bash
# 启动完整微服务
cd 06_practical_examples/microservices
docker-compose up -d

# 测试订单流程
curl -X POST http://localhost:8004/orders \
  -H "Content-Type: application/json" \
  -d '{"user_id": 1001, "items": [{"product_id": "PROD-001", "quantity": 1, "price": 99.99}]}'

# 查看追踪
open http://localhost:16686  # Jaeger UI

# 查看指标
open http://localhost:9090   # Prometheus

# 查看可视化
open http://localhost:3000   # Grafana
```

### 配置生成

```bash
# 生成完整配置
python 10_utilities/config_generator/otel_config_generator.py \
    --service-name my-service \
    --exporter otlp-grpc \
    --endpoint localhost:4317 \
    --output-dir ./config
```

---

## 🔍 故障排查

### 问题1: 追踪数据未显示

**症状**: Jaeger中看不到追踪数据

**解决方案**:

```bash
# 1. 检查OTLP Collector是否运行
docker ps | grep otel-collector

# 2. 检查端口
curl http://localhost:4317  # gRPC
curl http://localhost:4318  # HTTP

# 3. 检查服务环境变量
echo $OTEL_EXPORTER_OTLP_ENDPOINT

# 4. 手动刷新
trace.get_tracer_provider().force_flush()
```

### 问题2: 导入错误

**症状**: `ModuleNotFoundError`

**解决方案**:

```bash
# 检查安装
pip list | grep opentelemetry

# 重新安装
pip install --upgrade opentelemetry-api opentelemetry-sdk
pip install opentelemetry-exporter-otlp-proto-grpc
```

### 问题3: 性能问题

**症状**: 应用变慢

**解决方案**:

```python
# 1. 使用批处理
processor = BatchSpanProcessor(
    exporter,
    max_queue_size=2048,
    schedule_delay_millis=5000
)

# 2. 降低采样率
sampler = TraceIdRatioBased(0.1)  # 10%采样

# 3. 避免高基数属性
# ❌ span.set_attribute("session_id", session_id)
# ✅ span.set_attribute("user.tier", "premium")
```

### 问题4: 内存使用过高

**症状**: 内存占用持续增长

**解决方案**:

```python
# 1. 限制队列大小
processor = BatchSpanProcessor(
    exporter,
    max_queue_size=512  # 降低队列大小
)

# 2. 定期刷新
import schedule
schedule.every(60).seconds.do(lambda: provider.force_flush())

# 3. 检查span是否正确关闭
# ✅ 使用上下文管理器
with tracer.start_as_current_span("op"):
    pass

# ❌ 手动管理(容易忘记关闭)
span = tracer.start_span("op")
# ... 可能忘记 span.end()
```

---

## 📚 快速参考

### Span属性 (常用)

```python
# HTTP
span.set_attribute("http.method", "GET")
span.set_attribute("http.url", "https://api.example.com")
span.set_attribute("http.status_code", 200)

# Database
span.set_attribute("db.system", "postgresql")
span.set_attribute("db.statement", "SELECT * FROM users")
span.set_attribute("db.operation", "SELECT")

# User/Business
span.set_attribute("user.id", 12345)
span.set_attribute("order.id", "ORD-123")
span.set_attribute("payment.amount", 99.99)
```

### 事件和异常

```python
# 添加事件
span.add_event("Processing started", {
    "item_count": 10,
    "priority": "high"
})

# 记录异常
try:
    risky_operation()
except Exception as e:
    span.record_exception(e)
    span.set_status(trace.Status(trace.StatusCode.ERROR))
    raise
```

### Metrics类型

```python
# Counter (只增)
request_counter = meter.create_counter("requests.total")
request_counter.add(1, {"endpoint": "/api"})

# UpDownCounter (可增可减)
queue_size = meter.create_up_down_counter("queue.size")
queue_size.add(1)   # 入队
queue_size.add(-1)  # 出队

# Histogram (分布)
duration = meter.create_histogram("request.duration")
duration.record(123.45, {"endpoint": "/api"})

# Gauge (观察值)
cpu_usage = meter.create_observable_gauge("cpu.usage")
```

---

## 🎯 下一步

- 📖 阅读完整文档: [README.md](README.md)
- 🛍️ 运行微服务示例: [microservices/](06_practical_examples/microservices/)
- ☁️ 云平台集成: [AWS](08_cloud_platforms/aws/) | [Azure](08_cloud_platforms/azure/) | [GCP](08_cloud_platforms/gcp/)
- 🔒 安全合规: [data_masking/](07_security_compliance/01_data_masking/)
- 🎲 采样策略: [sampling_strategies/](05_sampling_performance/sampling_strategies/)

---

## 💡 最佳实践

### ✅ DO (推荐)

```python
# 1. 使用上下文管理器
with tracer.start_as_current_span("operation"):
    pass

# 2. 使用批处理
BatchSpanProcessor(exporter)

# 3. 设置采样
TraceIdRatioBased(0.1)

# 4. 避免高基数
span.set_attribute("user.id", user_id)  # ✅

# 5. 使用语义约定
span.set_attribute("http.method", "GET")  # ✅
```

### ❌ DON'T (避免)

```python
# 1. 手动管理span
span = tracer.start_span("op")
# 可能忘记 span.end()  # ❌

# 2. 同步导出
SimpleSpanProcessor(exporter)  # ❌

# 3. 100%采样(生产)
ALWAYS_ON  # ❌

# 4. 高基数属性
span.set_attribute("session_id", uuid)  # ❌

# 5. 硬编码配置
endpoint="localhost:4317"  # ❌
```

---

## 📞 获取帮助

- 🐛 问题反馈: [GitHub Issues](https://github.com/your-org/otlp-python/issues)
- 💬 讨论: [GitHub Discussions](https://github.com/your-org/otlp-python/discussions)
- 📧 Email: <otlp-python@example.com>
- 📚 完整文档: [INDEX.md](INDEX.md)

---

**Made with ❤️ by OTLP Python Team**-

*最后更新: 2025-10-11*-
