# Python 实战案例集

> **目标**: 真实场景的完整实现案例  
> **难度**: ⭐⭐⭐ 高级  
> **最后更新**: 2025年10月10日

## 案例1: FastAPI微服务

### 完整实现

```python
# main.py
from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
import redis
import httpx

# 初始化OpenTelemetry
# ... (省略初始化代码)

app = FastAPI()
FastAPIInstrumentor.instrument_app(app)
SQLAlchemyInstrumentor().instrument(engine=engine)
RedisInstrumentor().instrument()

tracer = trace.get_tracer(__name__)
redis_client = redis.Redis()

@app.get("/api/users/{user_id}")
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """获取用户信息"""
    span = trace.get_current_span()
    span.set_attribute("user.id", user_id)
    
    # 1. 检查缓存
    with tracer.start_as_current_span("cache.check"):
        cached = redis_client.get(f"user:{user_id}")
        if cached:
            span.add_event("cache_hit")
            return json.loads(cached)
    
    # 2. 查询数据库
    with tracer.start_as_current_span("db.query"):
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(404, "User not found")
    
    # 3. 查询订单 (调用orders服务)
    async with httpx.AsyncClient() as client:
        with tracer.start_as_current_span("orders.fetch"):
            response = await client.get(f"http://orders-service/api/orders?user_id={user_id}")
            orders = response.json()
    
    # 4. 组合结果
    result = {
        **user.to_dict(),
        "orders": orders
    }
    
    # 5. 更新缓存
    with tracer.start_as_current_span("cache.update"):
        redis_client.setex(
            f"user:{user_id}",
            3600,
            json.dumps(result)
        )
    
    return result

@app.post("/api/users")
async def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    """创建用户"""
    with tracer.start_as_current_span("create_user") as span:
        span.set_attribute("user.email", user_data.email)
        
        # 1. 验证
        with tracer.start_as_current_span("validate_user"):
            if db.query(User).filter(User.email == user_data.email).first():
                raise HTTPException(400, "Email already exists")
        
        # 2. 创建用户
        with tracer.start_as_current_span("db.insert"):
            user = User(**user_data.dict())
            db.add(user)
            db.commit()
            db.refresh(user)
        
        # 3. 发送欢迎邮件 (异步任务)
        with tracer.start_as_current_span("queue.publish"):
            # 发送到消息队列
            publish_event("user.created", {"user_id": user.id})
        
        return user.to_dict()
```

## 案例2: Celery任务处理

```python
# tasks.py
from celery import Celery
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry import trace

app = Celery('tasks', broker='redis://localhost:6379/0')
CeleryInstrumentor().instrument()

tracer = trace.get_tracer(__name__)

@app.task
def process_order(order_id: int):
    """处理订单"""
    with tracer.start_as_current_span("process_order") as span:
        span.set_attribute("order.id", order_id)
        
        # 1. 获取订单
        with tracer.start_as_current_span("fetch_order"):
            order = fetch_order_from_db(order_id)
        
        # 2. 验证库存
        with tracer.start_as_current_span("check_inventory"):
            if not check_inventory(order.items):
                raise InsufficientInventory()
        
        # 3. 处理支付
        with tracer.start_as_current_span("process_payment"):
            payment_result = process_payment(order.payment_info)
        
        # 4. 更新订单状态
        with tracer.start_as_current_span("update_order"):
            update_order_status(order_id, "completed")
        
        # 5. 发送通知
        with tracer.start_as_current_span("send_notification"):
            send_email(order.user_email, "Order Completed")
        
        return {"order_id": order_id, "status": "completed"}
```

## 案例3: 数据处理Pipeline

```python
# pipeline.py
from opentelemetry import trace
import pandas as pd

tracer = trace.get_tracer(__name__)

class DataPipeline:
    """数据处理Pipeline"""
    
    def process(self, data_path: str):
        """处理数据"""
        with tracer.start_as_current_span("data_pipeline") as span:
            span.set_attribute("data.path", data_path)
            
            # 1. 加载数据
            with tracer.start_as_current_span("load_data"):
                df = pd.read_csv(data_path)
                span.set_attribute("data.rows", len(df))
            
            # 2. 清洗数据
            with tracer.start_as_current_span("clean_data"):
                df = self.clean_data(df)
            
            # 3. 特征工程
            with tracer.start_as_current_span("feature_engineering"):
                df = self.create_features(df)
            
            # 4. 保存结果
            with tracer.start_as_current_span("save_data"):
                output_path = data_path.replace('.csv', '_processed.csv')
                df.to_csv(output_path, index=False)
                span.set_attribute("output.path", output_path)
            
            return output_path
```

## 案例4: gRPC服务

```python
# grpc_server.py
import grpc
from concurrent import futures
from opentelemetry.instrumentation.grpc import GrpcInstrumentorServer
from opentelemetry import trace

# 自动插桩gRPC
GrpcInstrumentorServer().instrument()

tracer = trace.get_tracer(__name__)

class UserService(user_pb2_grpc.UserServiceServicer):
    def GetUser(self, request, context):
        """gRPC方法自动追踪"""
        with tracer.start_as_current_span("get_user") as span:
            span.set_attribute("user.id", request.user_id)
            
            user = fetch_user(request.user_id)
            
            return user_pb2.User(
                id=user.id,
                name=user.name,
                email=user.email
            )

# 启动服务器
def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    user_pb2_grpc.add_UserServiceServicer_to_server(UserService(), server)
    server.add_insecure_port('[::]:50051')
    server.start()
    server.wait_for_termination()
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
