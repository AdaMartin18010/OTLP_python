"""
W3C Trace Context 传播器示例

这个示例展示如何使用W3C Trace Context标准在服务间传播追踪上下文。

W3C Trace Context规范:
- traceparent: 00-{trace-id}-{parent-id}-{trace-flags}
- tracestate: 自定义状态信息

Author: OTLP Python实现团队
Date: 2025-10-10
"""

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.propagate import set_global_textmap, get_global_textmap
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.baggage.propagation import W3CBaggagePropagator
from opentelemetry.propagators.composite import CompositeHTTPPropagator
from opentelemetry.semconv.resource import ResourceAttributes
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_telemetry(service_name: str):
    """设置OpenTelemetry"""
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: service_name,
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    provider = TracerProvider(resource=resource)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    trace.set_tracer_provider(provider)
    
    # 设置全局传播器
    set_global_textmap(
        CompositeHTTPPropagator([
            TraceContextTextMapPropagator(),
            W3CBaggagePropagator()
        ])
    )
    
    return provider


def service_a_handler():
    """
    服务A: 创建根Span并传播上下文
    
    模拟HTTP服务器接收请求,处理并调用服务B
    """
    logger.info("=== Service A: Creating root span ===")
    
    tracer = trace.get_tracer("service-a")
    
    with tracer.start_as_current_span("handle-request") as span:
        span.set_attribute("service", "A")
        span.set_attribute("http.method", "POST")
        span.set_attribute("http.target", "/api/orders")
        
        logger.info(f"Service A - Span ID: {format(span.get_span_context().span_id, '016x')}")
        logger.info(f"Service A - Trace ID: {format(span.get_span_context().trace_id, '032x')}")
        
        # 准备传播上下文到服务B
        carrier = {}
        propagator = get_global_textmap()
        propagator.inject(carrier)
        
        logger.info(f"Service A - Injected headers: {carrier}")
        
        # 调用服务B
        service_b_handler(carrier)
        
        span.add_event("request_completed")


def service_b_handler(carrier: dict):
    """
    服务B: 从上下文中提取Span并创建子Span
    
    Args:
        carrier: 包含trace context的字典 (HTTP headers)
    """
    logger.info("\n=== Service B: Extracting context and creating child span ===")
    
    # 从carrier中提取上下文
    propagator = get_global_textmap()
    context = propagator.extract(carrier)
    
    tracer = trace.get_tracer("service-b")
    
    # 使用提取的上下文创建Span
    with tracer.start_as_current_span("process-order", context=context) as span:
        span.set_attribute("service", "B")
        span.set_attribute("order.id", "order-123")
        
        logger.info(f"Service B - Span ID: {format(span.get_span_context().span_id, '016x')}")
        logger.info(f"Service B - Trace ID: {format(span.get_span_context().trace_id, '032x')}")
        logger.info(f"Service B - Parent Span ID: {format(span.parent.span_id if span.parent else 0, '016x')}")
        
        # 调用服务C
        carrier_to_c = {}
        propagator.inject(carrier_to_c, context=context)
        service_c_handler(carrier_to_c)
        
        span.add_event("order_processed")


def service_c_handler(carrier: dict):
    """
    服务C: 继续传播上下文
    """
    logger.info("\n=== Service C: Continuing the trace ===")
    
    # 提取上下文
    propagator = get_global_textmap()
    context = propagator.extract(carrier)
    
    tracer = trace.get_tracer("service-c")
    
    with tracer.start_as_current_span("save-to-database", context=context) as span:
        span.set_attribute("service", "C")
        span.set_attribute("db.system", "postgresql")
        span.set_attribute("db.operation", "INSERT")
        
        logger.info(f"Service C - Span ID: {format(span.get_span_context().span_id, '016x')}")
        logger.info(f"Service C - Trace ID: {format(span.get_span_context().trace_id, '032x')}")
        
        span.add_event("data_saved")


def manual_traceparent_example():
    """
    手动解析和生成traceparent header的示例
    """
    logger.info("\n=== Manual traceparent Example ===")
    
    tracer = trace.get_tracer("manual-example")
    
    with tracer.start_as_current_span("manual-operation") as span:
        ctx = span.get_span_context()
        
        # 手动构建traceparent
        version = "00"
        trace_id = format(ctx.trace_id, '032x')
        span_id = format(ctx.span_id, '016x')
        trace_flags = "01" if ctx.trace_flags.sampled else "00"
        
        traceparent = f"{version}-{trace_id}-{span_id}-{trace_flags}"
        
        logger.info(f"Manual traceparent: {traceparent}")
        logger.info(f"  Version: {version}")
        logger.info(f"  Trace ID: {trace_id}")
        logger.info(f"  Parent ID: {span_id}")
        logger.info(f"  Flags: {trace_flags}")
        
        # 模拟HTTP请求头
        headers = {
            "traceparent": traceparent,
            "tracestate": "vendor1=value1,vendor2=value2"
        }
        
        logger.info(f"HTTP Headers: {headers}")


def http_propagation_example():
    """
    模拟HTTP请求中的上下文传播
    """
    logger.info("\n=== HTTP Propagation Example ===")
    
    tracer = trace.get_tracer("http-client")
    
    # 客户端: 创建请求并注入上下文
    with tracer.start_as_current_span("http-request") as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.url", "http://api.example.com/users")
        
        # 注入到HTTP headers
        headers = {}
        propagator = get_global_textmap()
        propagator.inject(headers)
        
        logger.info("Client - Outgoing HTTP Headers:")
        for key, value in headers.items():
            logger.info(f"  {key}: {value}")
        
        # 模拟服务器接收
        simulate_server_receive(headers)


def simulate_server_receive(headers: dict):
    """
    模拟服务器接收HTTP请求并提取上下文
    """
    logger.info("\nServer - Incoming HTTP Headers:")
    for key, value in headers.items():
        logger.info(f"  {key}: {value}")
    
    # 提取上下文
    propagator = get_global_textmap()
    context = propagator.extract(headers)
    
    tracer = trace.get_tracer("http-server")
    
    with tracer.start_as_current_span("handle-http-request", context=context) as span:
        span.set_attribute("http.method", "GET")
        span.set_attribute("http.target", "/users")
        span.set_attribute("http.status_code", 200)
        
        logger.info(f"Server - Processing request in span: {format(span.get_span_context().span_id, '016x')}")


def baggage_example():
    """
    Baggage传播示例
    
    Baggage用于在服务间传播业务上下文(非敏感数据)
    """
    logger.info("\n=== Baggage Propagation Example ===")
    
    from opentelemetry import baggage
    
    tracer = trace.get_tracer("baggage-example")
    
    # 服务A: 设置baggage
    with tracer.start_as_current_span("service-a-operation") as span:
        # 添加业务上下文到baggage
        ctx = baggage.set_baggage("user.id", "user-123")
        ctx = baggage.set_baggage("tenant.id", "tenant-456", context=ctx)
        ctx = baggage.set_baggage("request.priority", "high", context=ctx)
        
        logger.info("Service A - Set baggage:")
        logger.info(f"  user.id: {baggage.get_baggage('user.id', context=ctx)}")
        logger.info(f"  tenant.id: {baggage.get_baggage('tenant.id', context=ctx)}")
        logger.info(f"  request.priority: {baggage.get_baggage('request.priority', context=ctx)}")
        
        # 注入到carrier
        carrier = {}
        propagator = get_global_textmap()
        propagator.inject(carrier, context=ctx)
        
        logger.info(f"Service A - Injected carrier: {carrier}")
        
        # 调用服务B
        simulate_service_b_baggage(carrier)


def simulate_service_b_baggage(carrier: dict):
    """服务B: 提取baggage"""
    logger.info("\nService B - Extracting baggage:")
    
    # 提取上下文
    propagator = get_global_textmap()
    context = propagator.extract(carrier)
    
    from opentelemetry import baggage
    
    # 读取baggage
    user_id = baggage.get_baggage("user.id", context=context)
    tenant_id = baggage.get_baggage("tenant.id", context=context)
    priority = baggage.get_baggage("request.priority", context=context)
    
    logger.info(f"  user.id: {user_id}")
    logger.info(f"  tenant.id: {tenant_id}")
    logger.info(f"  request.priority: {priority}")
    
    tracer = trace.get_tracer("service-b")
    
    with tracer.start_as_current_span("service-b-operation", context=context) as span:
        # 使用baggage中的信息
        span.set_attribute("user.id", user_id)
        span.set_attribute("tenant.id", tenant_id)
        span.set_attribute("request.priority", priority)
        
        logger.info(f"Service B - Using baggage in span attributes")


def main():
    """主函数"""
    print("=" * 80)
    print("W3C Trace Context 传播器示例")
    print("=" * 80)
    print()
    
    # 设置遥测
    provider = setup_telemetry("trace-context-demo")
    
    try:
        # 1. 基础服务间传播
        print("1. Basic Service-to-Service Propagation")
        print("-" * 80)
        service_a_handler()
        
        # 2. 手动traceparent示例
        print("\n2. Manual traceparent Handling")
        print("-" * 80)
        manual_traceparent_example()
        
        # 3. HTTP传播示例
        print("\n3. HTTP Header Propagation")
        print("-" * 80)
        http_propagation_example()
        
        # 4. Baggage传播示例
        print("\n4. Baggage Propagation")
        print("-" * 80)
        baggage_example()
        
        # 确保导出
        provider.force_flush()
        
        print("\n" + "=" * 80)
        print("✅ All W3C Trace Context examples completed!")
        print("=" * 80)
        print("\nKey concepts:")
        print("1. traceparent: 在服务间传播trace ID和parent span ID")
        print("2. tracestate: 传播自定义vendor状态")
        print("3. baggage: 传播业务上下文(非敏感数据)")
        print("4. Context propagation: 自动注入和提取")
        print("\nW3C Trace Context Format:")
        print("  traceparent: 00-{trace-id}-{parent-id}-{flags}")
        print("  - Version: 00 (固定)")
        print("  - Trace ID: 32位十六进制 (128 bits)")
        print("  - Parent ID: 16位十六进制 (64 bits)")
        print("  - Flags: 2位十六进制 (01=sampled, 00=not sampled)")
        
    except Exception as e:
        logger.error(f"An error occurred: {e}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()

