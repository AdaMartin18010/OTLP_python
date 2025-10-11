"""
Kafka消息队列语义约定示例

展示如何使用OpenTelemetry标准的Kafka语义约定进行消息追踪。

参考标准:
- OpenTelemetry Semantic Conventions for Messaging
- https://opentelemetry.io/docs/specs/semconv/messaging/

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import time
import json
import logging
from typing import Optional, Dict, Any
from datetime import datetime

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.propagate import inject, extract
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

logger = logging.getLogger(__name__)


# 配置OpenTelemetry
def setup_telemetry(service_name: str) -> trace.Tracer:
    """设置OpenTelemetry"""
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    return trace.get_tracer(__name__)


class KafkaProducerInstrumented:
    """
    带OpenTelemetry instrumentation的Kafka生产者示例
    
    展示如何在发送消息时创建正确的span并注入trace context。
    """
    
    def __init__(self, tracer: trace.Tracer, bootstrap_servers: str = "localhost:9092"):
        """
        初始化Kafka生产者
        
        Args:
            tracer: OpenTelemetry tracer
            bootstrap_servers: Kafka broker地址
        """
        self.tracer = tracer
        self.bootstrap_servers = bootstrap_servers
        
        # 实际应用中,这里会初始化真实的Kafka客户端
        # from kafka import KafkaProducer
        # self.producer = KafkaProducer(bootstrap_servers=bootstrap_servers)
        
        logger.info(f"Kafka producer initialized: {bootstrap_servers}")
    
    def send(self, topic: str, message: Dict[str, Any], key: Optional[str] = None):
        """
        发送消息到Kafka topic
        
        Args:
            topic: Kafka topic名称
            message: 消息内容(dict)
            key: 消息key(可选)
        """
        # 创建producer span
        with self.tracer.start_as_current_span(
            f"{topic} send",
            kind=trace.SpanKind.PRODUCER
        ) as span:
            # === 标准Kafka语义约定属性 ===
            
            # 1. Messaging系统属性
            span.set_attribute(SpanAttributes.MESSAGING_SYSTEM, "kafka")
            span.set_attribute(SpanAttributes.MESSAGING_OPERATION, "publish")
            
            # 2. Destination属性
            span.set_attribute(SpanAttributes.MESSAGING_DESTINATION_NAME, topic)
            span.set_attribute(SpanAttributes.MESSAGING_DESTINATION_KIND, "topic")
            
            # 3. Kafka特定属性
            span.set_attribute("messaging.kafka.destination.partition", 0)  # 实际应该从broker获取
            
            # 4. 消息属性
            message_id = f"msg-{int(time.time() * 1000)}"
            span.set_attribute(SpanAttributes.MESSAGING_MESSAGE_ID, message_id)
            
            if key:
                span.set_attribute("messaging.kafka.message.key", key)
            
            # 5. 消息大小
            message_bytes = json.dumps(message).encode()
            span.set_attribute(SpanAttributes.MESSAGING_MESSAGE_PAYLOAD_SIZE_BYTES, len(message_bytes))
            
            # 6. 网络属性
            span.set_attribute(SpanAttributes.NET_PEER_NAME, self.bootstrap_servers.split(":")[0])
            span.set_attribute(SpanAttributes.NET_PEER_PORT, int(self.bootstrap_servers.split(":")[1]))
            
            # === 注入trace context到消息headers ===
            headers = {}
            inject(headers)  # 自动注入traceparent等headers
            
            # 实际发送(这里模拟)
            logger.info(f"Sending message to topic '{topic}': {message}")
            logger.debug(f"Message headers: {headers}")
            
            # 在实际应用中:
            # self.producer.send(
            #     topic=topic,
            #     value=message_bytes,
            #     key=key.encode() if key else None,
            #     headers=[(k, v.encode()) for k, v in headers.items()]
            # )
            
            # 记录发送事件
            span.add_event("message.sent", {
                "message.id": message_id,
                "message.size": len(message_bytes),
                "topic": topic
            })


class KafkaConsumerInstrumented:
    """
    带OpenTelemetry instrumentation的Kafka消费者示例
    
    展示如何在消费消息时提取trace context并创建正确的span。
    """
    
    def __init__(
        self,
        tracer: trace.Tracer,
        topic: str,
        group_id: str = "default-group",
        bootstrap_servers: str = "localhost:9092"
    ):
        """
        初始化Kafka消费者
        
        Args:
            tracer: OpenTelemetry tracer
            topic: 订阅的Kafka topic
            group_id: 消费者组ID
            bootstrap_servers: Kafka broker地址
        """
        self.tracer = tracer
        self.topic = topic
        self.group_id = group_id
        self.bootstrap_servers = bootstrap_servers
        
        # 实际应用中,这里会初始化真实的Kafka客户端
        # from kafka import KafkaConsumer
        # self.consumer = KafkaConsumer(
        #     topic,
        #     bootstrap_servers=bootstrap_servers,
        #     group_id=group_id
        # )
        
        logger.info(f"Kafka consumer initialized: topic={topic}, group={group_id}")
    
    def process_message(self, message: Dict[str, Any], headers: Dict[str, str]):
        """
        处理接收到的消息
        
        Args:
            message: 消息内容
            headers: 消息headers(包含trace context)
        """
        # === 从headers提取trace context ===
        context = extract(headers)
        
        # 创建consumer span,链接到producer span
        with self.tracer.start_as_current_span(
            f"{self.topic} receive",
            context=context,
            kind=trace.SpanKind.CONSUMER
        ) as span:
            # === 标准Kafka语义约定属性 ===
            
            # 1. Messaging系统属性
            span.set_attribute(SpanAttributes.MESSAGING_SYSTEM, "kafka")
            span.set_attribute(SpanAttributes.MESSAGING_OPERATION, "receive")
            
            # 2. Source属性
            span.set_attribute(SpanAttributes.MESSAGING_SOURCE_NAME, self.topic)
            span.set_attribute(SpanAttributes.MESSAGING_SOURCE_KIND, "topic")
            
            # 3. Consumer属性
            span.set_attribute("messaging.kafka.consumer.group", self.group_id)
            span.set_attribute("messaging.kafka.source.partition", 0)
            
            # 4. 消息属性
            message_id = message.get("id", "unknown")
            span.set_attribute(SpanAttributes.MESSAGING_MESSAGE_ID, message_id)
            
            # 5. 消息大小
            message_bytes = json.dumps(message).encode()
            span.set_attribute(
                SpanAttributes.MESSAGING_MESSAGE_PAYLOAD_SIZE_BYTES,
                len(message_bytes)
            )
            
            # 6. 网络属性
            span.set_attribute(SpanAttributes.NET_PEER_NAME, self.bootstrap_servers.split(":")[0])
            span.set_attribute(SpanAttributes.NET_PEER_PORT, int(self.bootstrap_servers.split(":")[1]))
            
            # === 业务逻辑处理 ===
            logger.info(f"Processing message from topic '{self.topic}': {message}")
            
            try:
                # 实际的业务处理逻辑
                self._handle_message(message, span)
                
                span.set_status(trace.Status(trace.StatusCode.OK))
                span.add_event("message.processed", {
                    "message.id": message_id
                })
                
            except Exception as e:
                # 记录异常
                span.record_exception(e)
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                ))
                logger.error(f"Failed to process message: {e}")
                raise
    
    def _handle_message(self, message: Dict[str, Any], parent_span: trace.Span):
        """
        实际的消息处理逻辑
        
        Args:
            message: 消息内容
            parent_span: 父span
        """
        # 创建子span用于业务处理
        with self.tracer.start_as_current_span(
            "process-business-logic",
            context=trace.set_span_in_context(parent_span)
        ) as span:
            span.set_attribute("message.type", message.get("type", "unknown"))
            
            # 模拟业务处理
            time.sleep(0.1)
            
            logger.info(f"Business logic processed: {message.get('type')}")


def demonstrate_kafka_tracing():
    """演示Kafka消息的端到端追踪"""
    
    print("=" * 80)
    print("Kafka消息队列OpenTelemetry追踪示例")
    print("=" * 80)
    print()
    
    # 1. 设置生产者服务的遥测
    print("1. 设置Producer服务")
    print("-" * 80)
    producer_tracer = setup_telemetry("kafka-producer-service")
    producer = KafkaProducerInstrumented(producer_tracer, "localhost:9092")
    
    # 2. 发送消息
    print("\n2. 发送消息到Kafka")
    print("-" * 80)
    
    messages = [
        {
            "id": "msg-001",
            "type": "order.created",
            "data": {
                "order_id": "ORD-12345",
                "user_id": "USER-789",
                "total": 99.99
            },
            "timestamp": datetime.now().isoformat()
        },
        {
            "id": "msg-002",
            "type": "user.registered",
            "data": {
                "user_id": "USER-790",
                "email": "john@example.com"
            },
            "timestamp": datetime.now().isoformat()
        }
    ]
    
    for msg in messages:
        producer.send(
            topic="events",
            message=msg,
            key=msg["id"]
        )
        time.sleep(0.5)
    
    # 3. 设置消费者服务的遥测
    print("\n3. 设置Consumer服务")
    print("-" * 80)
    consumer_tracer = setup_telemetry("kafka-consumer-service")
    consumer = KafkaConsumerInstrumented(
        consumer_tracer,
        topic="events",
        group_id="event-processor-group",
        bootstrap_servers="localhost:9092"
    )
    
    # 4. 消费消息(模拟)
    print("\n4. 消费并处理消息")
    print("-" * 80)
    
    # 模拟从Kafka接收消息(包含trace context headers)
    for msg in messages:
        # 模拟的headers(实际会从Kafka message获取)
        headers = {
            "traceparent": "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01",
            "tracestate": ""
        }
        
        consumer.process_message(msg, headers)
        time.sleep(0.5)
    
    # 5. 强制刷新
    print("\n5. 刷新spans")
    print("-" * 80)
    trace.get_tracer_provider().force_flush()
    
    print()
    print("=" * 80)
    print("✅ Kafka追踪示例完成!")
    print("=" * 80)
    print()
    print("关键点:")
    print("1. Producer使用SpanKind.PRODUCER创建span")
    print("2. 通过inject()将trace context注入到消息headers")
    print("3. Consumer使用extract()从headers提取trace context")
    print("4. Consumer使用SpanKind.CONSUMER创建span,链接到producer span")
    print("5. 使用标准的Kafka语义约定属性")
    print()
    print("标准属性包括:")
    print("- messaging.system: kafka")
    print("- messaging.operation: publish/receive")
    print("- messaging.destination.name: topic名称")
    print("- messaging.kafka.consumer.group: 消费者组")
    print("- messaging.kafka.destination.partition: 分区")
    print("- messaging.message.id: 消息ID")
    print("- messaging.message.payload_size_bytes: 消息大小")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    demonstrate_kafka_tracing()

