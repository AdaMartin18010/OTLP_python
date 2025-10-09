# Python 异步编程可观测性完整指南

> **目标**: asyncio/协程的OpenTelemetry集成  
> **难度**: ⭐⭐⭐ 高级  
> **最后更新**: 2025年10月10日

## asyncio Context传播机制

```mermaid
flowchart TB
    subgraph "主事件循环"
        Main[主协程<br/>async def main]
    end
    
    subgraph "Context传播"
        Main --> CreateSpan[创建Parent Span]
        CreateSpan --> Context[Context对象<br/>trace_id + span_id]
    end
    
    subgraph "await传播"
        Context -->|await| Child1[async def child1]
        Context -->|await| Child2[async def child2]
        
        Child1 --> Span1[Child1 Span<br/>parent_id = Parent]
        Child2 --> Span2[Child2 Span<br/>parent_id = Parent]
    end
    
    subgraph "asyncio.gather传播"
        Context -->|gather| Gather[asyncio.gather]
        Gather -->|并行执行| Task1[Task 1<br/>自动继承Context]
        Gather -->|并行执行| Task2[Task 2<br/>自动继承Context]
        Gather -->|并行执行| Task3[Task 3<br/>自动继承Context]
        
        Task1 --> TaskSpan1[Span 1]
        Task2 --> TaskSpan2[Span 2]
        Task3 --> TaskSpan3[Span 3]
    end
    
    subgraph "create_task传播"
        Context -->|create_task| CreateTask[asyncio.create_task]
        CreateTask --> BgTask1[后台Task 1<br/>自动继承Context]
        CreateTask --> BgTask2[后台Task 2<br/>自动继承Context]
        
        BgTask1 --> BgSpan1[Background Span 1]
        BgTask2 --> BgSpan2[Background Span 2]
    end
    
    subgraph "追踪树结构"
        TracingTree[Parent Span]
        TracingTree --> TC1[Child1 Span]
        TracingTree --> TC2[Child2 Span]
        TracingTree --> TT1[Task1 Span]
        TracingTree --> TT2[Task2 Span]
        TracingTree --> TT3[Task3 Span]
        TracingTree --> TB1[BgTask1 Span]
        TracingTree --> TB2[BgTask2 Span]
    end
    
    style Main fill:#e1f5ff
    style Context fill:#fff4e1
    style Gather fill:#ffe1e1
    style CreateTask fill:#e1ffe1
    style TracingTree fill:#f0e1ff
    
    classDef contextClass fill:#ffecb3,stroke:#ff6f00,stroke-width:2px
    classDef spanClass fill:#e8f5e9,stroke:#388e3c,stroke-width:2px
    
    class Context,Child1,Child2,Task1,Task2,Task3,BgTask1,BgTask2 contextClass
    class Span1,Span2,TaskSpan1,TaskSpan2,TaskSpan3,BgSpan1,BgSpan2 spanClass
```

**Context传播机制说明**:

1. **await传播**: Context自动跨越await边界
2. **gather传播**: 所有并行任务继承父Context
3. **create_task传播**: 后台任务自动关联
4. **树形结构**: 所有Span构成完整追踪树

**关键特性**:

- ✅ **零侵入**: 无需手动传递Context
- ✅ **自动传播**: asyncio原生支持
- ✅ **并行追踪**: gather/create_task自动处理
- ✅ **完整链路**: 保持父子关系

---

## asyncio基础追踪

### async/await自动传播

```python
import asyncio
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

async def async_parent():
    """异步父函数"""
    with tracer.start_as_current_span("async_parent"):
        # Context自动传播到await边界
        result = await async_child()
        return result

async def async_child():
    """异步子函数"""
    # 自动继承父Context
    with tracer.start_as_current_span("async_child"):
        await asyncio.sleep(0.1)
        return "result"

# 运行
asyncio.run(async_parent())
```

### asyncio.gather追踪

```python
async def parallel_operations():
    """并行操作追踪"""
    with tracer.start_as_current_span("parallel"):
        # Context传播到所有task
        results = await asyncio.gather(
            fetch_user(1),
            fetch_user(2),
            fetch_user(3)
        )
        return results

async def fetch_user(user_id: int):
    with tracer.start_as_current_span(f"fetch_user") as span:
        span.set_attribute("user.id", user_id)
        await asyncio.sleep(0.1)
        return f"user-{user_id}"
```

### asyncio.create_task追踪

```python
async def background_tasks():
    """后台任务追踪"""
    with tracer.start_as_current_span("background_scheduler"):
        # 创建后台任务
        task1 = asyncio.create_task(background_job_1())
        task2 = asyncio.create_task(background_job_2())
        
        # Context自动传播
        await asyncio.gather(task1, task2)
```

## FastAPI异步端点

```python
from fastapi import FastAPI
from opentelemetry import trace

app = FastAPI()
tracer = trace.get_tracer(__name__)

@app.get("/api/users/{user_id}")
async def get_user(user_id: int):
    """异步端点自动追踪"""
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 并行获取数据
    user_data, orders = await asyncio.gather(
        fetch_user_data(user_id),
        fetch_user_orders(user_id)
    )
    
    return {"user": user_data, "orders": orders}

async def fetch_user_data(user_id: int):
    with tracer.start_as_current_span("fetch_user_data"):
        await asyncio.sleep(0.1)
        return {"id": user_id, "name": "Alice"}

async def fetch_user_orders(user_id: int):
    with tracer.start_as_current_span("fetch_user_orders"):
        await asyncio.sleep(0.1)
        return [{"id": 1}, {"id": 2}]
```

## 异步数据库 (asyncpg)

```python
import asyncpg
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

async def query_database():
    """异步数据库查询"""
    with tracer.start_as_current_span("db.query") as span:
        span.set_attribute("db.system", "postgresql")
        
        conn = await asyncpg.connect(
            "postgresql://user:pass@localhost/db"
        )
        
        try:
            rows = await conn.fetch("SELECT * FROM users")
            span.set_attribute("db.rows_returned", len(rows))
            return rows
        finally:
            await conn.close()
```

## 最佳实践

### 异步装饰器

```python
from functools import wraps

def trace_async(name: str = None):
    """异步函数追踪装饰器"""
    def decorator(func):
        span_name = name or func.__name__
        
        @wraps(func)
        async def wrapper(*args, **kwargs):
            with tracer.start_as_current_span(span_name):
                return await func(*args, **kwargs)
        
        return wrapper
    return decorator

@trace_async("process_async")
async def process_data(data):
    await asyncio.sleep(0.1)
    return f"processed: {data}"
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
