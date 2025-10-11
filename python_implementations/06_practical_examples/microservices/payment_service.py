"""
Payment Service - 支付服务

电商微服务架构示例的支付服务。

功能:
- 处理支付请求
- 验证支付信息
- 与支付网关集成
- 完整的OpenTelemetry追踪

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import os
import time
import random
import logging
from typing import Dict, Any, Optional
from enum import Enum
from decimal import Decimal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field
import httpx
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


class PaymentStatus(str, Enum):
    """支付状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    SUCCESS = "success"
    FAILED = "failed"
    REFUNDED = "refunded"


class PaymentMethod(str, Enum):
    """支付方式"""
    CREDIT_CARD = "credit_card"
    DEBIT_CARD = "debit_card"
    PAYPAL = "paypal"
    ALIPAY = "alipay"
    WECHAT_PAY = "wechat_pay"


# === Pydantic Models ===

class PaymentRequest(BaseModel):
    """支付请求"""
    order_id: str = Field(..., description="订单ID")
    user_id: int = Field(..., description="用户ID")
    amount: Decimal = Field(..., description="支付金额")
    currency: str = Field(default="USD", description="货币")
    payment_method: PaymentMethod = Field(..., description="支付方式")
    card_last4: Optional[str] = Field(None, description="卡号后4位")
    
    class Config:
        json_schema_extra = {
            "example": {
                "order_id": "ORD-123",
                "user_id": 1001,
                "amount": 99.99,
                "currency": "USD",
                "payment_method": "credit_card",
                "card_last4": "4242"
            }
        }


class PaymentResponse(BaseModel):
    """支付响应"""
    payment_id: str
    order_id: str
    status: PaymentStatus
    amount: Decimal
    currency: str
    transaction_id: Optional[str] = None
    message: str


class RefundRequest(BaseModel):
    """退款请求"""
    payment_id: str
    reason: str
    amount: Optional[Decimal] = None  # None表示全额退款


# === Service Setup ===

def setup_telemetry(service_name: str = "payment-service") -> tuple:
    """设置OpenTelemetry"""
    
    # Resource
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
payment_counter = meter.create_counter(
    "payment.requests.total",
    description="Total payment requests",
    unit="1"
)

payment_amount_histogram = meter.create_histogram(
    "payment.amount",
    description="Payment amount distribution",
    unit="USD"
)

payment_duration_histogram = meter.create_histogram(
    "payment.processing.duration",
    description="Payment processing duration",
    unit="ms"
)

payment_failure_counter = meter.create_counter(
    "payment.failures.total",
    description="Total payment failures",
    unit="1"
)

# FastAPI app
app = FastAPI(title="Payment Service", version="1.0.0")

# Instrument FastAPI
FastAPIInstrumentor.instrument_app(app)


# === Payment Gateway Simulator ===

class PaymentGateway:
    """
    模拟支付网关
    
    在实际应用中,这会是与Stripe, PayPal, Alipay等的集成。
    """
    
    def __init__(self):
        self.success_rate = 0.9  # 90%成功率
    
    def process_payment(
        self,
        amount: Decimal,
        payment_method: PaymentMethod,
        tracer: trace.Tracer
    ) -> Dict[str, Any]:
        """
        处理支付
        
        Args:
            amount: 支付金额
            payment_method: 支付方式
            tracer: OpenTelemetry tracer
        
        Returns:
            支付结果
        """
        with tracer.start_as_current_span("payment_gateway.process") as span:
            span.set_attribute("payment.gateway", "simulator")
            span.set_attribute("payment.method", payment_method.value)
            span.set_attribute("payment.amount", float(amount))
            
            # 模拟网络延迟
            processing_time = random.uniform(0.1, 0.5)
            time.sleep(processing_time)
            
            span.set_attribute("payment.processing_time_ms", processing_time * 1000)
            
            # 模拟成功/失败
            success = random.random() < self.success_rate
            
            if success:
                transaction_id = f"TXN-{random.randint(100000, 999999)}"
                span.set_attribute("payment.transaction_id", transaction_id)
                span.set_status(trace.Status(trace.StatusCode.OK))
                
                return {
                    "success": True,
                    "transaction_id": transaction_id,
                    "message": "Payment processed successfully"
                }
            else:
                error_reasons = [
                    "Insufficient funds",
                    "Card declined",
                    "Invalid card number",
                    "Expired card",
                    "Gateway timeout"
                ]
                error_message = random.choice(error_reasons)
                
                span.set_attribute("error", True)
                span.set_attribute("error.message", error_message)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=error_message
                ))
                
                return {
                    "success": False,
                    "error_message": error_message
                }
    
    def refund_payment(
        self,
        transaction_id: str,
        amount: Decimal,
        tracer: trace.Tracer
    ) -> Dict[str, Any]:
        """处理退款"""
        with tracer.start_as_current_span("payment_gateway.refund") as span:
            span.set_attribute("payment.transaction_id", transaction_id)
            span.set_attribute("payment.refund_amount", float(amount))
            
            # 模拟退款处理
            time.sleep(random.uniform(0.1, 0.3))
            
            refund_id = f"RFD-{random.randint(100000, 999999)}"
            span.set_attribute("payment.refund_id", refund_id)
            
            return {
                "success": True,
                "refund_id": refund_id,
                "message": "Refund processed successfully"
            }


payment_gateway = PaymentGateway()

# In-memory payment storage (替换为实际数据库)
payments_db: Dict[str, Dict[str, Any]] = {}


# === API Endpoints ===

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "payment-service"}


@app.post("/payments", response_model=PaymentResponse)
async def create_payment(payment_request: PaymentRequest, request: Request):
    """
    创建支付
    
    处理支付请求并与支付网关交互。
    """
    start_time = time.time()
    
    # Extract trace context from incoming request
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "create_payment",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        # Set span attributes
        span.set_attribute(SpanAttributes.HTTP_METHOD, "POST")
        span.set_attribute(SpanAttributes.HTTP_ROUTE, "/payments")
        span.set_attribute("payment.order_id", payment_request.order_id)
        span.set_attribute("payment.user_id", payment_request.user_id)
        span.set_attribute("payment.amount", float(payment_request.amount))
        span.set_attribute("payment.currency", payment_request.currency)
        span.set_attribute("payment.method", payment_request.payment_method.value)
        
        # Record metrics
        payment_counter.add(1, {
            "payment.method": payment_request.payment_method.value,
            "payment.currency": payment_request.currency
        })
        payment_amount_histogram.record(
            float(payment_request.amount),
            {"payment.currency": payment_request.currency}
        )
        
        try:
            # 1. Validate payment request
            with tracer.start_as_current_span("validate_payment") as validate_span:
                validate_span.set_attribute("validation.order_id", payment_request.order_id)
                
                # 基本验证
                if payment_request.amount <= 0:
                    raise HTTPException(status_code=400, detail="Amount must be positive")
                
                if payment_request.amount > 10000:
                    raise HTTPException(status_code=400, detail="Amount exceeds limit")
                
                time.sleep(0.01)  # 模拟验证时间
                validate_span.add_event("Validation passed")
            
            # 2. Check for duplicate payment
            with tracer.start_as_current_span("check_duplicate") as dup_span:
                existing_payments = [
                    p for p in payments_db.values()
                    if p["order_id"] == payment_request.order_id
                    and p["status"] in [PaymentStatus.SUCCESS, PaymentStatus.PROCESSING]
                ]
                
                if existing_payments:
                    dup_span.set_attribute("duplicate_found", True)
                    raise HTTPException(
                        status_code=409,
                        detail=f"Payment already exists for order {payment_request.order_id}"
                    )
                
                dup_span.set_attribute("duplicate_found", False)
            
            # 3. Process payment with gateway
            payment_id = f"PAY-{random.randint(100000, 999999)}"
            
            with tracer.start_as_current_span("process_with_gateway") as gateway_span:
                gateway_span.set_attribute("payment.id", payment_id)
                
                result = payment_gateway.process_payment(
                    payment_request.amount,
                    payment_request.payment_method,
                    tracer
                )
                
                if result["success"]:
                    # Payment successful
                    payment_data = {
                        "payment_id": payment_id,
                        "order_id": payment_request.order_id,
                        "user_id": payment_request.user_id,
                        "amount": payment_request.amount,
                        "currency": payment_request.currency,
                        "payment_method": payment_request.payment_method.value,
                        "status": PaymentStatus.SUCCESS,
                        "transaction_id": result["transaction_id"],
                        "created_at": time.time()
                    }
                    payments_db[payment_id] = payment_data
                    
                    # 4. Send notification (async call)
                    with tracer.start_as_current_span("notify_payment_success") as notify_span:
                        try:
                            await send_notification(
                                user_id=payment_request.user_id,
                                event_type="payment_success",
                                data={
                                    "payment_id": payment_id,
                                    "order_id": payment_request.order_id,
                                    "amount": float(payment_request.amount)
                                }
                            )
                            notify_span.set_attribute("notification.sent", True)
                        except Exception as e:
                            notify_span.set_attribute("notification.sent", False)
                            notify_span.record_exception(e)
                            logger.warning(f"Failed to send notification: {e}")
                    
                    # Record duration
                    duration_ms = (time.time() - start_time) * 1000
                    payment_duration_histogram.record(
                        duration_ms,
                        {"payment.status": "success"}
                    )
                    
                    span.set_status(trace.Status(trace.StatusCode.OK))
                    span.add_event("Payment completed successfully")
                    
                    return PaymentResponse(
                        payment_id=payment_id,
                        order_id=payment_request.order_id,
                        status=PaymentStatus.SUCCESS,
                        amount=payment_request.amount,
                        currency=payment_request.currency,
                        transaction_id=result["transaction_id"],
                        message=result["message"]
                    )
                else:
                    # Payment failed
                    payment_failure_counter.add(1, {
                        "payment.method": payment_request.payment_method.value,
                        "failure.reason": result["error_message"]
                    })
                    
                    payment_data = {
                        "payment_id": payment_id,
                        "order_id": payment_request.order_id,
                        "status": PaymentStatus.FAILED,
                        "error_message": result["error_message"]
                    }
                    payments_db[payment_id] = payment_data
                    
                    span.set_attribute("error", True)
                    span.set_attribute("error.message", result["error_message"])
                    span.set_status(trace.Status(
                        trace.StatusCode.ERROR,
                        description=result["error_message"]
                    ))
                    
                    raise HTTPException(
                        status_code=402,
                        detail=result["error_message"]
                    )
        
        except HTTPException:
            raise
        except Exception as e:
            span.record_exception(e)
            span.set_status(trace.Status(
                trace.StatusCode.ERROR,
                description=str(e)
            ))
            logger.error(f"Payment processing error: {e}", exc_info=True)
            raise HTTPException(status_code=500, detail="Internal server error")


@app.get("/payments/{payment_id}", response_model=PaymentResponse)
async def get_payment(payment_id: str, request: Request):
    """获取支付信息"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "get_payment",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("payment.id", payment_id)
        
        if payment_id not in payments_db:
            span.set_attribute("payment.found", False)
            raise HTTPException(status_code=404, detail="Payment not found")
        
        payment = payments_db[payment_id]
        span.set_attribute("payment.found", True)
        span.set_attribute("payment.status", payment["status"])
        
        return PaymentResponse(
            payment_id=payment_id,
            order_id=payment["order_id"],
            status=payment["status"],
            amount=payment["amount"],
            currency=payment["currency"],
            transaction_id=payment.get("transaction_id"),
            message="Payment retrieved successfully"
        )


@app.post("/payments/{payment_id}/refund")
async def refund_payment(payment_id: str, refund_request: RefundRequest, request: Request):
    """处理退款"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "refund_payment",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("payment.id", payment_id)
        span.set_attribute("refund.reason", refund_request.reason)
        
        if payment_id not in payments_db:
            raise HTTPException(status_code=404, detail="Payment not found")
        
        payment = payments_db[payment_id]
        
        if payment["status"] != PaymentStatus.SUCCESS:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot refund payment with status {payment['status']}"
            )
        
        refund_amount = refund_request.amount or payment["amount"]
        span.set_attribute("refund.amount", float(refund_amount))
        
        # Process refund with gateway
        result = payment_gateway.refund_payment(
            payment["transaction_id"],
            refund_amount,
            tracer
        )
        
        # Update payment status
        payment["status"] = PaymentStatus.REFUNDED
        payment["refund_id"] = result["refund_id"]
        payment["refund_amount"] = refund_amount
        
        return {
            "payment_id": payment_id,
            "refund_id": result["refund_id"],
            "status": "refunded",
            "refund_amount": float(refund_amount),
            "message": result["message"]
        }


async def send_notification(user_id: int, event_type: str, data: Dict[str, Any]):
    """
    发送通知到Notification Service
    
    Args:
        user_id: 用户ID
        event_type: 事件类型
        data: 事件数据
    """
    notification_url = os.getenv("NOTIFICATION_SERVICE_URL", "http://localhost:8003")
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.post(
                f"{notification_url}/notifications",
                json={
                    "user_id": user_id,
                    "event_type": event_type,
                    "data": data
                },
                timeout=5.0
            )
            response.raise_for_status()
            logger.info(f"Notification sent successfully for user {user_id}")
        except Exception as e:
            logger.warning(f"Failed to send notification: {e}")
            # 不抛出异常,通知失败不应该影响支付


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8001))
    uvicorn.run(
        "payment_service:app",
        host="0.0.0.0",
        port=port,
        log_level="info",
        reload=False
    )

