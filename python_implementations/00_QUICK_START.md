# OTLP Python实现 - 5分钟快速开始 🚀

> **最快的方式**: 从零到运行完整的分布式追踪系统  
> **时间**: 5-10分钟  
> **难度**: ⭐ (适合所有人)

---

## 🎯 你将获得什么

完成本指南后，你将拥有:

✅ 一个完整的微服务电商系统  
✅ OpenTelemetry分布式追踪  
✅ Jaeger UI可视化  
✅ PostgreSQL + Redis + Kafka  
✅ 可以直接修改和学习的生产级代码

---

## 📋 前置要求

```bash
# 1. Python 3.11+
python --version  # 应该显示 3.11 或更高

# 2. Docker 和 Docker Compose
docker --version
docker-compose --version

# 3. Git (可选,用于克隆)
git --version
```

---

## ⚡ 方法1: 最简单 - 使用Docker Compose

### 步骤1: 下载项目

```bash
# 克隆仓库 (如果你已经有了,跳过这步)
git clone <repository-url>
cd python_implementations/06_use_cases/01_microservices_ecommerce
```

### 步骤2: 一键启动所有服务

```bash
# 启动所有服务 (PostgreSQL, Redis, Kafka, OTLP Collector, Jaeger, 微服务)
docker-compose up -d

# 等待所有服务就绪 (大约30-60秒)
docker-compose ps
```

### 步骤3: 测试系统

```bash
# 创建一个订单
curl -X POST http://localhost:8001/orders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user-123",
    "items": [
      {"product_id": "prod-001", "quantity": 2, "price": 99.99},
      {"product_id": "prod-002", "quantity": 1, "price": 149.99}
    ]
  }'
```

### 步骤4: 查看Trace

1. 打开浏览器: <http://localhost:16686>
2. 在 "Service" 下拉框选择 `order-service`
3. 点击 "Find Traces"
4. 选择一个Trace查看完整调用链

**你应该看到**:

- order-service → inventory-service (检查库存)
- order-service → payment-service (处理支付)
- order-service → PostgreSQL (保存订单)
- order-service → Redis (缓存)
- order-service → Kafka (发送通知)

---

## ⚡ 方法2: 本地运行 (更适合开发和学习)

### 步骤1: 安装依赖

```bash
cd python_implementations

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Linux/macOS
# 或
venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 步骤2: 启动基础设施

```bash
cd 06_use_cases/01_microservices_ecommerce

# 只启动基础设施 (PostgreSQL, Redis, Kafka, Collector, Jaeger)
docker-compose up -d postgres redis kafka otel-collector jaeger

# 等待服务就绪
sleep 30
```

### 步骤3: 初始化数据库

```bash
# 运行数据库初始化脚本
python scripts/init_db.py
```

### 步骤4: 启动微服务

```bash
# 打开4个终端,分别运行:

# 终端1: 订单服务
cd services
python order_service.py

# 终端2: 支付服务
python payment_service.py

# 终端3: 库存服务
python inventory_service.py

# 终端4: 通知服务
python notification_service.py
```

### 步骤5: 测试

```bash
# 创建订单 (同方法1)
curl -X POST http://localhost:8001/orders \
  -H "Content-Type: application/json" \
  -d '{
    "user_id": "user-123",
    "items": [{"product_id": "prod-001", "quantity": 2, "price": 99.99}]
  }'

# 查询订单
curl http://localhost:8001/orders/<order_id>
```

---

## 📊 访问UI和监控

### Jaeger Tracing UI

- **URL**: <http://localhost:16686>
- **用途**: 查看分布式追踪、性能分析

### Grafana (可选)

- **URL**: <http://localhost:3000>
- **用户名**: admin
- **密码**: admin
- **用途**: 可视化Metrics和Logs

### Prometheus (可选)

- **URL**: <http://localhost:9090>
- **用途**: 查询Metrics

---

## 🎓 下一步学习

### 1. 理解代码结构

```bash
# 查看订单服务的实现
cat services/order_service.py

# 重点关注:
# - OpenTelemetry初始化 (init_telemetry函数)
# - 自动埋点 (FastAPIInstrumentor, HTTPXClientInstrumentor)
# - 手动Span创建 (tracer.start_as_current_span)
# - Span属性设置 (span.set_attribute)
# - 异常记录 (span.record_exception)
```

### 2. 修改代码实验

```python
# 在 order_service.py 的 create_order 函数中添加自定义Span

with tracer.start_as_current_span("my-custom-operation") as span:
    span.set_attribute("my.attribute", "hello")
    span.add_event("Something happened")
    time.sleep(0.1)  # 模拟操作
```

保存并重启服务，再次创建订单，你会在Jaeger中看到新的Span！

### 3. 深入学习文档

```bash
# 阅读核心协议实现
cat 01_core_protocol/README.md
cat 01_core_protocol/grpc_transport/client.py

# 阅读语义约定示例
cat 02_semantic_conventions/http/client.py

# 查看完整案例
cat 06_use_cases/01_microservices_ecommerce/README.md
```

### 4. 运行测试

```bash
# 运行单元测试
pytest 12_testing/unit/

# 运行集成测试
pytest 12_testing/integration/

# 运行性能测试
python 12_testing/performance/benchmark.py
```

---

## 🐛 常见问题

### Q1: Docker启动失败

```bash
# 检查端口是否被占用
netstat -an | grep 4317
netstat -an | grep 16686

# 停止并重新启动
docker-compose down
docker-compose up -d
```

### Q2: 创建订单失败

```bash
# 查看服务日志
docker-compose logs -f order-service

# 检查数据库连接
docker-compose exec postgres psql -U postgres -d ecommerce -c "\dt"

# 检查Collector状态
docker-compose logs -f otel-collector
```

### Q3: Jaeger中看不到Trace

```bash
# 1. 确认服务正在发送数据
docker-compose logs -f order-service | grep "Span"

# 2. 检查Collector是否接收到数据
docker-compose logs -f otel-collector | grep "Exporting"

# 3. 确认Jaeger正在运行
curl http://localhost:16686
```

### Q4: 本地运行时连接失败

```bash
# 确保使用正确的主机名
# Docker内: service-name (如 postgres, redis)
# 本地: localhost

# 设置环境变量 (本地运行时)
export POSTGRES_HOST=localhost
export REDIS_URL=redis://localhost:6379
export KAFKA_BOOTSTRAP_SERVERS=localhost:19092
export OTLP_ENDPOINT=localhost:4317
```

---

## 🎉 成功

如果你看到了Jaeger UI中的Trace，恭喜你已经成功搭建了一个完整的可观测性系统！

### 现在你可以

✅ 修改服务代码，添加更多Span和属性  
✅ 查看不同服务之间的调用关系  
✅ 分析性能瓶颈  
✅ 学习分布式追踪最佳实践  
✅ 准备用于自己的项目

---

## 📚 更多资源

- **完整文档**: [README.md](./README.md)
- **API参考**: [docs/api_reference.md](./docs/api_reference.md)
- **最佳实践**: [docs/best_practices.md](./docs/best_practices.md)
- **故障排查**: [docs/troubleshooting.md](./docs/troubleshooting.md)
- **标准深度梳理**: [../../标准深度梳理_2025_10/](../../标准深度梳理_2025_10/)

---

## 💬 需要帮助?

- 查看[故障排查文档](./docs/troubleshooting.md)
- 提交[GitHub Issue](https://github.com/your-repo/issues)
- 加入[Slack讨论](https://cloud-native.slack.com/)

---

**最后更新**: 2025年10月10日  
**作者**: OTLP Python实现团队  
**预计完成时间**: 5-10分钟 ⚡
