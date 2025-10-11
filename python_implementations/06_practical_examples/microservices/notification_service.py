"""
Notification Service - 通知服务

电商微服务架构示例的通知服务。

功能:
- 发送各类通知(邮件、短信、推送)
- 异步消息队列处理
- 通知模板管理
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
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request, BackgroundTasks
from pydantic import BaseModel, Field, EmailStr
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


class NotificationType(str, Enum):
    """通知类型"""
    EMAIL = "email"
    SMS = "sms"
    PUSH = "push"
    WEBHOOK = "webhook"


class NotificationChannel(str, Enum):
    """通知渠道"""
    ORDER_CONFIRMATION = "order_confirmation"
    PAYMENT_SUCCESS = "payment_success"
    PAYMENT_FAILED = "payment_failed"
    SHIPPING_UPDATE = "shipping_update"
    DELIVERY_CONFIRMATION = "delivery_confirmation"
    REFUND_PROCESSED = "refund_processed"


class NotificationStatus(str, Enum):
    """通知状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    SENT = "sent"
    FAILED = "failed"
    RETRYING = "retrying"


# === Pydantic Models ===

class NotificationRequest(BaseModel):
    """通知请求"""
    user_id: int = Field(..., description="用户ID")
    event_type: str = Field(..., description="事件类型")
    data: Dict = Field(..., description="事件数据")
    notification_types: List[NotificationType] = Field(
        default=[NotificationType.EMAIL],
        description="通知类型列表"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "user_id": 1001,
                "event_type": "payment_success",
                "data": {
                    "payment_id": "PAY-123",
                    "order_id": "ORD-456",
                    "amount": 99.99
                },
                "notification_types": ["email", "push"]
            }
        }


class NotificationResponse(BaseModel):
    """通知响应"""
    notification_id: str
    user_id: int
    status: NotificationStatus
    message: str


# === Service Setup ===

def setup_telemetry(service_name: str = "notification-service") -> tuple:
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
notification_counter = meter.create_counter(
    "notification.sent.total",
    description="Total notifications sent",
    unit="1"
)

notification_failure_counter = meter.create_counter(
    "notification.failures.total",
    description="Total notification failures",
    unit="1"
)

notification_duration_histogram = meter.create_histogram(
    "notification.processing.duration",
    description="Notification processing duration",
    unit="ms"
)

queue_size_gauge = meter.create_up_down_counter(
    "notification.queue.size",
    description="Notification queue size",
    unit="1"
)

# FastAPI app
app = FastAPI(title="Notification Service", version="1.0.0")
FastAPIInstrumentor.instrument_app(app)


# === Notification Templates ===

NOTIFICATION_TEMPLATES = {
    NotificationChannel.ORDER_CONFIRMATION: {
        "email_subject": "Order Confirmation - Order #{order_id}",
        "email_body": """
Dear Customer,

Your order has been confirmed!

Order ID: {order_id}
Total Amount: ${amount}
Items: {items_count} item(s)

Thank you for your purchase!
        """,
        "sms_body": "Your order #{order_id} has been confirmed. Total: ${amount}",
        "push_title": "Order Confirmed",
        "push_body": "Your order #{order_id} is being processed"
    },
    NotificationChannel.PAYMENT_SUCCESS: {
        "email_subject": "Payment Successful - Payment #{payment_id}",
        "email_body": """
Dear Customer,

Your payment has been processed successfully!

Payment ID: {payment_id}
Order ID: {order_id}
Amount: ${amount}

Thank you!
        """,
        "sms_body": "Payment of ${amount} for order #{order_id} was successful",
        "push_title": "Payment Successful",
        "push_body": "Your payment of ${amount} has been processed"
    },
    NotificationChannel.PAYMENT_FAILED: {
        "email_subject": "Payment Failed - Order #{order_id}",
        "email_body": """
Dear Customer,

Unfortunately, your payment could not be processed.

Order ID: {order_id}
Reason: {reason}

Please try again or contact support.
        """,
        "sms_body": "Payment for order #{order_id} failed. Please try again.",
        "push_title": "Payment Failed",
        "push_body": "Payment could not be processed. Please try again."
    },
    NotificationChannel.SHIPPING_UPDATE: {
        "email_subject": "Your Order is On Its Way - Order #{order_id}",
        "email_body": """
Dear Customer,

Your order has been shipped!

Order ID: {order_id}
Tracking Number: {tracking_number}
Estimated Delivery: {estimated_delivery}

Track your package: {tracking_url}
        """,
        "sms_body": "Your order #{order_id} has shipped. Track: {tracking_number}",
        "push_title": "Order Shipped",
        "push_body": "Your order is on its way! Track: {tracking_number}"
    },
}


# === Notification Providers ===

class EmailProvider:
    """邮件提供商(模拟)"""
    
    def send(self, to: str, subject: str, body: str, tracer: trace.Tracer) -> bool:
        """发送邮件"""
        with tracer.start_as_current_span("email.send") as span:
            span.set_attribute("messaging.system", "email")
            span.set_attribute("messaging.destination", to)
            span.set_attribute("email.subject", subject)
            
            # 模拟发送延迟
            time.sleep(random.uniform(0.05, 0.15))
            
            # 模拟95%成功率
            success = random.random() < 0.95
            
            if success:
                span.set_attribute("email.sent", True)
                span.set_status(trace.Status(trace.StatusCode.OK))
                logger.info(f"Email sent to {to}: {subject}")
                return True
            else:
                span.set_attribute("email.sent", False)
                span.set_attribute("error", True)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description="Email sending failed"
                ))
                logger.warning(f"Failed to send email to {to}")
                return False


class SMSProvider:
    """短信提供商(模拟)"""
    
    def send(self, to: str, message: str, tracer: trace.Tracer) -> bool:
        """发送短信"""
        with tracer.start_as_current_span("sms.send") as span:
            span.set_attribute("messaging.system", "sms")
            span.set_attribute("messaging.destination", to)
            span.set_attribute("sms.length", len(message))
            
            # 模拟发送延迟
            time.sleep(random.uniform(0.03, 0.10))
            
            # 模拟90%成功率
            success = random.random() < 0.90
            
            if success:
                span.set_attribute("sms.sent", True)
                span.set_status(trace.Status(trace.StatusCode.OK))
                logger.info(f"SMS sent to {to}")
                return True
            else:
                span.set_attribute("sms.sent", False)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description="SMS sending failed"
                ))
                logger.warning(f"Failed to send SMS to {to}")
                return False


class PushProvider:
    """推送通知提供商(模拟)"""
    
    def send(self, user_id: int, title: str, body: str, tracer: trace.Tracer) -> bool:
        """发送推送通知"""
        with tracer.start_as_current_span("push.send") as span:
            span.set_attribute("messaging.system", "push_notification")
            span.set_attribute("push.user_id", user_id)
            span.set_attribute("push.title", title)
            
            # 模拟发送延迟
            time.sleep(random.uniform(0.02, 0.08))
            
            # 模拟92%成功率
            success = random.random() < 0.92
            
            if success:
                span.set_attribute("push.sent", True)
                span.set_status(trace.Status(trace.StatusCode.OK))
                logger.info(f"Push notification sent to user {user_id}")
                return True
            else:
                span.set_attribute("push.sent", False)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description="Push notification failed"
                ))
                logger.warning(f"Failed to send push to user {user_id}")
                return False


# Providers
email_provider = EmailProvider()
sms_provider = SMSProvider()
push_provider = PushProvider()

# In-memory notification storage
notifications_db: Dict[str, Dict] = {}

# Mock user database (在实际应用中应从用户服务获取)
MOCK_USERS = {
    1001: {
        "email": "user1001@example.com",
        "phone": "+1-555-0001",
        "name": "John Doe"
    },
    1002: {
        "email": "user1002@example.com",
        "phone": "+1-555-0002",
        "name": "Jane Smith"
    },
}


# === Notification Processing ===

def process_notification(
    notification_id: str,
    user_id: int,
    event_type: str,
    data: Dict,
    notification_types: List[NotificationType]
):
    """
    处理通知(后台任务)
    
    Args:
        notification_id: 通知ID
        user_id: 用户ID
        event_type: 事件类型
        data: 事件数据
        notification_types: 通知类型列表
    """
    start_time = time.time()
    
    with tracer.start_as_current_span("process_notification") as span:
        span.set_attribute("notification.id", notification_id)
        span.set_attribute("notification.user_id", user_id)
        span.set_attribute("notification.event_type", event_type)
        span.set_attribute("notification.types", ",".join(notification_types))
        
        # Update status
        notifications_db[notification_id]["status"] = NotificationStatus.PROCESSING
        
        try:
            # Get user info
            user = MOCK_USERS.get(user_id)
            if not user:
                span.set_attribute("user.found", False)
                raise ValueError(f"User {user_id} not found")
            
            span.set_attribute("user.found", True)
            span.set_attribute("user.email", user["email"])
            
            # Get template (如果存在)
            channel = NotificationChannel(event_type) if event_type in NotificationChannel.__members__.values() else None
            template = NOTIFICATION_TEMPLATES.get(channel, {})
            
            # Format messages
            formatted_data = {k: str(v) for k, v in data.items()}
            
            results = {}
            
            # Send notifications
            for notif_type in notification_types:
                with tracer.start_as_current_span(f"send_{notif_type}") as type_span:
                    type_span.set_attribute("notification.type", notif_type.value)
                    
                    success = False
                    
                    if notif_type == NotificationType.EMAIL:
                        subject = template.get("email_subject", "Notification").format(**formatted_data)
                        body = template.get("email_body", json.dumps(data)).format(**formatted_data)
                        success = email_provider.send(user["email"], subject, body, tracer)
                    
                    elif notif_type == NotificationType.SMS:
                        message = template.get("sms_body", json.dumps(data)).format(**formatted_data)
                        success = sms_provider.send(user["phone"], message, tracer)
                    
                    elif notif_type == NotificationType.PUSH:
                        title = template.get("push_title", "Notification").format(**formatted_data)
                        body = template.get("push_body", json.dumps(data)).format(**formatted_data)
                        success = push_provider.send(user_id, title, body, tracer)
                    
                    results[notif_type.value] = success
                    
                    # Record metrics
                    if success:
                        notification_counter.add(1, {
                            "notification.type": notif_type.value,
                            "notification.event_type": event_type
                        })
                    else:
                        notification_failure_counter.add(1, {
                            "notification.type": notif_type.value,
                            "notification.event_type": event_type
                        })
            
            # Update notification status
            all_success = all(results.values())
            
            if all_success:
                notifications_db[notification_id]["status"] = NotificationStatus.SENT
                span.set_status(trace.Status(trace.StatusCode.OK))
            else:
                notifications_db[notification_id]["status"] = NotificationStatus.FAILED
                span.set_attribute("partial_success", True)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description="Some notifications failed"
                ))
            
            notifications_db[notification_id]["results"] = results
            notifications_db[notification_id]["sent_at"] = time.time()
            
            # Record duration
            duration_ms = (time.time() - start_time) * 1000
            notification_duration_histogram.record(
                duration_ms,
                {"notification.event_type": event_type}
            )
            
            span.add_event("Notification processing completed", {
                "results": str(results),
                "duration_ms": duration_ms
            })
        
        except Exception as e:
            notifications_db[notification_id]["status"] = NotificationStatus.FAILED
            notifications_db[notification_id]["error"] = str(e)
            
            span.record_exception(e)
            span.set_status(trace.Status(
                trace.StatusCode.ERROR,
                description=str(e)
            ))
            
            logger.error(f"Notification processing error: {e}", exc_info=True)


# === API Endpoints ===

@app.get("/health")
async def health_check():
    """健康检查"""
    return {"status": "healthy", "service": "notification-service"}


@app.post("/notifications", response_model=NotificationResponse)
async def create_notification(
    notification_request: NotificationRequest,
    background_tasks: BackgroundTasks,
    request: Request
):
    """
    创建通知
    
    通知将异步处理。
    """
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "create_notification",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute(SpanAttributes.HTTP_METHOD, "POST")
        span.set_attribute(SpanAttributes.HTTP_ROUTE, "/notifications")
        span.set_attribute("notification.user_id", notification_request.user_id)
        span.set_attribute("notification.event_type", notification_request.event_type)
        
        # Create notification record
        notification_id = f"NOTIF-{random.randint(100000, 999999)}"
        
        notification_data = {
            "notification_id": notification_id,
            "user_id": notification_request.user_id,
            "event_type": notification_request.event_type,
            "data": notification_request.data,
            "notification_types": [t.value for t in notification_request.notification_types],
            "status": NotificationStatus.PENDING,
            "created_at": time.time()
        }
        
        notifications_db[notification_id] = notification_data
        
        # Queue processing
        queue_size_gauge.add(1)
        
        background_tasks.add_task(
            process_notification,
            notification_id,
            notification_request.user_id,
            notification_request.event_type,
            notification_request.data,
            notification_request.notification_types
        )
        
        span.set_attribute("notification.id", notification_id)
        span.set_attribute("notification.queued", True)
        span.add_event("Notification queued for processing")
        
        queue_size_gauge.add(-1)
        
        return NotificationResponse(
            notification_id=notification_id,
            user_id=notification_request.user_id,
            status=NotificationStatus.PENDING,
            message="Notification queued for processing"
        )


@app.get("/notifications/{notification_id}")
async def get_notification(notification_id: str, request: Request):
    """获取通知状态"""
    ctx = extract(dict(request.headers))
    
    with tracer.start_as_current_span(
        "get_notification",
        context=ctx,
        kind=trace.SpanKind.SERVER
    ) as span:
        span.set_attribute("notification.id", notification_id)
        
        if notification_id not in notifications_db:
            span.set_attribute("notification.found", False)
            raise HTTPException(status_code=404, detail="Notification not found")
        
        notification = notifications_db[notification_id]
        span.set_attribute("notification.found", True)
        span.set_attribute("notification.status", notification["status"])
        
        return notification


if __name__ == "__main__":
    import json
    
    port = int(os.getenv("PORT", 8003))
    uvicorn.run(
        "notification_service:app",
        host="0.0.0.0",
        port=port,
        log_level="info",
        reload=False
    )

