# Python 框架集成完整指南

> **目标**: FastAPI/Django/Flask等主流框架的OpenTelemetry集成  
> **难度**: ⭐⭐ 中级  
> **最后更新**: 2025年10月10日

## 集成决策流程图

```mermaid
flowchart TB
    Start([选择Python框架])
    
    Start --> WebFramework{Web框架?}
    
    WebFramework -->|FastAPI| FastAPI[FastAPI]
    WebFramework -->|Django| Django[Django]
    WebFramework -->|Flask| Flask[Flask]
    WebFramework -->|其他| Other[其他框架]
    
    FastAPI --> FastAPIAuto[自动插桩<br/>FastAPIInstrumentor]
    Django --> DjangoAuto[自动插桩<br/>DjangoInstrumentor]
    Flask --> FlaskAuto[自动插桩<br/>FlaskInstrumentor]
    
    FastAPIAuto --> NeedDB{需要数据库?}
    DjangoAuto --> NeedDB
    FlaskAuto --> NeedDB
    
    NeedDB -->|SQL| SQLChoice{选择ORM?}
    NeedDB -->|NoSQL| NoSQLChoice{选择类型?}
    NeedDB -->|不需要| Cache
    
    SQLChoice -->|SQLAlchemy| SQLAlchemy[SQLAlchemyInstrumentor]
    SQLChoice -->|Django ORM| DjangoORM[DjangoInstrumentor<br/>自动支持]
    
    NoSQLChoice -->|MongoDB| MongoDB[PymongoInstrumentor]
    NoSQLChoice -->|Redis| Redis[RedisInstrumentor]
    NoSQLChoice -->|其他| OtherDB[手动追踪]
    
    SQLAlchemy --> Cache{需要缓存?}
    DjangoORM --> Cache
    MongoDB --> Cache
    Redis --> Complete
    OtherDB --> Cache
    
    Cache -->|Redis| RedisCache[RedisInstrumentor]
    Cache -->|不需要| HTTP
    
    RedisCache --> HTTP{HTTP请求?}
    
    HTTP -->|同步| Requests[RequestsInstrumentor]
    HTTP -->|异步| HTTPX[HTTPXClientInstrumentor]
    HTTP -->|不需要| Task
    
    Requests --> Task{后台任务?}
    HTTPX --> Task
    
    Task -->|Celery| Celery[CeleryInstrumentor]
    Task -->|不需要| Complete
    
    Celery --> Complete([完整集成])
    
    style Start fill:#e1f5ff
    style FastAPI fill:#ffe1e1
    style Django fill:#e1ffe1
    style Flask fill:#f0e1ff
    style Complete fill:#fff4e1
    
    classDef framework fill:#e3f2fd,stroke:#1976d2,stroke-width:2px
    classDef instrumentor fill:#f3e5f5,stroke:#7b1fa2,stroke-width:2px
    classDef decision fill:#fff3e0,stroke:#f57c00,stroke-width:2px
    
    class FastAPI,Django,Flask framework
    class FastAPIAuto,DjangoAuto,FlaskAuto,SQLAlchemy,MongoDB,Redis,Celery instrumentor
    class WebFramework,NeedDB,SQLChoice,NoSQLChoice,Cache,HTTP,Task decision
```

**图表说明**:

- **蓝色**: 起点/终点
- **红色/绿色/紫色**: 不同Web框架
- **黄色**: 完成状态
- **虚线框**: 自动插桩组件

**集成流程**:

1. 选择Web框架 (FastAPI/Django/Flask)
2. 添加对应的Instrumentor
3. 根据需求添加数据库插桩
4. 添加缓存追踪 (如需要)
5. 添加HTTP客户端追踪 (如需要)
6. 添加后台任务追踪 (如需要)

---

## FastAPI集成

### 自动插桩 (推荐)

```python
from fastapi import FastAPI
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

app = FastAPI()

# 自动插桩FastAPI
FastAPIInstrumentor.instrument_app(app)

@app.get("/api/users/{user_id}")
async def get_user(user_id: int):
    # 自动创建SERVER Span
    # 自动记录: http.method, http.route, http.status_code
    return {"user_id": user_id}

# 启动应用
# uvicorn main:app --host 0.0.0.0 --port 8000
```

### 完整配置

```python
from fastapi import FastAPI, Request
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import Resource

# 初始化OpenTelemetry
resource = Resource.create({"service.name": "fastapi-service"})
provider = TracerProvider(resource=resource)
processor = BatchSpanProcessor(OTLPSpanExporter())
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)

tracer = trace.get_tracer(__name__)

@app.middleware("http")
async def add_custom_attributes(request: Request, call_next):
    """自定义中间件添加属性"""
    span = trace.get_current_span()
    if span:
        span.set_attribute("custom.user_agent", request.headers.get("user-agent"))
    
    response = await call_next(request)
    return response

@app.get("/api/users/{user_id}")
async def get_user(user_id: int):
    # 获取当前Span
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 嵌套Span
    with tracer.start_as_current_span("fetch_user_from_db"):
        user = await fetch_user(user_id)
    
    return user
```

## Django集成

### 自动插桩

```python
# settings.py
INSTALLED_APPS = [
    ...
]

# 在应用启动时初始化
# manage.py 或 wsgi.py
from opentelemetry.instrumentation.django import DjangoInstrumentor
from opentelemetry import trace

# 初始化OpenTelemetry
# ... (TracerProvider配置)

# 自动插桩Django
DjangoInstrumentor().instrument()
```

### 中间件配置

```python
# middleware.py
from opentelemetry import trace

class OpenTelemetryMiddleware:
    """Django中间件"""
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.tracer = trace.get_tracer(__name__)
    
    def __call__(self, request):
        span = trace.get_current_span()
        if span:
            span.set_attribute("django.request.path", request.path)
            span.set_attribute("django.request.method", request.method)
        
        response = self.get_response(request)
        
        if span:
            span.set_attribute("django.response.status_code", response.status_code)
        
        return response

# settings.py
MIDDLEWARE = [
    'myapp.middleware.OpenTelemetryMiddleware',
    ...
]
```

### View集成

```python
# views.py
from django.http import JsonResponse
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

def user_detail(request, user_id):
    """Django View with tracing"""
    with tracer.start_as_current_span("fetch_user"):
        user = User.objects.get(id=user_id)
    
    return JsonResponse({"user": user.to_dict()})
```

## Flask集成

### 自动插桩1

```python
from flask import Flask
from opentelemetry.instrumentation.flask import FlaskInstrumentor

app = Flask(__name__)

# 自动插桩Flask
FlaskInstrumentor().instrument_app(app)

@app.route("/api/users/<int:user_id>")
def get_user(user_id):
    # 自动创建Span
    return {"user_id": user_id}

if __name__ == "__main__":
    app.run()
```

### 蓝图集成

```python
from flask import Blueprint
from opentelemetry import trace

users_bp = Blueprint('users', __name__)
tracer = trace.get_tracer(__name__)

@users_bp.route("/users/<int:user_id>")
def get_user(user_id):
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    with tracer.start_as_current_span("database_query"):
        user = query_user(user_id)
    
    return jsonify(user)

# 注册蓝图
app.register_blueprint(users_bp, url_prefix="/api")
```

## Celery集成

### Worker插桩

```python
from celery import Celery
from opentelemetry.instrumentation.celery import CeleryInstrumentor

app = Celery('tasks', broker='redis://localhost:6379/0')

# 自动插桩Celery
CeleryInstrumentor().instrument()

@app.task
def process_data(data_id):
    """Celery任务自动追踪"""
    # 自动创建Span
    # span.name = "tasks.process_data"
    return process(data_id)
```

## SQLAlchemy集成

### 数据库查询追踪

```python
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from sqlalchemy import create_engine

engine = create_engine("postgresql://user:pass@localhost/db")

# 自动插桩SQLAlchemy
SQLAlchemyInstrumentor().instrument(engine=engine)

# 所有查询自动追踪
with engine.connect() as conn:
    result = conn.execute("SELECT * FROM users")
    # 自动创建CLIENT Span
    # 属性: db.system=postgresql, db.statement=SELECT...
```

## Redis集成

### Redis操作追踪

```python
from opentelemetry.instrumentation.redis import RedisInstrumentor
import redis

# 自动插桩Redis
RedisInstrumentor().instrument()

r = redis.Redis(host='localhost', port=6379)

# Redis操作自动追踪
r.set('key', 'value')  # 自动创建Span
value = r.get('key')   # 自动创建Span
```

## 请求库集成

### requests库

```python
from opentelemetry.instrumentation.requests import RequestsInstrumentor
import requests

# 自动插桩requests
RequestsInstrumentor().instrument()

# HTTP请求自动追踪
response = requests.get("https://api.example.com/users")
# 自动创建CLIENT Span
# 自动传播Context (traceparent header)
```

### httpx库 (异步)

```python
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
import httpx

# 自动插桩httpx
HTTPXClientInstrumentor().instrument()

# 同步请求
response = httpx.get("https://api.example.com")

# 异步请求
async with httpx.AsyncClient() as client:
    response = await client.get("https://api.example.com")
```

## 完整示例

### FastAPI + SQLAlchemy + Redis

```python
from fastapi import FastAPI, Depends
from sqlalchemy.orm import Session
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry import trace

# 初始化OpenTelemetry
# ... (省略初始化代码)

app = FastAPI()

# 插桩所有组件
FastAPIInstrumentor.instrument_app(app)
SQLAlchemyInstrumentor().instrument(engine=engine)
RedisInstrumentor().instrument()

tracer = trace.get_tracer(__name__)

@app.get("/api/users/{user_id}")
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """完整的追踪链"""
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 1. 检查Redis缓存 (自动追踪)
    with tracer.start_as_current_span("check_cache"):
        cached = redis_client.get(f"user:{user_id}")
        if cached:
            span.add_event("cache_hit")
            return json.loads(cached)
    
    # 2. 查询数据库 (自动追踪)
    with tracer.start_as_current_span("query_database"):
        user = db.query(User).filter(User.id == user_id).first()
    
    # 3. 写入缓存 (自动追踪)
    with tracer.start_as_current_span("update_cache"):
        redis_client.setex(
            f"user:{user_id}",
            3600,
            json.dumps(user.to_dict())
        )
    
    return user.to_dict()
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
- **下一步**: [07_Python_数据库可观测性](./07_Python_数据库可观测性.md)
