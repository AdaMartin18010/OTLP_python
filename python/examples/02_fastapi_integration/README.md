# FastAPI完整集成示例 🚀

> **学习目标**: 掌握FastAPI + SQLAlchemy + Redis的OpenTelemetry完整集成  
> **预计时间**: 30-45分钟  
> **难度**: ⭐⭐⭐ 中高级

---

## 📖 示例说明

这是一个生产级的FastAPI应用示例,展示了:

- ✅ FastAPI Web框架的完整追踪
- ✅ SQLAlchemy ORM数据库追踪
- ✅ Redis缓存追踪
- ✅ HTTP客户端请求追踪
- ✅ 自定义Span和属性
- ✅ 分布式追踪Context传播
- ✅ 异步编程追踪

---

## 🏗️ 项目架构

```mermaid
flowchart TB
    subgraph "FastAPI应用"
        API[FastAPI Application]
        Router[API Routes<br/>/users, /posts]
        Service[Service Layer<br/>业务逻辑]
    end
    
    subgraph "数据层"
        Cache[Redis Cache<br/>缓存层]
        DB[(SQLite Database<br/>数据存储)]
    end
    
    subgraph "外部服务"
        ExtAPI[External API<br/>httpx请求]
    end
    
    subgraph "OpenTelemetry"
        Instrumentor[自动插桩<br/>FastAPI/SQLAlchemy/Redis/httpx]
        Tracer[手动追踪<br/>自定义Span]
        Exporter[OTLP Exporter<br/>导出到Jaeger]
    end
    
    API --> Router
    Router --> Service
    Service --> Cache
    Service --> DB
    Service --> ExtAPI
    
    API -.->|自动插桩| Instrumentor
    Service -.->|手动追踪| Tracer
    Instrumentor --> Exporter
    Tracer --> Exporter
    
    style API fill:#e1f5ff
    style Service fill:#ffe1e1
    style Cache fill:#fff4e1
    style DB fill:#e1ffe1
    style Instrumentor fill:#f0e1ff
```

---

## 📁 项目结构

```text
02_fastapi_integration/
├── README.md              # 本文件
├── requirements.txt       # Python依赖
├── docker-compose.yml     # Jaeger + Redis + PostgreSQL
├── main.py                # FastAPI应用主文件
├── models.py              # SQLAlchemy数据模型
├── database.py            # 数据库配置
├── tracing.py             # OpenTelemetry配置
└── .env.example           # 环境变量示例
```

---

## 🚀 快速开始

### 1. 安装依赖

```bash
cd examples/02_fastapi_integration
pip install -r requirements.txt
```

### 2. 启动后端服务 (Jaeger + Redis)

```bash
docker-compose up -d
```

等待服务启动 (约10秒):

- Jaeger UI: <http://localhost:16686>
- Redis: localhost:6379

### 3. 初始化数据库

```bash
python -c "from database import init_db; init_db()"
```

### 4. 启动FastAPI应用

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 5. 访问应用

- **API文档**: <http://localhost:8000/docs> (Swagger UI)
- **健康检查**: <http://localhost:8000/health>

### 6. 测试API

```bash
# 创建用户
curl -X POST "http://localhost:8000/users/" \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "alice@example.com"}'

# 获取用户 (有缓存)
curl "http://localhost:8000/users/1"

# 获取用户 (从缓存读取)
curl "http://localhost:8000/users/1"

# 创建文章
curl -X POST "http://localhost:8000/posts/" \
  -H "Content-Type: application/json" \
  -d '{"title": "My First Post", "content": "Hello World", "user_id": 1}'

# 获取文章列表
curl "http://localhost:8000/posts/"
```

### 7. 查看追踪数据

打开 Jaeger UI: <http://localhost:16686>

- 选择 Service: `fastapi-otlp-demo`
- 点击 "Find Traces"
- 查看完整的追踪链路

---

## 🎯 关键学习点

### 1. 自动插桩 vs 手动追踪

```python
# 自动插桩 (tracing.py)
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor

FastAPIInstrumentor.instrument_app(app)      # 自动追踪所有HTTP请求
SQLAlchemyInstrumentor().instrument(engine)  # 自动追踪所有SQL查询
RedisInstrumentor().instrument()             # 自动追踪所有Redis操作

# 手动追踪 (main.py)
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("custom_operation") as span:
    span.set_attribute("user.id", user_id)
    # 自定义业务逻辑
```

---

### 2. 缓存策略追踪

查看 `main.py` 中的 `get_user` 函数:

```python
@app.get("/users/{user_id}")
async def get_user(user_id: int, db: Session = Depends(get_db)):
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 1. 检查Redis缓存
    with tracer.start_as_current_span("check_cache"):
        cached = redis_client.get(f"user:{user_id}")
        if cached:
            span.add_event("cache_hit")  # 记录缓存命中
            return json.loads(cached)
    
    span.add_event("cache_miss")  # 记录缓存未命中
    
    # 2. 查询数据库
    with tracer.start_as_current_span("query_database"):
        user = db.query(User).filter(User.id == user_id).first()
    
    # 3. 写入缓存
    with tracer.start_as_current_span("update_cache"):
        redis_client.setex(f"user:{user_id}", 3600, json.dumps(user_dict))
    
    return user_dict
```

**追踪效果**:

- 🔍 清晰看到缓存命中/未命中
- 🔍 数据库查询耗时
- 🔍 缓存写入耗时
- 🔍 完整的性能瓶颈分析

---

### 3. 数据库查询追踪

SQLAlchemy自动追踪包含:

- `db.system`: `sqlite` (或 `postgresql`)
- `db.statement`: 完整的SQL语句
- `db.operation`: `SELECT`, `INSERT`, `UPDATE`, `DELETE`
- `db.rows_affected`: 受影响的行数

**在Jaeger中查看**:

```text
Span: SELECT users
├─ db.system: sqlite
├─ db.statement: SELECT * FROM users WHERE id = ?
├─ db.operation: SELECT
└─ duration: 2.3ms
```

---

### 4. HTTP客户端追踪

查看 `fetch_external_data` 函数:

```python
import httpx
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor

HTTPXClientInstrumentor().instrument()

async def fetch_external_data(url: str):
    with tracer.start_as_current_span("external_api_call") as span:
        span.set_attribute("http.url", url)
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url)
            # Context自动传播到外部服务 (traceparent header)
            span.set_attribute("http.status_code", response.status_code)
            
        return response.json()
```

**分布式追踪**: 如果外部服务也支持OpenTelemetry,你会看到完整的跨服务追踪链!

---

### 5. 异步编程追踪

```python
@app.get("/users/{user_id}/dashboard")
async def get_user_dashboard(user_id: int, db: Session = Depends(get_db)):
    """并行获取用户仪表板数据"""
    with tracer.start_as_current_span("get_dashboard"):
        # Context自动传播到所有并行任务
        user, posts, stats = await asyncio.gather(
            fetch_user(user_id, db),
            fetch_user_posts(user_id, db),
            fetch_user_stats(user_id)
        )
        
        return {
            "user": user,
            "posts": posts,
            "stats": stats
        }
```

**追踪效果**:

```text
Span: get_dashboard (10ms)
├─ fetch_user (3ms) ─ 并行
├─ fetch_user_posts (5ms) ─ 并行
└─ fetch_user_stats (4ms) ─ 并行
```

---

## 📊 追踪数据分析

### 典型请求的Span树

```text
GET /users/1
├─ HTTP GET /users/1 [FastAPI自动]
│  ├─ check_cache [手动Span]
│  │  └─ Redis GET [Redis自动]
│  ├─ cache_miss [Event]
│  ├─ query_database [手动Span]
│  │  └─ SELECT users [SQLAlchemy自动]
│  └─ update_cache [手动Span]
│     └─ Redis SETEX [Redis自动]
└─ Total: ~15ms
```

### 性能指标

通过Jaeger UI可以分析:

- ✅ **缓存命中率**: cache_hit events / total requests
- ✅ **数据库查询时间**: SELECT span duration
- ✅ **Redis操作时间**: Redis span duration
- ✅ **总响应时间**: 根Span duration

---

## 🐛 故障排查

### 问题1: 看不到追踪数据

**检查清单**:

```bash
# 1. Jaeger是否运行
docker ps | grep jaeger

# 2. 应用是否正确配置
curl http://localhost:8000/health
# 应返回: {"status": "healthy", "tracing": "enabled"}

# 3. 查看应用日志
# 应看到: "Initializing OpenTelemetry..."
```

---

### 问题2: Redis连接失败

```bash
# 1. 检查Redis是否运行
docker ps | grep redis

# 2. 测试Redis连接
docker exec -it redis redis-cli ping
# 应返回: PONG

# 3. 检查环境变量
echo $REDIS_HOST  # 应为 localhost
echo $REDIS_PORT  # 应为 6379
```

---

### 问题3: 数据库初始化失败

```bash
# 删除旧数据库
rm -f fastapi_demo.db

# 重新初始化
python -c "from database import init_db; init_db()"

# 验证
sqlite3 fastapi_demo.db "SELECT COUNT(*) FROM users;"
```

---

## 🎓 进阶实验

### 实验1: 添加慢查询检测

修改 `database.py`:

```python
from opentelemetry import trace
import time

def slow_query_detector(query):
    span = trace.get_current_span()
    start = time.perf_counter()
    
    result = execute_query(query)
    
    duration_ms = (time.perf_counter() - start) * 1000
    span.set_attribute("db.duration_ms", duration_ms)
    
    if duration_ms > 100:  # 慢查询阈值
        span.add_event("slow_query", {
            "threshold_ms": 100,
            "actual_ms": duration_ms
        })
    
    return result
```

---

### 实验2: 添加错误追踪

修改 `main.py`:

```python
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

@app.get("/users/{user_id}")
async def get_user(user_id: int):
    span = trace.get_current_span()
    
    try:
        user = fetch_user(user_id)
        if not user:
            span.set_status(Status(StatusCode.ERROR, "User not found"))
            raise HTTPException(status_code=404, detail="User not found")
        
        return user
    except Exception as e:
        span.set_status(Status(StatusCode.ERROR, str(e)))
        span.record_exception(e)
        raise
```

---

### 实验3: 添加自定义指标

修改 `main.py`:

```python
from opentelemetry import metrics

meter = metrics.get_meter(__name__)

# 创建指标
request_counter = meter.create_counter(
    "api.requests.total",
    description="Total API requests"
)

cache_hit_counter = meter.create_counter(
    "cache.hits.total",
    description="Total cache hits"
)

@app.get("/users/{user_id}")
async def get_user(user_id: int):
    request_counter.add(1, {"endpoint": "/users"})
    
    if cached:
        cache_hit_counter.add(1, {"cache": "user"})
    
    return user
```

---

## 📈 性能对比

### 无OpenTelemetry

```text
请求延迟: ~10ms
CPU使用: 5%
内存使用: 50MB
```

### 有OpenTelemetry (推荐配置)

```text
请求延迟: ~11ms (+10%)
CPU使用: 6% (+20%)
内存使用: 55MB (+10%)

性能影响: 可接受 ✅
价值收益: 巨大 🚀
```

### 生产环境建议

```python
# 使用采样降低开销
from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

# 10%采样
sampler = TraceIdRatioBased(0.1)
provider = TracerProvider(sampler=sampler)
```

**效果**: 性能影响降低到 <1%,同时保留足够的追踪数据

---

## 🎯 学习检查清单

完成这个示例后,你应该能够:

- [ ] 理解FastAPI自动插桩的工作原理
- [ ] 掌握SQLAlchemy数据库追踪
- [ ] 掌握Redis缓存追踪
- [ ] 理解手动Span的创建和使用
- [ ] 掌握Span属性和事件的添加
- [ ] 理解分布式追踪Context传播
- [ ] 掌握异步编程的追踪
- [ ] 能够在Jaeger中分析追踪数据
- [ ] 能够诊断性能瓶颈
- [ ] 能够在生产环境中部署OpenTelemetry

---

## 🔗 相关资源

- [FastAPI官方文档](https://fastapi.tiangolo.com/)
- [OpenTelemetry Python文档](https://opentelemetry-python.readthedocs.io/)
- [Jaeger文档](https://www.jaegertracing.io/docs/)
- [SQLAlchemy文档](https://docs.sqlalchemy.org/)

---

## 🎉 恭喜

你已经完成了一个生产级的OpenTelemetry集成示例!

**下一步**:

1. 尝试修改代码,添加更多自定义追踪
2. 在Jaeger中分析性能瓶颈
3. 将这个示例应用到你的实际项目中

**需要帮助?** 查看 [附录B_故障排查手册](../../附录B_故障排查手册.md)

---

**文档版本**: v1.0.0  
**最后更新**: 2025年10月10日  
**作者**: Python OTLP文档项目组
