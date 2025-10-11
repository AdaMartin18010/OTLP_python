# 🛒 E-Commerce Microservices Example

完整的电商微服务架构示例,展示OpenTelemetry在分布式系统中的完整应用。

## 📋 架构概览

```text
┌──────────────┐     ┌───────────────┐     ┌────────────────┐
│              │────▶│               │────▶│                │
│ User Service │     │ Order Service │     │ Payment Service│
│   (8000)     │◀────│    (8004)     │◀────│    (8001)      │
│              │     │               │     │                │
└──────────────┘     └───────────────┘     └────────────────┘
                            │                       │
                            │                       │
                            ▼                       ▼
                     ┌────────────────┐    ┌────────────────────┐
                     │                │    │                    │
                     │Inventory Service    │Notification Service│
                     │    (8002)      │    │      (8003)        │
                     │                │    │                    │
                     └────────────────┘    └────────────────────┘
                            │                       │
                            └───────────┬───────────┘
                                        │
                                        ▼
                            ┌────────────────────┐
                            │                    │
                            │  OTLP Collector    │
                            │     (4317/4318)    │
                            │                    │
                            └────────────────────┘
                                        │
                        ┌───────────────┼───────────────┐
                        │               │               │
                        ▼               ▼               ▼
                 ┌──────────┐    ┌──────────┐   ┌──────────┐
                 │  Jaeger  │    │Prometheus│   │ Grafana  │
                 │  (16686) │    │  (9090)  │   │  (3000)  │
                 └──────────┘    └──────────┘   └──────────┘
```

## 🎯 服务说明

### 1. User Service (端口: 8000)

- 用户管理和认证
- 用户订单查询
- 调用Order Service获取订单信息

### 2. Payment Service (端口: 8001) ✨NEW

- 处理支付请求
- 支付网关集成(模拟)
- 支持多种支付方式(信用卡、PayPal、支付宝、微信支付)
- 支付失败重试
- 退款处理
- 自动发送支付通知

**关键特性**:

- 支付状态追踪(Pending, Processing, Success, Failed, Refunded)
- 重复支付检测
- 支付金额验证
- 完整的OpenTelemetry追踪

### 3. Inventory Service (端口: 8002) ✨NEW

- 库存管理
- 库存预留(Reserve)和确认(Commit)
- 库存释放(Release)
- 并发控制(使用锁保证一致性)

**关键特性**:

- 两阶段库存扣减(2PC模式)
- 库存可用性检查
- 预留超时处理
- 实时库存监控metrics

### 4. Notification Service (端口: 8003) ✨NEW

- 多渠道通知(Email, SMS, Push)
- 异步消息处理
- 通知模板管理
- 通知状态追踪

**关键特性**:

- 支持多种通知类型
- 后台异步处理(FastAPI BackgroundTasks)
- 通知重试机制
- 通知送达率metrics

### 5. Order Service (端口: 8004)

- 订单创建和管理
- 协调其他服务完成订单流程
- 实现完整的订单生命周期

**订单流程**:

1. 验证用户
2. 预留库存(Inventory Service)
3. 处理支付(Payment Service)
4. 确认库存(Inventory Service)
5. 发送通知(Notification Service)

## 🚀 快速开始

### 前置要求

- Docker & Docker Compose
- Python 3.11+
- 8GB+ RAM (推荐)

### 1. 安装依赖

```bash
cd python_implementations/06_practical_examples/microservices

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install fastapi uvicorn httpx pydantic
pip install opentelemetry-api opentelemetry-sdk
pip install opentelemetry-instrumentation-fastapi
pip install opentelemetry-exporter-otlp-proto-grpc
```

### 2. 启动基础设施

```bash
# 启动OTLP Collector, Jaeger, Prometheus, Grafana
docker-compose up -d otel-collector jaeger prometheus grafana

# 查看服务状态
docker-compose ps
```

### 3. 启动微服务

#### 方式1: Docker Compose (推荐)

```bash
# 构建并启动所有服务
docker-compose up --build

# 或者后台运行
docker-compose up -d --build
```

#### 方式2: 手动启动(用于开发)

```bash
# Terminal 1: User Service
python user_service.py

# Terminal 2: Payment Service
python payment_service.py

# Terminal 3: Inventory Service
python inventory_service.py

# Terminal 4: Notification Service
python notification_service.py

# Terminal 5: Order Service
python order_service.py
```

### 4. 验证服务

```bash
# 健康检查
curl http://localhost:8000/health  # User Service
curl http://localhost:8001/health  # Payment Service
curl http://localhost:8002/health  # Inventory Service
curl http://localhost:8003/health  # Notification Service
curl http://localhost:8004/health  # Order Service
```

## 📊 监控和可视化

### Jaeger UI (分布式追踪)

- URL: <http://localhost:16686>
- 查看完整的请求链路追踪
- 分析服务依赖关系
- 识别性能瓶颈

### Prometheus (指标监控)

- URL: <http://localhost:9090>
- 查询metrics
- 示例查询:

  ```promql
  # 支付成功率
  rate(payment_requests_total{status="success"}[5m])
  
  # 库存预留失败率
  rate(inventory_reservations_total{status="failed"}[5m])
  
  # 通知发送延迟
  histogram_quantile(0.99, notification_processing_duration_bucket)
  ```

### Grafana (可视化仪表板)

- URL: <http://localhost:3000>
- 用户名/密码: admin/admin
- 预配置仪表板:
  - 服务性能概览
  - 支付系统监控
  - 库存管理监控
  - 通知系统监控

## 🧪 API 测试示例

### 1. 创建订单(完整流程)

```bash
# 创建订单
curl -X POST http://localhost:8004/orders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1001,
    "items": [
      {"product_id": "PROD-001", "quantity": 1, "price": 1299.99},
      {"product_id": "PROD-002", "quantity": 2, "price": 999.99}
    ]
  }'

# 响应示例:
# {
#   "order_id": "ORD-123456",
#   "user_id": 1001,
#   "status": "completed",
#   "total_amount": 3299.97,
#   "payment_id": "PAY-789012",
#   "reservation_id": "RSV-345678"
# }
```

### 2. 查询库存

```bash
# 查看单个商品库存
curl http://localhost:8002/inventory/PROD-001

# 查看所有库存
curl http://localhost:8002/inventory
```

### 3. 直接处理支付

```bash
# 创建支付
curl -X POST http://localhost:8001/payments \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ORD-123",
    "user_id": 1001,
    "amount": 99.99,
    "currency": "USD",
    "payment_method": "credit_card",
    "card_last4": "4242"
  }'

# 查询支付状态
curl http://localhost:8001/payments/PAY-789012

# 退款
curl -X POST http://localhost:8001/payments/PAY-789012/refund \
  -H "Content-Type: application/json" \
  -d '{
    "payment_id": "PAY-789012",
    "reason": "Customer request"
  }'
```

### 4. 库存操作

```bash
# 预留库存
curl -X POST http://localhost:8002/inventory/reserve \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "ORD-123",
    "items": [
      {"product_id": "PROD-001", "quantity": 2}
    ]
  }'

# 确认预留(扣减库存)
curl -X POST http://localhost:8002/inventory/commit \
  -H "Content-Type: application/json" \
  -d '{
    "reservation_id": "RSV-345678"
  }'

# 释放预留
curl -X POST http://localhost:8002/inventory/release \
  -H "Content-Type: application/json" \
  -d '{
    "reservation_id": "RSV-345678"
  }'
```

### 5. 发送通知

```bash
# 发送通知
curl -X POST http://localhost:8003/notifications \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": 1001,
    "event_type": "payment_success",
    "data": {
      "payment_id": "PAY-123",
      "order_id": "ORD-456",
      "amount": 99.99
    },
    "notification_types": ["email", "sms", "push"]
  }'

# 查询通知状态
curl http://localhost:8003/notifications/NOTIF-789012
```

## 🔍 追踪分析

### 完整订单追踪

在Jaeger UI中搜索服务 `order-service`,可以看到:

```text
order-service: POST /orders (200ms)
  ├─ user-service: GET /users/{id} (20ms)
  ├─ inventory-service: POST /inventory/reserve (45ms)
  │  ├─ check_availability (10ms)
  │  └─ reserve_inventory (35ms)
  ├─ payment-service: POST /payments (80ms)
  │  ├─ validate_payment (5ms)
  │  ├─ check_duplicate (3ms)
  │  ├─ payment_gateway.process (60ms)
  │  └─ notify_payment_success (12ms)
  │     └─ notification-service: POST /notifications (10ms)
  ├─ inventory-service: POST /inventory/commit (15ms)
  └─ notification-service: POST /notifications (10ms)
```

### 关键Span属性

每个服务都会自动添加:

- `service.name`: 服务名称
- `span.kind`: INTERNAL, SERVER, CLIENT
- `http.method`, `http.route`: HTTP请求信息
- 业务特定属性:
  - Payment: `payment.id`, `payment.amount`, `payment.method`
  - Inventory: `reservation.id`, `inventory.quantity`
  - Notification: `notification.type`, `notification.event_type`

## 📈 关键指标

### Payment Service Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `payment.requests.total` | Counter | 总支付请求数 |
| `payment.amount` | Histogram | 支付金额分布 |
| `payment.processing.duration` | Histogram | 支付处理时长 |
| `payment.failures.total` | Counter | 支付失败总数 |

### Inventory Service Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `inventory.checks.total` | Counter | 库存检查总数 |
| `inventory.reservations.total` | Counter | 库存预留总数 |
| `inventory.stock.level` | UpDownCounter | 当前库存水平 |
| `inventory.out_of_stock.total` | Counter | 缺货次数 |

### Notification Service Metrics

| Metric | Type | Description |
|--------|------|-------------|
| `notification.sent.total` | Counter | 已发送通知总数 |
| `notification.failures.total` | Counter | 通知失败总数 |
| `notification.processing.duration` | Histogram | 通知处理时长 |
| `notification.queue.size` | UpDownCounter | 通知队列大小 |

## 🎯 性能测试

### 负载测试

使用Apache Bench或wrk进行负载测试:

```bash
# 安装wrk
# macOS: brew install wrk
# Ubuntu: sudo apt-get install wrk

# 订单创建负载测试
wrk -t4 -c100 -d30s --latency \
  -s order_load.lua \
  http://localhost:8004/orders

# 结果分析在Jaeger和Prometheus中
```

### 预期性能

| 操作 | P50延迟 | P99延迟 | 吞吐量 |
|------|---------|---------|--------|
| 创建订单 | 150ms | 300ms | 100 req/s |
| 处理支付 | 80ms | 200ms | 200 req/s |
| 预留库存 | 40ms | 100ms | 500 req/s |
| 发送通知 | 100ms | 250ms | 300 req/s |

## 🛠️ 故障排查

### 常见问题

1. **服务无法启动**
   - 检查端口是否被占用
   - 查看Docker日志: `docker-compose logs <service-name>`

2. **追踪数据未显示在Jaeger**
   - 确认OTLP Collector运行正常
   - 检查服务环境变量`OTEL_EXPORTER_OTLP_ENDPOINT`

3. **支付总是失败**
   - 这是模拟的成功率(90%),属于正常行为
   - 调整`PaymentGateway.success_rate`参数

4. **库存预留失败**
   - 检查库存是否充足
   - 查看Inventory Service日志

### 日志查看

```bash
# 查看所有服务日志
docker-compose logs -f

# 查看特定服务日志
docker-compose logs -f payment-service

# 查看最近100行
docker-compose logs --tail=100 inventory-service
```

## 🔧 配置选项

### 环境变量

每个服务支持以下环境变量:

| Variable | Default | Description |
|----------|---------|-------------|
| `OTEL_SERVICE_NAME` | service-name | 服务名称 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | - | OTLP Collector地址 |
| `ENV` | development | 部署环境 |
| `PORT` | 800x | 服务端口 |

## 📚 学习要点

### 1. 分布式追踪

- W3C Trace Context传播
- Span父子关系
- 跨服务上下文传递

### 2. 错误处理

- 异常自动记录到Span
- 状态码设置
- 重试策略

### 3. 异步处理

- 后台任务追踪
- 消息队列模拟
- 通知异步发送

### 4. 事务一致性

- 两阶段库存扣减
- 补偿机制(退款、释放库存)
- 幂等性保证

## 🚀 扩展建议

1. **添加消息队列**
   - RabbitMQ or Kafka
   - 真实的异步消息处理

2. **添加数据库**
   - PostgreSQL for orders/payments
   - Redis for inventory cache

3. **添加API Gateway**
   - Kong or Nginx
   - 统一入口和认证

4. **实现服务发现**
   - Consul or Eureka
   - 动态服务注册

5. **添加断路器**
   - Hystrix模式
   - 服务降级

## 📞 技术支持

- **问题反馈**: [GitHub Issues](https://github.com/your-org/otlp-python/issues)
- **文档**: [完整文档](../../README.md)

---

**Made with ❤️ by OTLP Python Team**-

*最后更新: 2025-10-11*-
