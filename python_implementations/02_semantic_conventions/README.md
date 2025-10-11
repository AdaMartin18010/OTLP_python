# 语义约定 (Semantic Conventions) - Python实现

> **对应文档**: `标准深度梳理_2025_10/02_语义约定/`  
> **状态**: ✅ 核心示例完成  
> **难度**: ⭐⭐⭐ (中高级)

---

## 📋 概述

本目录提供OpenTelemetry语义约定的Python实现示例,确保遥测数据的一致性和互操作性。

语义约定定义了:

- ✅ **标准化属性名**: 统一的键名规范
- ✅ **数据类型**: 明确的类型定义
- ✅ **命名规范**: 一致的命名模式
- ✅ **值范围**: 允许的值和格式

---

## 🎯 为什么需要语义约定?

### 问题

不同团队使用不同的属性名:

```python
# 团队A
span.set_attribute("httpMethod", "GET")

# 团队B
span.set_attribute("http_method", "GET")

# 团队C
span.set_attribute("method", "GET")
```

### 解决方案

使用统一的语义约定:

```python
from opentelemetry.semconv.trace import SpanAttributes

span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
```

### 好处

- ✅ **一致性**: 所有服务使用相同的属性名
- ✅ **互操作性**: 不同工具能理解数据
- ✅ **可查询性**: 便于过滤和聚合
- ✅ **文档化**: 明确的含义定义

---

## 📂 目录结构

```text
02_semantic_conventions/
├── README.md                          # 本文件
├── http/                              # HTTP语义约定
│   ├── client_example.py              # HTTP客户端示例
│   └── server_example.py              # HTTP服务器示例 (规划中)
├── database/                          # 数据库语义约定
│   ├── sql_example.py                 # SQL数据库示例
│   └── nosql_example.py               # NoSQL示例 (规划中)
├── messaging/                         # 消息队列语义约定 (规划中)
│   ├── kafka_example.py
│   └── rabbitmq_example.py
├── rpc/                               # RPC语义约定 (规划中)
│   └── grpc_example.py
└── resource/                          # 资源属性 (规划中)
    └── resource_detection.py
```

---

## 🚀 快速开始

### 1. HTTP客户端追踪

```bash
python http/client_example.py
```

**输出**: 展示HTTP请求的完整语义约定属性

### 2. 数据库追踪

```bash
python database/sql_example.py
```

**输出**: 展示SQL操作的完整语义约定属性

---

## 📖 核心语义约定

### 1. HTTP语义约定

#### 客户端属性

```python
from opentelemetry.semconv.trace import SpanAttributes

# 基础属性
span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
span.set_attribute(SpanAttributes.HTTP_URL, "https://api.example.com/users")
span.set_attribute(SpanAttributes.HTTP_SCHEME, "https")
span.set_attribute(SpanAttributes.HTTP_HOST, "api.example.com")
span.set_attribute(SpanAttributes.HTTP_TARGET, "/users")

# 网络属性
span.set_attribute(SpanAttributes.NET_PEER_NAME, "api.example.com")
span.set_attribute(SpanAttributes.NET_PEER_PORT, 443)
span.set_attribute(SpanAttributes.NET_PEER_IP, "1.2.3.4")

# 响应属性
span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, 200)
span.set_attribute("http.response_content_length", 1234)

# 用户代理
span.set_attribute(SpanAttributes.HTTP_USER_AGENT, "Python/3.12")
```

#### 服务器属性

```python
# 服务器基础属性
span.set_attribute(SpanAttributes.HTTP_METHOD, "POST")
span.set_attribute(SpanAttributes.HTTP_TARGET, "/api/orders")
span.set_attribute(SpanAttributes.HTTP_SCHEME, "https")
span.set_attribute(SpanAttributes.HTTP_HOST, "shop.example.com")
span.set_attribute(SpanAttributes.HTTP_SERVER_NAME, "shop.example.com")

# 客户端信息
span.set_attribute(SpanAttributes.NET_PEER_IP, "192.168.1.100")
span.set_attribute(SpanAttributes.NET_PEER_PORT, 54321)

# 路由信息
span.set_attribute(SpanAttributes.HTTP_ROUTE, "/api/orders/{order_id}")
span.set_attribute("http.request.path_params", {"order_id": "123"})
```

### 2. 数据库语义约定

#### SQL数据库

```python
from opentelemetry.semconv.trace import SpanAttributes

# 基础属性
span.set_attribute(SpanAttributes.DB_SYSTEM, "postgresql")
span.set_attribute(SpanAttributes.DB_NAME, "mydb")
span.set_attribute(SpanAttributes.DB_USER, "appuser")

# SQL语句
span.set_attribute(SpanAttributes.DB_STATEMENT, 
    "SELECT * FROM users WHERE id = $1")
span.set_attribute(SpanAttributes.DB_OPERATION, "SELECT")
span.set_attribute(SpanAttributes.DB_SQL_TABLE, "users")

# 连接信息
span.set_attribute(SpanAttributes.DB_CONNECTION_STRING,
    "postgresql://localhost:5432/mydb")

# 结果信息
span.set_attribute("db.rows_returned", 10)
span.set_attribute("db.rows_affected", 5)
```

#### NoSQL数据库

```python
# MongoDB示例
span.set_attribute(SpanAttributes.DB_SYSTEM, "mongodb")
span.set_attribute(SpanAttributes.DB_NAME, "mydb")
span.set_attribute(SpanAttributes.DB_MONGODB_COLLECTION, "users")
span.set_attribute(SpanAttributes.DB_OPERATION, "find")
span.set_attribute(SpanAttributes.DB_STATEMENT, 
    '{"username": "john"}')

# Redis示例
span.set_attribute(SpanAttributes.DB_SYSTEM, "redis")
span.set_attribute(SpanAttributes.DB_OPERATION, "GET")
span.set_attribute(SpanAttributes.DB_STATEMENT, "GET user:123")
span.set_attribute("db.redis.database_index", 0)
```

### 3. 消息队列语义约定

```python
from opentelemetry.semconv.trace import SpanAttributes

# Kafka
span.set_attribute(SpanAttributes.MESSAGING_SYSTEM, "kafka")
span.set_attribute(SpanAttributes.MESSAGING_DESTINATION, "orders")
span.set_attribute(SpanAttributes.MESSAGING_OPERATION, "publish")
span.set_attribute(SpanAttributes.MESSAGING_MESSAGE_ID, "msg-123")
span.set_attribute("messaging.kafka.partition", 0)
span.set_attribute("messaging.kafka.message_offset", 12345)

# RabbitMQ
span.set_attribute(SpanAttributes.MESSAGING_SYSTEM, "rabbitmq")
span.set_attribute(SpanAttributes.MESSAGING_DESTINATION, "order_queue")
span.set_attribute("messaging.rabbitmq.routing_key", "order.created")
```

### 4. RPC语义约定

```python
from opentelemetry.semconv.trace import SpanAttributes

# gRPC
span.set_attribute(SpanAttributes.RPC_SYSTEM, "grpc")
span.set_attribute(SpanAttributes.RPC_SERVICE, "UserService")
span.set_attribute(SpanAttributes.RPC_METHOD, "GetUser")
span.set_attribute(SpanAttributes.RPC_GRPC_STATUS_CODE, 0)

# 网络信息
span.set_attribute(SpanAttributes.NET_PEER_NAME, "backend.example.com")
span.set_attribute(SpanAttributes.NET_PEER_PORT, 50051)
```

### 5. 资源属性

```python
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.sdk.resources import Resource

resource = Resource.create({
    # 服务标识
    ResourceAttributes.SERVICE_NAME: "order-service",
    ResourceAttributes.SERVICE_VERSION: "1.0.0",
    ResourceAttributes.SERVICE_NAMESPACE: "production",
    ResourceAttributes.SERVICE_INSTANCE_ID: "pod-12345",
    
    # 部署信息
    ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "production",
    
    # 主机信息
    ResourceAttributes.HOST_NAME: "node-1",
    ResourceAttributes.HOST_ID: "i-1234567890abcdef0",
    ResourceAttributes.HOST_TYPE: "t3.xlarge",
    
    # 容器信息
    ResourceAttributes.CONTAINER_NAME: "order-service-container",
    ResourceAttributes.CONTAINER_ID: "abc123def456",
    ResourceAttributes.CONTAINER_IMAGE_NAME: "order-service",
    ResourceAttributes.CONTAINER_IMAGE_TAG: "v1.0.0",
    
    # Kubernetes
    ResourceAttributes.K8S_CLUSTER_NAME: "prod-cluster",
    ResourceAttributes.K8S_NAMESPACE_NAME: "default",
    ResourceAttributes.K8S_POD_NAME: "order-service-7d9f6c8b5-xhz4k",
    ResourceAttributes.K8S_DEPLOYMENT_NAME: "order-service",
    
    # 云平台
    ResourceAttributes.CLOUD_PROVIDER: "aws",
    ResourceAttributes.CLOUD_REGION: "us-east-1",
    ResourceAttributes.CLOUD_AVAILABILITY_ZONE: "us-east-1a",
})
```

---

## 🎯 最佳实践

### 1. 始终使用常量

❌ **错误**:

```python
span.set_attribute("http.method", "GET")
```

✅ **正确**:

```python
from opentelemetry.semconv.trace import SpanAttributes
span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
```

### 2. 设置适当的Span类型

```python
from opentelemetry.trace import SpanKind

# HTTP客户端
with tracer.start_as_current_span("http-request", kind=SpanKind.CLIENT):
    pass

# HTTP服务器
with tracer.start_as_current_span("http-handler", kind=SpanKind.SERVER):
    pass

# 数据库客户端
with tracer.start_as_current_span("db-query", kind=SpanKind.CLIENT):
    pass

# 消息生产者
with tracer.start_as_current_span("message-send", kind=SpanKind.PRODUCER):
    pass

# 消息消费者
with tracer.start_as_current_span("message-process", kind=SpanKind.CONSUMER):
    pass
```

### 3. 记录重要的业务属性

```python
# 除了标准语义约定,也记录业务属性
span.set_attribute("user.id", "user-123")
span.set_attribute("order.id", "order-456")
span.set_attribute("product.category", "electronics")
span.set_attribute("payment.method", "credit_card")
```

### 4. 注意敏感数据

❌ **不要**记录敏感信息:

```python
# 危险!
span.set_attribute("user.password", "secret")
span.set_attribute("credit_card.number", "4111111111111111")
```

✅ **改为**记录非敏感标识:

```python
span.set_attribute("user.id", "user-123")
span.set_attribute("payment.method", "credit_card")
span.set_attribute("credit_card.last4", "1111")
```

### 5. 保持属性简洁

❌ **避免**:

```python
span.set_attribute("response.body", huge_json_string)  # 太大
span.set_attribute("db.result.all_data", all_records)  # 太多
```

✅ **改为**:

```python
span.set_attribute("response.size", len(response_body))
span.set_attribute("db.rows_returned", len(records))
```

---

## 📊 属性命名规范

### 命名空间

- `http.*`: HTTP相关属性
- `db.*`: 数据库相关属性
- `messaging.*`: 消息队列相关属性
- `rpc.*`: RPC相关属性
- `net.*`: 网络相关属性
- `peer.*`: 对等方相关属性

### 命名约定

- 使用小写和点分隔: `http.method`
- 使用下划线连接: `http.status_code`
- 避免缩写: `database` 而不是 `db` (除非是标准缩写)

---

## 🔗 相关资源

### 官方文档

- [Semantic Conventions Specification](https://github.com/open-telemetry/semantic-conventions)
- [Python Semantic Conventions](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.html#semantic-conventions)

### 本项目

- [HTTP客户端示例](./http/client_example.py)
- [数据库示例](./database/sql_example.py)
- [微服务实战](../06_use_cases/01_microservices_ecommerce/)

---

**最后更新**: 2025年10月10日  
**作者**: OTLP Python实现团队  
**状态**: ✅ 核心示例完成,持续扩展中
