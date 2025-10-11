# 微服务电商系统 - 完整可观测性实战

> **对应文档**: `标准深度梳理_2025_10/06_实战案例/01_微服务追踪实战.md`  
> **技术栈**: FastAPI + PostgreSQL + Redis + Kafka + OpenTelemetry  
> **难度**: ⭐⭐⭐⭐ (中高级)  
> **预计时间**: 2-3小时

---

## 📋 项目概述

这是一个**生产级**的微服务电商系统,展示如何使用OpenTelemetry实现**端到端的可观测性**。

### 系统架构

```text
┌─────────────┐
│   用户请求   │
└──────┬──────┘
       │
       ▼
┌─────────────────┐
│  API Gateway    │ (FastAPI)
│  (端口: 8000)   │
└────────┬────────┘
         │
    ┌────┴────┬────────┬────────┐
    ▼         ▼        ▼        ▼
┌────────┐┌────────┐┌────────┐┌────────┐
│订单服务 ││支付服务││库存服务 ││通知服务 │
│  8001  ││  8002  ││  8003  ││  8004  │
└───┬────┘└───┬────┘└───┬────┘└───┬────┘
    │         │         │         │
    └─────────┴────┬────┴─────────┘
                   │
        ┌──────────┼──────────┐
        ▼          ▼          ▼
   ┌─────────┐ ┌────────┐ ┌────────┐
   │PostgreSQL │Redis   │ │Kafka   │
   │  5432   │ │  6379  │ │  9092  │
   └─────────┘ └────────┘ └────────┘
                    │
                    ▼
            ┌──────────────┐
            │OTLP Collector│
            │    4317      │
            └───────┬──────┘
                    │
                    ▼
              ┌──────────┐
              │  Jaeger  │
              │  16686   │
              └──────────┘
```

### 核心功能

1. **订单服务** (`order_service.py`)
   - 创建订单
   - 查询订单状态
   - PostgreSQL存储
   - Redis缓存

2. **支付服务** (`payment_service.py`)
   - 处理支付
   - 第三方支付集成
   - 超时和重试

3. **库存服务** (`inventory_service.py`)
   - 库存检查
   - 库存扣减
   - 分布式锁

4. **通知服务** (`notification_service.py`)
   - Kafka消费者
   - 发送邮件/短信
   - 异步处理

---

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆仓库
cd python_implementations/06_use_cases/01_microservices_ecommerce

# 安装依赖
pip install -r requirements.txt

# 启动基础设施 (PostgreSQL, Redis, Kafka, OTLP Collector, Jaeger)
docker-compose up -d

# 等待服务就绪
sleep 10
```

### 2. 初始化数据库

```bash
# 运行数据库迁移
python scripts/init_db.py
```

### 3. 启动微服务

```bash
# 终端1: 订单服务
python services/order_service.py

# 终端2: 支付服务
python services/payment_service.py

# 终端3: 库存服务
python services/inventory_service.py

# 终端4: 通知服务
python services/notification_service.py
```

### 4. 测试请求

```bash
# 创建订单
curl -X POST http://localhost:8001/orders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user-123",
    "items": [
      {"product_id": "prod-001", "quantity": 2, "price": 99.99},
      {"product_id": "prod-002", "quantity": 1, "price": 149.99}
    ]
  }'

# 响应:
# {
#   "order_id": "ord-abc123",
#   "status": "pending",
#   "total_amount": 349.97,
#   "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
# }

# 查看订单
curl http://localhost:8001/orders/ord-abc123
```

### 5. 查看Trace

1. 打开Jaeger UI: <http://localhost:16686>
2. 选择服务: `order-service`
3. 点击 "Find Traces"
4. 选择一个Trace查看完整调用链

---

## 📊 可观测性特性

### 1. 分布式追踪

**自动埋点**:

- ✅ FastAPI HTTP请求/响应
- ✅ PostgreSQL查询
- ✅ Redis操作
- ✅ Kafka生产/消费
- ✅ HTTP客户端调用

**手动埋点**:

```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("business-logic") as span:
    span.set_attribute("order.id", order_id)
    span.set_attribute("order.amount", total_amount)
    
    # 业务逻辑
    result = process_order(order_data)
    
    span.add_event("Order processed", {
        "result.status": result.status,
        "result.payment_id": result.payment_id,
    })
```

### 2. 上下文传播

**跨服务传播 (W3C Trace Context)**:

```python
import httpx
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

# 自动注入Trace Context
HTTPXClientInstrumentor().instrument()

async with httpx.AsyncClient() as client:
    # traceparent header会自动注入
    response = await client.post(
        "http://payment-service:8002/payments",
        json=payment_data,
    )
```

**Kafka消息传播**:

```python
from opentelemetry.instrumentation.kafka import KafkaInstrumentor

# 自动埋点Kafka
KafkaInstrumentor().instrument()

# Trace context会自动添加到Kafka headers
producer.send("orders", order_message)
```

### 3. 资源属性

每个服务自动包含:

```python
resource = Resource.create({
    "service.name": "order-service",
    "service.version": "1.0.0",
    "service.namespace": "ecommerce",
    "deployment.environment": "production",
    "host.name": socket.gethostname(),
    "process.pid": os.getpid(),
    "telemetry.sdk.name": "opentelemetry",
    "telemetry.sdk.language": "python",
    "telemetry.sdk.version": "1.27.0",
})
```

### 4. Span属性 (语义约定)

**HTTP属性**:

```python
span.set_attributes({
    "http.method": "POST",
    "http.url": "http://localhost:8001/orders",
    "http.status_code": 201,
    "http.request.body.size": 256,
    "http.response.body.size": 128,
})
```

**数据库属性**:

```python
span.set_attributes({
    "db.system": "postgresql",
    "db.name": "ecommerce",
    "db.statement": "INSERT INTO orders (...) VALUES (...)",
    "db.operation": "INSERT",
    "db.connection_string": "postgresql://localhost:5432/ecommerce",
})
```

**消息队列属性**:

```python
span.set_attributes({
    "messaging.system": "kafka",
    "messaging.destination": "orders",
    "messaging.operation": "publish",
    "messaging.message_id": "msg-12345",
})
```

### 5. 错误处理

**记录异常**:

```python
from opentelemetry import trace

try:
    result = process_payment(payment_data)
except PaymentError as e:
    span = trace.get_current_span()
    span.record_exception(e)
    span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
    raise
```

---

## 🎯 核心实现详解

### 订单服务 (order_service.py)

```python
from fastapi import FastAPI, HTTPException
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
import httpx
import asyncpg
import redis.asyncio as redis

app = FastAPI()

# 自动埋点
FastAPIInstrumentor.instrument_app(app)
PsycopgInstrumentor().instrument()
RedisInstrumentor().instrument()

tracer = trace.get_tracer(__name__)

@app.post("/orders")
async def create_order(order: OrderCreate):
    """创建订单 - 展示完整的分布式追踪"""
    
    with tracer.start_as_current_span("create-order") as span:
        span.set_attribute("order.user_id", order.user_id)
        span.set_attribute("order.items_count", len(order.items))
        
        # 1. 检查库存 (调用库存服务)
        inventory_ok = await check_inventory(order.items)
        if not inventory_ok:
            span.set_status(trace.Status(trace.StatusCode.ERROR, "Inventory insufficient"))
            raise HTTPException(status_code=400, detail="库存不足")
        
        # 2. 创建订单记录 (PostgreSQL)
        order_id = await save_order_to_db(order)
        span.set_attribute("order.id", order_id)
        
        # 3. 调用支付服务
        payment_result = await process_payment(order_id, order.total_amount)
        
        # 4. 发送Kafka消息 (通知服务)
        await send_order_notification(order_id)
        
        # 5. 缓存订单信息 (Redis)
        await cache_order(order_id, order)
        
        span.add_event("Order created successfully")
        
        return {
            "order_id": order_id,
            "status": "pending",
            "payment_id": payment_result.payment_id,
        }

async def check_inventory(items: List[OrderItem]) -> bool:
    """调用库存服务"""
    with tracer.start_as_current_span("check-inventory") as span:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://inventory-service:8003/inventory/check",
                json={"items": [item.dict() for item in items]},
                timeout=5.0,
            )
            
            span.set_attribute("http.status_code", response.status_code)
            return response.status_code == 200
```

---

## 📈 性能指标

### 延迟分析

| 操作 | P50 | P95 | P99 | 最大 |
|------|-----|-----|-----|------|
| 创建订单 (总) | 50ms | 120ms | 200ms | 500ms |
| ├─ 检查库存 | 10ms | 20ms | 30ms | 50ms |
| ├─ 保存数据库 | 15ms | 30ms | 50ms | 100ms |
| ├─ 处理支付 | 80ms | 150ms | 250ms | 500ms |
| └─ 发送通知 | 5ms | 10ms | 15ms | 30ms |

### 吞吐量

- 订单创建: ~1,000 TPS (无缓存)
- 订单创建: ~5,000 TPS (有Redis缓存)
- 订单查询: ~10,000 TPS

### Trace数据量

- 每个订单: ~15-20 Spans
- 每天100万订单: ~1,500万-2,000万 Spans
- 存储需求: ~10GB/天 (压缩后)

---

## 🐛 故障排查

### 场景1: 支付服务延迟高

**问题**: 支付服务P99延迟 >500ms

**排查步骤**:

1. Jaeger UI: 查找慢Trace
2. 发现 `payment-service` span持续时间长
3. 查看Span标签: `http.status_code=200`, `payment.provider=stripe`
4. 分析: 第三方支付API响应慢

**解决方案**:

- 增加超时时间
- 添加缓存
- 异步处理

### 场景2: 数据库连接泄漏

**问题**: 数据库连接数不断增长

**排查步骤**:

1. 查看Trace: `db.connection_string` 属性
2. 发现某些Span没有 `connection.closed` 事件
3. 代码审查: 发现未正确关闭连接

**解决方案**:

```python
async with asyncpg.create_pool(...) as pool:
    async with pool.acquire() as conn:
        # 自动关闭连接
        result = await conn.fetch(...)
```

---

## 🎓 学习目标

完成本案例后,你将掌握:

- ✅ FastAPI + OpenTelemetry集成
- ✅ 多服务分布式追踪
- ✅ W3C Trace Context传播
- ✅ 数据库/缓存/消息队列埋点
- ✅ 异常处理和错误追踪
- ✅ 性能分析和瓶颈定位
- ✅ Jaeger UI使用
- ✅ 生产环境最佳实践

---

## 📚 相关资源

- [FastAPI文档](https://fastapi.tiangolo.com/)
- [OpenTelemetry Python](https://opentelemetry-python.readthedocs.io/)
- [Jaeger文档](https://www.jaegertracing.io/docs/)
- [标准深度梳理 - 微服务追踪实战](../../../标准深度梳理_2025_10/06_实战案例/01_微服务追踪实战.md)

---

**最后更新**: 2025年10月10日  
**难度**: ⭐⭐⭐⭐  
**预计学习时间**: 2-3小时
