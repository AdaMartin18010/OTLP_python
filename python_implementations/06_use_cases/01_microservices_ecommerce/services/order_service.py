#!/usr/bin/env python3
"""
订单服务 - Order Service

功能:
- 创建订单
- 查询订单
- 更新订单状态
- PostgreSQL存储 + Redis缓存
- 调用支付服务和库存服务
- 发送Kafka消息

端口: 8001

作者: OTLP Python实现团队
日期: 2025-10-10
"""

import asyncio
import os
import uuid
from datetime import datetime
from typing import List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, Field
import asyncpg
import httpx
from redis.asyncio import Redis
from kafka import KafkaProducer
import json

# OpenTelemetry导入
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
from opentelemetry.instrumentation.redis import RedisInstrumentor
from opentelemetry.instrumentation.kafka import KafkaInstrumentor


# ============================================
# 数据模型
# ============================================

class OrderItem(BaseModel):
    """订单项"""
    product_id: str = Field(..., description="商品ID")
    quantity: int = Field(..., gt=0, description="数量")
    price: float = Field(..., gt=0, description="单价")


class OrderCreate(BaseModel):
    """创建订单请求"""
    user_id: str = Field(..., description="用户ID")
    items: List[OrderItem] = Field(..., min_items=1, description="订单项列表")


class OrderResponse(BaseModel):
    """订单响应"""
    order_id: str
    user_id: str
    items: List[OrderItem]
    total_amount: float
    status: str
    created_at: datetime
    trace_id: Optional[str] = None


# ============================================
# 初始化OpenTelemetry
# ============================================

def init_telemetry() -> trace.Tracer:
    """初始化OpenTelemetry"""
    
    # 创建Resource
    resource = Resource.create({
        "service.name": "order-service",
        "service.version": "1.0.0",
        "service.namespace": "ecommerce",
        "deployment.environment": os.getenv("ENVIRONMENT", "development"),
    })
    
    # 创建TracerProvider
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)
    
    # 配置OTLP导出器
    otlp_endpoint = os.getenv("OTLP_ENDPOINT", "localhost:4317")
    otlp_exporter = OTLPSpanExporter(
        endpoint=otlp_endpoint,
        insecure=True,
    )
    
    # 添加批处理器
    provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
    
    # 自动埋点
    HTTPXClientInstrumentor().instrument()
    PsycopgInstrumentor().instrument()
    RedisInstrumentor().instrument()
    KafkaInstrumentor().instrument()
    
    return trace.get_tracer(__name__)


# 初始化tracer
tracer = init_telemetry()


# ============================================
# 数据库和缓存
# ============================================

class Database:
    """数据库连接池"""
    
    def __init__(self) -> None:
        self.pool: Optional[asyncpg.Pool] = None
    
    async def connect(self) -> None:
        """连接数据库"""
        self.pool = await asyncpg.create_pool(
            host=os.getenv("POSTGRES_HOST", "localhost"),
            port=int(os.getenv("POSTGRES_PORT", "5432")),
            database=os.getenv("POSTGRES_DB", "ecommerce"),
            user=os.getenv("POSTGRES_USER", "postgres"),
            password=os.getenv("POSTGRES_PASSWORD", "postgres"),
            min_size=5,
            max_size=20,
        )
    
    async def close(self) -> None:
        """关闭数据库连接"""
        if self.pool:
            await self.pool.close()


class Cache:
    """Redis缓存"""
    
    def __init__(self) -> None:
        self.redis: Optional[Redis] = None
    
    async def connect(self) -> None:
        """连接Redis"""
        self.redis = await Redis.from_url(
            os.getenv("REDIS_URL", "redis://localhost:6379"),
            encoding="utf-8",
            decode_responses=True,
        )
    
    async def close(self) -> None:
        """关闭Redis连接"""
        if self.redis:
            await self.redis.close()


# 全局实例
db = Database()
cache = Cache()


# ============================================
# FastAPI应用
# ============================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    await db.connect()
    await cache.connect()
    print("✅ Order Service started on port 8001")
    print(f"   Database: Connected")
    print(f"   Redis: Connected")
    print(f"   OTLP Endpoint: {os.getenv('OTLP_ENDPOINT', 'localhost:4317')}")
    
    yield
    
    # 关闭时
    await db.close()
    await cache.close()
    print("✅ Order Service stopped")


app = FastAPI(
    title="Order Service",
    description="电商订单服务 - 展示OpenTelemetry分布式追踪",
    version="1.0.0",
    lifespan=lifespan,
)

# FastAPI自动埋点
FastAPIInstrumentor.instrument_app(app)


# ============================================
# 辅助函数
# ============================================

async def check_inventory(items: List[OrderItem]) -> bool:
    """调用库存服务检查库存"""
    
    with tracer.start_as_current_span("check-inventory") as span:
        span.set_attribute("items.count", len(items))
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"http://{os.getenv('INVENTORY_SERVICE_HOST', 'localhost')}:8003/inventory/check",
                    json={"items": [item.dict() for item in items]},
                    timeout=5.0,
                )
                
                span.set_attribute("http.status_code", response.status_code)
                span.set_attribute("inventory.available", response.status_code == 200)
                
                return response.status_code == 200
                
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            return False


async def process_payment(order_id: str, amount: float) -> dict:
    """调用支付服务处理支付"""
    
    with tracer.start_as_current_span("process-payment") as span:
        span.set_attribute("order.id", order_id)
        span.set_attribute("payment.amount", amount)
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"http://{os.getenv('PAYMENT_SERVICE_HOST', 'localhost')}:8002/payments",
                    json={
                        "order_id": order_id,
                        "amount": amount,
                        "currency": "USD",
                    },
                    timeout=10.0,
                )
                
                response.raise_for_status()
                payment_data = response.json()
                
                span.set_attribute("payment.id", payment_data.get("payment_id"))
                span.set_attribute("payment.status", payment_data.get("status"))
                
                return payment_data
                
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Payment processing failed: {str(e)}",
            )


async def send_order_notification(order_id: str, user_id: str) -> None:
    """发送Kafka消息通知"""
    
    with tracer.start_as_current_span("send-kafka-notification") as span:
        span.set_attribute("order.id", order_id)
        span.set_attribute("messaging.system", "kafka")
        span.set_attribute("messaging.destination", "orders")
        
        try:
            # 生产环境应该使用连接池
            producer = KafkaProducer(
                bootstrap_servers=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"),
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            
            message = {
                "order_id": order_id,
                "user_id": user_id,
                "event": "order_created",
                "timestamp": datetime.utcnow().isoformat(),
            }
            
            future = producer.send("orders", value=message)
            record_metadata = future.get(timeout=10)
            
            span.set_attribute("messaging.message_id", str(record_metadata.offset))
            span.add_event("Message sent successfully")
            
            producer.close()
            
        except Exception as e:
            span.record_exception(e)
            # 通知失败不应该影响订单创建
            print(f"Warning: Failed to send notification: {e}")


# ============================================
# API端点
# ============================================

@app.get("/")
async def root():
    """健康检查"""
    return {
        "service": "order-service",
        "version": "1.0.0",
        "status": "healthy",
    }


@app.post("/orders", response_model=OrderResponse, status_code=status.HTTP_201_CREATED)
async def create_order(order: OrderCreate):
    """
    创建订单
    
    完整的分布式追踪演示:
    1. 检查库存 (HTTP调用)
    2. 保存订单到PostgreSQL
    3. 调用支付服务 (HTTP调用)
    4. 发送Kafka通知
    5. 缓存订单信息到Redis
    """
    
    with tracer.start_as_current_span("create-order") as span:
        # 设置Span属性
        span.set_attribute("order.user_id", order.user_id)
        span.set_attribute("order.items_count", len(order.items))
        
        # 计算总金额
        total_amount = sum(item.price * item.quantity for item in order.items)
        span.set_attribute("order.total_amount", total_amount)
        
        # 1. 检查库存
        span.add_event("Checking inventory")
        inventory_ok = await check_inventory(order.items)
        if not inventory_ok:
            span.set_status(trace.Status(trace.StatusCode.ERROR, "Inventory insufficient"))
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="库存不足",
            )
        
        # 2. 生成订单ID并保存到数据库
        order_id = f"ord-{uuid.uuid4().hex[:12]}"
        span.set_attribute("order.id", order_id)
        
        span.add_event("Saving order to database")
        async with db.pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO orders (order_id, user_id, total_amount, status, created_at)
                VALUES ($1, $2, $3, $4, $5)
                """,
                order_id, order.user_id, total_amount, "pending", datetime.utcnow(),
            )
            
            # 保存订单项
            for item in order.items:
                await conn.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, quantity, price)
                    VALUES ($1, $2, $3, $4)
                    """,
                    order_id, item.product_id, item.quantity, item.price,
                )
        
        # 3. 处理支付
        span.add_event("Processing payment")
        payment_result = await process_payment(order_id, total_amount)
        
        # 4. 发送Kafka通知 (异步,不阻塞)
        span.add_event("Sending notification")
        asyncio.create_task(send_order_notification(order_id, order.user_id))
        
        # 5. 缓存订单信息
        span.add_event("Caching order")
        order_data = {
            "order_id": order_id,
            "user_id": order.user_id,
            "total_amount": total_amount,
            "status": "pending",
        }
        await cache.redis.setex(
            f"order:{order_id}",
            3600,  # 1小时过期
            json.dumps(order_data),
        )
        
        # 获取Trace ID (用于关联)
        trace_id = format(span.get_span_context().trace_id, "032x")
        
        span.add_event("Order created successfully")
        span.set_status(trace.Status(trace.StatusCode.OK))
        
        return OrderResponse(
            order_id=order_id,
            user_id=order.user_id,
            items=order.items,
            total_amount=total_amount,
            status="pending",
            created_at=datetime.utcnow(),
            trace_id=trace_id,
        )


@app.get("/orders/{order_id}", response_model=OrderResponse)
async def get_order(order_id: str):
    """查询订单 - 演示缓存查询"""
    
    with tracer.start_as_current_span("get-order") as span:
        span.set_attribute("order.id", order_id)
        
        # 1. 先查缓存
        span.add_event("Checking cache")
        cached = await cache.redis.get(f"order:{order_id}")
        if cached:
            span.set_attribute("cache.hit", True)
            order_data = json.loads(cached)
            
            # 从数据库获取订单项
            async with db.pool.acquire() as conn:
                items_rows = await conn.fetch(
                    "SELECT product_id, quantity, price FROM order_items WHERE order_id = $1",
                    order_id,
                )
            
            items = [
                OrderItem(
                    product_id=row["product_id"],
                    quantity=row["quantity"],
                    price=row["price"],
                )
                for row in items_rows
            ]
            
            return OrderResponse(
                order_id=order_data["order_id"],
                user_id=order_data["user_id"],
                items=items,
                total_amount=order_data["total_amount"],
                status=order_data["status"],
                created_at=datetime.utcnow(),  # 简化示例
            )
        
        # 2. 缓存未命中,查数据库
        span.set_attribute("cache.hit", False)
        span.add_event("Querying database")
        
        async with db.pool.acquire() as conn:
            order_row = await conn.fetchrow(
                "SELECT user_id, total_amount, status, created_at FROM orders WHERE order_id = $1",
                order_id,
            )
            
            if not order_row:
                span.set_status(trace.Status(trace.StatusCode.ERROR, "Order not found"))
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="订单不存在",
                )
            
            items_rows = await conn.fetch(
                "SELECT product_id, quantity, price FROM order_items WHERE order_id = $1",
                order_id,
            )
        
        items = [
            OrderItem(
                product_id=row["product_id"],
                quantity=row["quantity"],
                price=row["price"],
            )
            for row in items_rows
        ]
        
        # 3. 更新缓存
        order_data = {
            "order_id": order_id,
            "user_id": order_row["user_id"],
            "total_amount": float(order_row["total_amount"]),
            "status": order_row["status"],
        }
        await cache.redis.setex(
            f"order:{order_id}",
            3600,
            json.dumps(order_data),
        )
        
        return OrderResponse(
            order_id=order_id,
            user_id=order_row["user_id"],
            items=items,
            total_amount=order_row["total_amount"],
            status=order_row["status"],
            created_at=order_row["created_at"],
        )


# ============================================
# 运行服务
# ============================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "order_service:app",
        host="0.0.0.0",
        port=8001,
        reload=False,
        log_level="info",
    )

