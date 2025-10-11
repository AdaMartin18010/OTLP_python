"""
Inventory Service - 库存服务

电商微服务架构示例的库存服务。

功能:
- 管理商品库存
- 库存扣减和恢复
- 库存预留和释放
- 完整的OpenTelemetry追踪

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import os
import time
import random
import logging
from typing import Dict, List, Optional
from enum import Enum
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
import uvicorn

from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import ConsoleMetricExporter, PeriodicExportingMetricReader
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.propagate import extract

logger = logging.getLogger(__name__)


class ReservationStatus(str, Enum):
    """预留状态"""
    ACTIVE = "active"
    COMMITTED = "committed"
    RELEASED = "released"
    EXPIRED = "expired"


# === Pydantic Models ===

class InventoryItem(BaseModel):
    """库存商品"""
    product_id: str
    name: str
    quantity: int = Field(..., ge=0, description="库存数量")
    reserved: int = Field(default=0, ge=0, description="预留数量")
    
    @property
    def available(self) -> int:
        """可用库存"""
        return self.quantity - self.reserved


class ReserveRequest(BaseModel):
    """预留请求"""
    order_id: str
    items: List[Dict[str, int]] = Field(..., description="商品列表 [{product_id, quantity}]")
    
    class Config:
        json_schema_extra = {
            "example": {
                "order_id": "ORD-123",
                "items": [
                    {"product_id": "PROD-001", "quantity": 2},
                    {"product_id": "PROD-002", "quantity": 1}
                ]
            }
        }


class ReservationResponse(BaseModel):
    """预留响应"""
    reservation_id: str
    order_id: str
    status: ReservationStatus
    items: List[Dict[str, any]]
    message: str


class CommitRequest(BaseModel):
    """确认预留请求"""
    reservation_id: str


class ReleaseRequest(BaseModel):
    """释放预留请求"""
    reservation_id: str


# === Service Setup ===

def setup_telemetry(service_name: str = "inventory-service") -> tuple:
    """设置OpenTelemetry"""
    
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
        ResourceAttributes.DEPLOYMENT_ENVIRONMENT: os.getenv("ENV", "development"),
    })
    
    # Tracer Provider
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(ConsoleSpanExporter())
    )
    trace.set_tracer_provider(tracer_provider)
    
    # Meter Provider
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[
            PeriodicExportingMetricReader(
                ConsoleMetricExporter(),
                export_interval_millis=10000
            )
        ]
    )
    metrics.set_meter_provider(meter_provider)
    
    tracer = trace.get_tracer(__name__)
    meter = metrics.get_meter(__name__)
    
    return tracer, meter


# Initialize telemetry
tracer, meter = setup_telemetry()

# Metrics
inventory_check_counter = meter.create_counter(
    "inventory.checks.total",
    description="Total inventory checks",
    unit="1"
)

reservation_counter = meter.create_counter(
    "inventory.reservations.total",
    description="Total inventory reservations",
    unit="1"
)

stock_level_gauge = meter.create_up_down_counter(
    "inventory.stock.level",
    description="Current stock level",
    unit="1"
)

out_of_stock_counter = meter.create_counter(
    "inventory.out_of_stock.total",
    description="Total out of stock occurrences",
    unit="1"
)

# FastAPI app
app = FastAPI(title="Inventory Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)


# === In-memory Storage ===

class InventoryStore:
    """
    库存存储
    
    实际应用中应使用数据库(如PostgreSQL, Redis)
    """
    
    def __init__(self):
        self.lock = Lock()
        self.inventory: Dict[str, InventoryItem] = self._initialize_inventory()
        self.reservations: Dict[str, Dict] = {}
    
    def _initialize_inventory(self) -> Dict[str, InventoryItem]:
        """初始化一些库存数据"""
        return {
            "PROD-001": InventoryItem(
                product_id="PROD-001",
                name="MacBook Pro 14\"",
                quantity=50,
                reserved=0
            ),
            "PROD-002": InventoryItem(
                product_id="PROD-002",
                name="iPhone 15 Pro",
                quantity=100,
                reserved=0
            ),
            "PROD-003": InventoryItem(
                product_id="PROD-003",
                name="AirPods Pro",
                quantity=200,
                reserved=0
            ),
            "PROD-004": InventoryItem(
                product_id="PROD-004",
                name="iPad Air",
                quantity=30,
                reserved=0
            ),
            "PROD-005": InventoryItem(
                product_id="PROD-005",
                name="Apple Watch Series 9",
                quantity=75,
                reserved=0
            ),
        }
    
    def get_item(self, product_id: str) -> Optional[InventoryItem]:
        """获取商品"""
        return self.inventory.get(product_id)
    
    def check_availability(
        self,
        items: List[Dict[str, int]],
        tracer: trace.Tracer
    ) -> tuple[bool, List[str]]:
        """
        检查库存可用性
        
        Returns:
            (is_available, unavailable_items)
        """
        with tracer.start_as_current_span("check_availability") as span:
            unavailable = []
            
            for item in items:
                product_id = item["product_id"]
                quantity = item["quantity"]
                
                span.add_event(f"Checking {product_id}", {
                    "product_id": product_id,
                    "requested_quantity": quantity
                })
                
                inventory_item = self.get_item(product_id)
                
                if not inventory_item:
                    unavailable.append(product_id)
                    span.add_event(f"Product not found: {product_id}")
                    continue
                
                if inventory_item.available < quantity:
                    unavailable.append(product_id)
                    span.add_event(f"Insufficient stock: {product_id}", {
                        "available": inventory_item.available,
                        "requested": quantity
                    })
            
            is_available = len(unavailable) == 0
            span.set_attribute("availability.check_result", is_available)
            span.set_attribute("availability.unavailable_count", len(unavailable))
            
            return is_available, unavailable
    
    def reserve(
        self,
        order_id: str,
        items: List[Dict[str, int]],
        tracer: trace.Tracer
    ) -> str:
        """
        预留库存
        
        Args:
            order_id: 订单ID
            items: 商品列表
            tracer: OpenTelemetry tracer
        
        Returns:
            预留ID
        
        Raises:
            ValueError: 库存不足
        """
        with self.lock:
            with tracer.start_as_current_span("reserve_inventory") as span:
                span.set_attribute("order_id", order_id)
                span.set_attribute("items_count", len(items))
                
                # 再次检查可用性(持锁状态)
                is_available, unavailable = self.check_availability(items, tracer)
                
                if not is_available:
                    span.set_attribute("reservation.success", False)
                    raise ValueError(f"Products unavailable: {', '.join(unavailable)}")
                
                # 执行预留
                reservation_id = f"RSV-{random.randint(100000, 999999)}"
                reserved_items = []
                
                for item in items:
                    product_id = item["product_id"]
                    quantity = item["quantity"]
                    
                    inventory_item = self.inventory[product_id]
                    inventory_item.reserved += quantity
                    
                    reserved_items.append({
                        "product_id": product_id,
                        "quantity": quantity,
                        "name": inventory_item.name
                    })
                    
                    span.add_event(f"Reserved {quantity} of {product_id}")
                    
                    # Update metrics
                    stock_level_gauge.add(
                        -quantity,
                        {"product_id": product_id}
                    )
                
                # 存储预留信息
                self.reservations[reservation_id] = {
                    "reservation_id": reservation_id,
                    "order_id": order_id,
                    "items": reserved_items,
                    "status": ReservationStatus.ACTIVE,
                    "created_at": time.time()
                }
                
                span.set_attribute("reservation.id", reservation_id)
                span.set_attribute("reservation.success", True)
                
                return reservation_id
    
    def commit(self, reservation_id: str, tracer: trace.Tracer):
        """确认预留(扣减库存)"""
        with self.lock:
            with tracer.start_as_current_span("commit_reservation") as span:
                span.set_attribute("reservation.id", reservation_id)
                
                if reservation_id not in self.reservations:
                    raise ValueError("Reservation not found")
                
                reservation = self.reservations[reservation_id]
                
                if reservation["status"] != ReservationStatus.ACTIVE:
                    raise ValueError(f"Cannot commit reservation with status {reservation['status']}")
                
                # 扣减库存
                for item in reservation["items"]:
                    product_id = item["product_id"]
                    quantity = item["quantity"]
                    
                    inventory_item = self.inventory[product_id]
                    inventory_item.quantity -= quantity
                    inventory_item.reserved -= quantity
                    
                    span.add_event(f"Committed {quantity} of {product_id}", {
                        "new_quantity": inventory_item.quantity,
                        "reserved": inventory_item.reserved
                    })
                
                reservation["status"] = ReservationStatus.COMMITTED
                span.set_attribute("reservation.status", "committed")
    
    def release(self, reservation_id: str, tracer: trace.Tracer):
        """释放预留"""
        with self.lock:
            with tracer.start_as_current_span("release_reservation") as span:
                span.set_attribute("reservation.id", reservation_id)
                
                if reservation_id not in self.reservations:
                    raise ValueError("Reservation not found")
                
                reservation = self.reservations[reservation_id]
                
                if reservation["status"] != ReservationStatus.ACTIVE:
                    raise ValueError(f"Cannot release reservation with status {reservation['status']}")
                
                # 释放预留
                for item in reservation["items"]:
                    product_id = item["product_id"]
                    quantity = item["quantity"]
                    
                    inventory_item = self.inventory[product_id]
                    inventory_item.reserved -= quantity
                    
                    span.add_event(f"Released {quantity} of {product_id}")
                    
                    # Update metrics
                    stock_level_gauge.add(
                        quantity,
                        {"product_id": product_id}
                    )
                
                reservation["status"] = ReservationStatus.RELEASED
                span.set_attribute("reservation.status", "released")


inventory_store = InventoryStore()


# === API Endpoints ===

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "inventory-service"}


@app.get("/inventory/{product_id}")
async def get_inventory(product_id: str, request: Request):
    """获取商品库存"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "get_inventory",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("product.id", product_id)
        
        inventory_check_counter.add(1, {"product_id": product_id})
        
        item = inventory_store.get_item(product_id)
        
        if not item:
            span.set_attribute("product.found", False)
            raise HTTPException(status_code=404, detail="Product not found")
        
        span.set_attribute("product.found", True)
        span.set_attribute("inventory.quantity", item.quantity)
        span.set_attribute("inventory.reserved", item.reserved)
        span.set_attribute("inventory.available", item.available)
        
        return {
            "product_id": product_id,
            "name": item.name,
            "quantity": item.quantity,
            "reserved": item.reserved,
            "available": item.available
        }


@app.get("/inventory")
async def list_inventory(request: Request):
    """列出所有库存"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "list_inventory",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        items = []
        for product_id, item in inventory_store.inventory.items():
            items.append({
                "product_id": product_id,
                "name": item.name,
                "quantity": item.quantity,
                "reserved": item.reserved,
                "available": item.available
            })
        
        span.set_attribute("inventory.total_products", len(items))
        
        return {"items": items}


@app.post("/inventory/reserve", response_model=ReservationResponse)
async def reserve_inventory(reserve_request: ReserveRequest, request: Request):
    """预留库存"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "reserve_inventory_endpoint",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute(SpanAttributes.HTTP_METHOD, "POST")
        span.set_attribute(SpanAttributes.HTTP_ROUTE, "/inventory/reserve")
        span.set_attribute("order.id", reserve_request.order_id)
        span.set_attribute("items.count", len(reserve_request.items))
        
        try:
            # Check availability first
            is_available, unavailable = inventory_store.check_availability(
                reserve_request.items,
                tracer
            )
            
            if not is_available:
                out_of_stock_counter.add(1, {
                    "order_id": reserve_request.order_id
                })
                
                span.set_attribute("reservation.available", False)
                raise HTTPException(
                    status_code=409,
                    detail=f"Products out of stock: {', '.join(unavailable)}"
                )
            
            # Reserve
            reservation_id = inventory_store.reserve(
                reserve_request.order_id,
                reserve_request.items,
                tracer
            )
            
            reservation_counter.add(1, {
                "order_id": reserve_request.order_id,
                "status": "success"
            })
            
            reservation = inventory_store.reservations[reservation_id]
            
            span.set_attribute("reservation.id", reservation_id)
            span.set_attribute("reservation.available", True)
            span.set_status(trace.Status(trace.StatusCode.OK))
            
            return ReservationResponse(
                reservation_id=reservation_id,
                order_id=reserve_request.order_id,
                status=ReservationStatus.ACTIVE,
                items=reservation["items"],
                message="Inventory reserved successfully"
            )
        
        except ValueError as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, description=str(e)))
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR))
            logger.error(f"Reservation error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Internal server error")


@app.post("/inventory/commit")
async def commit_reservation(commit_request: CommitRequest, request: Request):
    """确认预留(扣减库存)"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "commit_reservation_endpoint",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("reservation.id", commit_request.reservation_id)
        
        try:
            inventory_store.commit(commit_request.reservation_id, tracer)
            
            span.set_status(trace.Status(trace.StatusCode.OK))
            
            return {
                "reservation_id": commit_request.reservation_id,
                "status": "committed",
                "message": "Reservation committed successfully"
            }
        
        except ValueError as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, description=str(e)))
            raise HTTPException(status_code=400, detail=str(e))


@app.post("/inventory/release")
async def release_reservation(release_request: ReleaseRequest, request: Request):
    """释放预留"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "release_reservation_endpoint",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("reservation.id", release_request.reservation_id)
        
        try:
            inventory_store.release(release_request.reservation_id, tracer)
            
            span.set_status(trace.Status(trace.StatusCode.OK))
            
            return {
                "reservation_id": release_request.reservation_id,
                "status": "released",
                "message": "Reservation released successfully"
            }
        
        except ValueError as e:
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, description=str(e)))
            raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8002))
    uvicorn.run(
        "inventory_service:app",
        host="0.0.0.0",
        port=port,
        log_level="info",
        reload=False
    )

