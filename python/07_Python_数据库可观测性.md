# Python 数据库可观测性完整指南

> **目标**: SQL/NoSQL数据库的OpenTelemetry集成  
> **难度**: ⭐⭐ 中级  
> **最后更新**: 2025年10月10日

## 数据库追踪完整流程

```mermaid
sequenceDiagram
    participant App as Python应用
    participant ORM as SQLAlchemy/ORM
    participant Instrumentor as SQLAlchemyInstrumentor
    participant SDK as OpenTelemetry SDK
    participant DB as 数据库<br/>(PostgreSQL/MySQL)
    participant Backend as 追踪后端<br/>(Jaeger)
    
    Note over App,Backend: 1️⃣ 初始化阶段
    App->>Instrumentor: 插桩engine
    Instrumentor->>ORM: 拦截所有SQL操作
    
    Note over App,Backend: 2️⃣ 查询执行阶段
    App->>ORM: session.query(User)
    ORM->>Instrumentor: 触发hook
    Instrumentor->>SDK: 创建Span<br/>name: SELECT users
    
    SDK-->>SDK: 设置属性<br/>db.system: postgresql<br/>db.statement: SELECT...
    
    ORM->>DB: 执行SQL
    Note over DB: SELECT * FROM users<br/>WHERE id = 1
    
    DB-->>ORM: 返回结果
    ORM-->>App: 返回User对象
    
    Instrumentor->>SDK: Span.end()
    SDK-->>SDK: 记录duration
    
    Note over App,Backend: 3️⃣ 导出阶段
    SDK->>Backend: BatchSpanProcessor<br/>导出Span
    Backend-->>Backend: 存储追踪数据
    
    Note over App,Backend: 4️⃣ 性能分析
    Backend-->>Backend: 分析慢查询<br/>识别N+1问题<br/>统计查询次数
    
    style App fill:#e1f5ff
    style Instrumentor fill:#ffe1e1
    style SDK fill:#fff4e1
    style DB fill:#e1ffe1
    style Backend fill:#f0e1ff
```

**追踪流程说明**:

1. **初始化**: 使用Instrumentor插桩数据库引擎
2. **查询拦截**: 自动拦截所有SQL操作
3. **Span创建**: 自动创建包含详细信息的Span
4. **属性设置**: 记录db.system、db.statement等
5. **数据导出**: 批量导出到追踪后端
6. **性能分析**: 识别慢查询和性能瓶颈

---

## PostgreSQL/MySQL (SQLAlchemy)

### 自动插桩

```python
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from sqlalchemy import create_engine, text

# PostgreSQL
engine = create_engine("postgresql://user:pass@localhost:5432/mydb")

# 插桩engine
SQLAlchemyInstrumentor().instrument(
    engine=engine,
    enable_commenter=True,  # SQL注释中添加trace信息
)

# 所有查询自动追踪
with engine.connect() as conn:
    result = conn.execute(text("SELECT * FROM users WHERE id = :id"), {"id": 1})
    # 自动创建Span:
    # - name: "SELECT users"
    # - db.system: postgresql
    # - db.statement: SELECT * FROM users WHERE id = ?
    # - db.name: mydb
    # - net.peer.name: localhost
    # - net.peer.port: 5432
```

### ORM集成

```python
from sqlalchemy.orm import sessionmaker, Session

SessionLocal = sessionmaker(bind=engine)

def get_user(user_id: int):
    """ORM查询自动追踪"""
    with SessionLocal() as session:
        # SELECT自动追踪
        user = session.query(User).filter(User.id == user_id).first()
        
        # UPDATE自动追踪
        user.name = "New Name"
        session.commit()
        
        return user
```

## Redis

### 基本操作追踪

```python
from opentelemetry.instrumentation.redis import RedisInstrumentor
import redis

# 自动插桩
RedisInstrumentor().instrument()

r = redis.Redis(host='localhost', port=6379, db=0)

# 所有操作自动追踪
r.set('key', 'value')        # Span: SET
r.get('key')                 # Span: GET
r.hset('hash', 'field', 'v') # Span: HSET
r.lpush('list', 'item')      # Span: LPUSH

# Pipeline追踪
pipe = r.pipeline()
pipe.set('k1', 'v1')
pipe.set('k2', 'v2')
pipe.execute()  # 批量操作单个Span
```

### Redis集群

```python
from redis.cluster import RedisCluster

# Redis集群自动追踪
cluster = RedisCluster(host='localhost', port=7000)
RedisInstrumentor().instrument()

cluster.set('key', 'value')  # 自动追踪到正确节点
```

## MongoDB

### PyMongo插桩

```python
from opentelemetry.instrumentation.pymongo import PymongoInstrumentor
from pymongo import MongoClient

# 自动插桩
PymongoInstrumentor().instrument()

client = MongoClient('mongodb://localhost:27017/')
db = client['mydb']
collection = db['users']

# MongoDB操作自动追踪
collection.insert_one({"name": "Alice"})
# Span: insert mydb.users

collection.find({"name": "Alice"})
# Span: find mydb.users

collection.update_one({"name": "Alice"}, {"$set": {"age": 30}})
# Span: update mydb.users
```

## 最佳实践

### 慢查询检测

```python
from opentelemetry import trace
import time

tracer = trace.get_tracer(__name__)

def execute_query_with_monitoring(query, threshold_ms=100):
    """慢查询检测"""
    with tracer.start_as_current_span("database_query") as span:
        span.set_attribute("db.statement", query)
        
        start = time.perf_counter()
        result = execute(query)
        duration_ms = (time.perf_counter() - start) * 1000
        
        span.set_attribute("db.duration_ms", duration_ms)
        
        if duration_ms > threshold_ms:
            span.add_event("slow_query", {
                "threshold_ms": threshold_ms,
                "actual_ms": duration_ms
            })
        
        return result
```

### 连接池监控

```python
from opentelemetry import metrics

meter = metrics.get_meter(__name__)

# 连接池指标
pool_size_gauge = meter.create_observable_gauge(
    "db.client.connections.pool_size",
    callbacks=[lambda: [(engine.pool.size(), {"pool": "main"})]],
    unit="1"
)

pool_active_gauge = meter.create_observable_gauge(
    "db.client.connections.active",
    callbacks=[lambda: [(engine.pool.checkedout(), {"pool": "main"})]],
    unit="1"
)
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
