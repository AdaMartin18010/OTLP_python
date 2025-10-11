"""
AWS Lambda FaaS语义约定示例

展示如何使用OpenTelemetry标准的FaaS(Function as a Service)语义约定追踪Lambda函数。

参考标准:
- OpenTelemetry Semantic Conventions for FaaS
- https://opentelemetry.io/docs/specs/semconv/faas/

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import os
import json
import time
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.semconv.trace import SpanAttributes

logger = logging.getLogger(__name__)


def setup_lambda_telemetry(function_name: str = "my-lambda-function") -> trace.Tracer:
    """
    设置Lambda函数的OpenTelemetry
    
    Args:
        function_name: Lambda函数名称
    
    Returns:
        配置好的Tracer
    """
    # 从Lambda环境变量获取信息
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: function_name,
        ResourceAttributes.SERVICE_VERSION: os.getenv("AWS_LAMBDA_FUNCTION_VERSION", "$LATEST"),
        
        # FaaS属性
        ResourceAttributes.FAAS_NAME: function_name,
        ResourceAttributes.FAAS_VERSION: os.getenv("AWS_LAMBDA_FUNCTION_VERSION", "$LATEST"),
        ResourceAttributes.FAAS_INSTANCE: os.getenv("AWS_LAMBDA_LOG_STREAM_NAME", "unknown"),
        
        # 云平台属性
        ResourceAttributes.CLOUD_PROVIDER: "aws",
        ResourceAttributes.CLOUD_PLATFORM: "aws_lambda",
        ResourceAttributes.CLOUD_REGION: os.getenv("AWS_REGION", "us-east-1"),
        ResourceAttributes.CLOUD_ACCOUNT_ID: os.getenv("AWS_ACCOUNT_ID", "unknown"),
    })
    
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    return trace.get_tracer(__name__)


class LambdaInvocation:
    """
    Lambda调用追踪包装器
    
    自动添加FaaS语义约定属性到Lambda函数调用。
    
    Example:
        >>> tracer = setup_lambda_telemetry()
        >>> invocation = LambdaInvocation(tracer, context)
        >>> with invocation.trace_invocation(event) as span:
        ...     # Lambda handler logic
        ...     return {"statusCode": 200}
    """
    
    def __init__(self, tracer: trace.Tracer, context: Any):
        """
        初始化Lambda调用追踪
        
        Args:
            tracer: OpenTelemetry tracer
            context: Lambda context对象
        """
        self.tracer = tracer
        self.context = context
    
    def trace_invocation(self, event: Dict[str, Any]):
        """
        创建Lambda调用的追踪span
        
        Args:
            event: Lambda事件
        
        Returns:
            Span上下文管理器
        """
        # 确定触发器类型
        trigger_type = self._detect_trigger_type(event)
        
        # 创建span
        span = self.tracer.start_span(
            f"{self.context.function_name}",
            kind=trace.SpanKind.SERVER
        )
        
        # === 标准FaaS语义约定属性 ===
        
        # 1. FaaS基础属性
        span.set_attribute(SpanAttributes.FAAS_TRIGGER, trigger_type)
        span.set_attribute("faas.execution", self.context.request_id)
        span.set_attribute("faas.coldstart", self._is_cold_start())
        
        # 2. 函数属性
        span.set_attribute(SpanAttributes.FAAS_NAME, self.context.function_name)
        span.set_attribute(SpanAttributes.FAAS_VERSION, self.context.function_version)
        span.set_attribute("faas.memory_limit_mb", self.context.memory_limit_in_mb)
        
        # 3. 云平台属性
        span.set_attribute(SpanAttributes.CLOUD_PROVIDER, "aws")
        span.set_attribute(SpanAttributes.CLOUD_PLATFORM, "aws_lambda")
        span.set_attribute(SpanAttributes.CLOUD_REGION, os.getenv("AWS_REGION", "unknown"))
        
        # 4. 根据触发器类型添加特定属性
        self._add_trigger_specific_attributes(span, trigger_type, event)
        
        return span
    
    def _detect_trigger_type(self, event: Dict[str, Any]) -> str:
        """
        检测Lambda触发器类型
        
        Args:
            event: Lambda事件
        
        Returns:
            触发器类型字符串
        """
        # API Gateway
        if "requestContext" in event and "http" in event["requestContext"]:
            return "http"
        
        # ALB (Application Load Balancer)
        if "requestContext" in event and "elb" in event["requestContext"]:
            return "http"
        
        # S3
        if "Records" in event and event["Records"]:
            if event["Records"][0].get("eventSource") == "aws:s3":
                return "datasource"
        
        # DynamoDB Streams
        if "Records" in event and event["Records"]:
            if event["Records"][0].get("eventSource") == "aws:dynamodb":
                return "datasource"
        
        # SQS
        if "Records" in event and event["Records"]:
            if event["Records"][0].get("eventSource") == "aws:sqs":
                return "pubsub"
        
        # SNS
        if "Records" in event and event["Records"]:
            if event["Records"][0].get("EventSource") == "aws:sns":
                return "pubsub"
        
        # EventBridge (CloudWatch Events)
        if "source" in event and "detail-type" in event:
            return "other"
        
        # CloudWatch Logs
        if "awslogs" in event:
            return "other"
        
        return "other"
    
    def _is_cold_start(self) -> bool:
        """
        检测是否为冷启动
        
        Returns:
            True if cold start
        """
        # 简化实现：检查是否是首次初始化
        # 实际应用中需要更复杂的逻辑
        if not hasattr(self, '_initialized'):
            self._initialized = True
            return True
        return False
    
    def _add_trigger_specific_attributes(
        self,
        span: trace.Span,
        trigger_type: str,
        event: Dict[str, Any]
    ):
        """
        添加触发器特定的属性
        
        Args:
            span: 当前span
            trigger_type: 触发器类型
            event: Lambda事件
        """
        if trigger_type == "http":
            # HTTP触发器属性 (API Gateway, ALB)
            self._add_http_attributes(span, event)
        
        elif trigger_type == "datasource":
            # 数据源触发器属性 (S3, DynamoDB)
            self._add_datasource_attributes(span, event)
        
        elif trigger_type == "pubsub":
            # Pub/Sub触发器属性 (SQS, SNS)
            self._add_pubsub_attributes(span, event)
    
    def _add_http_attributes(self, span: trace.Span, event: Dict[str, Any]):
        """添加HTTP触发器属性"""
        # API Gateway或ALB
        if "requestContext" in event:
            request_context = event["requestContext"]
            
            # HTTP方法和路径
            if "http" in request_context:
                http_ctx = request_context["http"]
                span.set_attribute(SpanAttributes.HTTP_METHOD, http_ctx.get("method", "unknown"))
                span.set_attribute(SpanAttributes.HTTP_ROUTE, http_ctx.get("path", "/"))
                span.set_attribute(SpanAttributes.HTTP_USER_AGENT, event.get("headers", {}).get("user-agent", ""))
                
                # 客户端IP
                source_ip = http_ctx.get("sourceIp")
                if source_ip:
                    span.set_attribute(SpanAttributes.NET_PEER_IP, source_ip)
            
            # API Gateway特定
            if "apiId" in request_context:
                span.set_attribute("faas.trigger.api_gateway.api_id", request_context["apiId"])
                span.set_attribute("faas.trigger.api_gateway.stage", request_context.get("stage", ""))
    
    def _add_datasource_attributes(self, span: trace.Span, event: Dict[str, Any]):
        """添加数据源触发器属性"""
        if "Records" not in event or not event["Records"]:
            return
        
        record = event["Records"][0]
        event_source = record.get("eventSource", "")
        
        if event_source == "aws:s3":
            # S3触发器
            s3_info = record.get("s3", {})
            bucket = s3_info.get("bucket", {}).get("name", "")
            key = s3_info.get("object", {}).get("key", "")
            
            span.set_attribute("faas.document.collection", bucket)
            span.set_attribute("faas.document.name", key)
            span.set_attribute("faas.document.operation", record.get("eventName", ""))
            span.set_attribute("faas.document.time", record.get("eventTime", ""))
        
        elif event_source == "aws:dynamodb":
            # DynamoDB Streams触发器
            dynamodb = record.get("dynamodb", {})
            
            span.set_attribute("faas.document.collection", record.get("eventSourceARN", "").split("/")[-3])
            span.set_attribute("faas.document.operation", record.get("eventName", ""))
            span.set_attribute("faas.document.time", dynamodb.get("ApproximateCreationDateTime", ""))
    
    def _add_pubsub_attributes(self, span: trace.Span, event: Dict[str, Any]):
        """添加Pub/Sub触发器属性"""
        if "Records" not in event or not event["Records"]:
            return
        
        record = event["Records"][0]
        event_source = record.get("eventSource", "")
        
        if event_source == "aws:sqs":
            # SQS触发器
            span.set_attribute("messaging.system", "aws_sqs")
            span.set_attribute("messaging.source.name", record.get("eventSourceARN", "").split(":")[-1])
            span.set_attribute("messaging.message.id", record.get("messageId", ""))
            span.set_attribute("messaging.operation", "receive")
        
        elif event_source == "aws:sns":
            # SNS触发器
            sns = record.get("Sns", {})
            span.set_attribute("messaging.system", "aws_sns")
            span.set_attribute("messaging.source.name", sns.get("TopicArn", "").split(":")[-1])
            span.set_attribute("messaging.message.id", sns.get("MessageId", ""))
            span.set_attribute("messaging.operation", "receive")


def lambda_handler_instrumented(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    带instrumentation的Lambda handler示例
    
    Args:
        event: Lambda事件
        context: Lambda上下文
    
    Returns:
        Lambda响应
    """
    # 设置遥测
    tracer = setup_lambda_telemetry(context.function_name)
    
    # 创建调用追踪
    invocation = LambdaInvocation(tracer, context)
    
    with invocation.trace_invocation(event) as span:
        try:
            # 记录调用开始
            span.add_event("invocation.start", {
                "timestamp": datetime.now().isoformat(),
                "remaining_time_ms": context.get_remaining_time_in_millis()
            })
            
            # === 业务逻辑 ===
            logger.info(f"Processing event: {json.dumps(event)}")
            
            # 模拟处理
            result = process_event(event, tracer, span)
            
            # 记录成功
            span.set_status(trace.Status(trace.StatusCode.OK))
            span.add_event("invocation.success", {
                "result_size": len(json.dumps(result))
            })
            
            return result
            
        except Exception as e:
            # 记录错误
            span.record_exception(e)
            span.set_status(trace.Status(
                trace.StatusCode.ERROR,
                description=str(e)
            ))
            
            logger.error(f"Lambda invocation failed: {e}", exc_info=True)
            
            return {
                "statusCode": 500,
                "body": json.dumps({"error": str(e)})
            }
        
        finally:
            # 记录调用结束
            span.add_event("invocation.end", {
                "duration_ms": span.end_time - span.start_time if span.end_time else 0,
                "remaining_time_ms": context.get_remaining_time_in_millis()
            })


def process_event(event: Dict[str, Any], tracer: trace.Tracer, parent_span: trace.Span) -> Dict[str, Any]:
    """
    处理Lambda事件的业务逻辑
    
    Args:
        event: Lambda事件
        tracer: OpenTelemetry tracer
        parent_span: 父span
    
    Returns:
        处理结果
    """
    # 创建子span用于业务处理
    with tracer.start_as_current_span(
        "process-business-logic",
        context=trace.set_span_in_context(parent_span)
    ) as span:
        # 检测事件类型
        if "body" in event:
            # API Gateway请求
            span.set_attribute("event.type", "api_gateway")
            body = json.loads(event["body"]) if isinstance(event["body"], str) else event["body"]
            
            # 处理API请求
            time.sleep(0.05)  # 模拟处理
            
            return {
                "statusCode": 200,
                "headers": {"Content-Type": "application/json"},
                "body": json.dumps({
                    "message": "Success",
                    "processed_at": datetime.now().isoformat()
                })
            }
        
        elif "Records" in event:
            # 事件驱动(SQS, SNS, S3, DynamoDB)
            span.set_attribute("event.type", "records")
            span.set_attribute("records.count", len(event["Records"]))
            
            # 处理每条记录
            for i, record in enumerate(event["Records"]):
                with tracer.start_as_current_span(f"process-record-{i}") as record_span:
                    record_span.set_attribute("record.index", i)
                    time.sleep(0.02)  # 模拟处理
            
            return {
                "statusCode": 200,
                "body": json.dumps({
                    "message": f"Processed {len(event['Records'])} records"
                })
            }
        
        else:
            # 其他类型
            span.set_attribute("event.type", "other")
            time.sleep(0.03)
            
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "Event processed"})
            }


# === 模拟Lambda环境 ===

class MockLambdaContext:
    """模拟Lambda上下文"""
    
    def __init__(self, function_name: str = "my-function"):
        self.function_name = function_name
        self.function_version = "$LATEST"
        self.invoked_function_arn = f"arn:aws:lambda:us-east-1:123456789012:function:{function_name}"
        self.memory_limit_in_mb = 128
        self.request_id = "52fdfc07-2182-154f-163f-5f0f9a621d72"
        self.log_group_name = f"/aws/lambda/{function_name}"
        self.log_stream_name = "2024/10/11/[$LATEST]abcdef123456"
        self._remaining_time_ms = 30000
    
    def get_remaining_time_in_millis(self):
        """获取剩余执行时间"""
        self._remaining_time_ms -= 100
        return max(0, self._remaining_time_ms)


def demonstrate_lambda_tracing():
    """演示Lambda函数的FaaS追踪"""
    
    print("=" * 80)
    print("AWS Lambda FaaS OpenTelemetry追踪示例")
    print("=" * 80)
    print()
    
    # 设置环境变量(模拟Lambda环境)
    os.environ["AWS_REGION"] = "us-east-1"
    os.environ["AWS_LAMBDA_FUNCTION_VERSION"] = "$LATEST"
    
    # 创建模拟上下文
    context = MockLambdaContext("order-processor")
    
    # 示例1: API Gateway触发
    print("1. API Gateway触发")
    print("-" * 80)
    
    api_gateway_event = {
        "requestContext": {
            "http": {
                "method": "POST",
                "path": "/orders",
                "sourceIp": "203.0.113.1"
            },
            "apiId": "api123",
            "stage": "prod"
        },
        "headers": {
            "user-agent": "Mozilla/5.0"
        },
        "body": json.dumps({"order_id": "ORD-123", "amount": 99.99})
    }
    
    response = lambda_handler_instrumented(api_gateway_event, context)
    print(f"Response: {json.dumps(response, indent=2)}")
    
    # 示例2: S3触发
    print("\n2. S3触发")
    print("-" * 80)
    
    s3_event = {
        "Records": [{
            "eventSource": "aws:s3",
            "eventName": "ObjectCreated:Put",
            "eventTime": datetime.now().isoformat(),
            "s3": {
                "bucket": {"name": "my-bucket"},
                "object": {"key": "uploads/image.jpg", "size": 1024000}
            }
        }]
    }
    
    context.request_id = "new-request-id-456"
    response = lambda_handler_instrumented(s3_event, context)
    print(f"Response: {json.dumps(response, indent=2)}")
    
    # 示例3: SQS触发
    print("\n3. SQS触发")
    print("-" * 80)
    
    sqs_event = {
        "Records": [
            {
                "eventSource": "aws:sqs",
                "messageId": "msg-123",
                "eventSourceARN": "arn:aws:sqs:us-east-1:123456789012:my-queue",
                "body": json.dumps({"task": "process_order", "order_id": "ORD-456"})
            },
            {
                "eventSource": "aws:sqs",
                "messageId": "msg-456",
                "eventSourceARN": "arn:aws:sqs:us-east-1:123456789012:my-queue",
                "body": json.dumps({"task": "send_notification", "user_id": "USER-789"})
            }
        ]
    }
    
    context.request_id = "yet-another-request-id"
    response = lambda_handler_instrumented(sqs_event, context)
    print(f"Response: {json.dumps(response, indent=2)}")
    
    # 强制刷新
    print("\n4. 刷新spans")
    print("-" * 80)
    trace.get_tracer_provider().force_flush()
    
    print()
    print("=" * 80)
    print("✅ Lambda FaaS追踪示例完成!")
    print("=" * 80)
    print()
    print("关键FaaS属性:")
    print("- faas.trigger: http | datasource | pubsub | timer | other")
    print("- faas.execution: Lambda请求ID")
    print("- faas.coldstart: true/false")
    print("- faas.name: 函数名称")
    print("- faas.version: 函数版本")
    print()
    print("触发器特定属性:")
    print("HTTP: http.method, http.route, net.peer.ip")
    print("DataSource: faas.document.collection, faas.document.operation")
    print("PubSub: messaging.system, messaging.source.name")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    demonstrate_lambda_tracing()

