"""
HTTP语义约定 - 客户端追踪示例

这个示例展示如何在HTTP客户端请求中正确应用OpenTelemetry语义约定。

符合规范:
- OpenTelemetry Semantic Conventions v1.24.0
- HTTP Semantic Conventions

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import httpx
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.semconv.resource import ResourceAttributes
import logging
import time

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def setup_telemetry():
    """配置OpenTelemetry"""
    resource = Resource.create({
        ResourceAttributes.SERVICE_NAME: "http-client-demo",
        ResourceAttributes.SERVICE_VERSION: "1.0.0",
    })
    
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)
    
    # 使用ConsoleExporter便于查看(生产环境应使用OTLP)
    provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
    
    # 自动埋点HTTPX
    HTTPXClientInstrumentor().instrument()
    
    return provider


def manual_http_tracing():
    """
    手动HTTP追踪 - 完整的语义约定示例
    """
    tracer = trace.get_tracer(__name__)
    
    # 创建HTTP客户端请求Span
    with tracer.start_as_current_span("http-client-request") as span:
        # 设置Span kind
        span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
        span.set_attribute(SpanAttributes.HTTP_URL, "https://api.github.com/users/octocat")
        span.set_attribute(SpanAttributes.HTTP_SCHEME, "https")
        span.set_attribute(SpanAttributes.NET_PEER_NAME, "api.github.com")
        span.set_attribute(SpanAttributes.NET_PEER_PORT, 443)
        
        # 请求头大小(可选)
        span.set_attribute("http.request_content_length", 0)
        
        # 用户代理(可选)
        span.set_attribute("http.user_agent", "Python/OTLP-Demo")
        
        try:
            # 模拟HTTP请求
            start_time = time.time()
            
            # 实际请求会自动埋点,这里只是演示手动设置属性
            response_status = 200
            response_size = 1234
            
            duration = time.time() - start_time
            
            # 设置响应属性
            span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, response_status)
            span.set_attribute("http.response_content_length", response_size)
            
            # 添加事件
            span.add_event("response_received", {
                "response.status": response_status,
                "response.size": response_size,
                "duration_ms": duration * 1000
            })
            
            # 设置状态
            if response_status >= 500:
                span.set_status(trace.Status(trace.StatusCode.ERROR, "Server Error"))
            elif response_status >= 400:
                span.set_status(trace.Status(trace.StatusCode.ERROR, "Client Error"))
            else:
                span.set_status(trace.Status(trace.StatusCode.OK))
                
            logger.info(f"HTTP request completed: status={response_status}, duration={duration:.3f}s")
            
        except Exception as e:
            # 记录异常
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            logger.error(f"HTTP request failed: {e}")


def automatic_http_tracing():
    """
    自动HTTP追踪 - 使用instrumentation库
    """
    logger.info("\n=== Automatic HTTP Tracing ===")
    
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("api-operation") as span:
        span.set_attribute("operation.type", "fetch_user_data")
        
        # HTTPXClientInstrumentor会自动创建子Span并设置所有语义约定属性
        with httpx.Client() as client:
            try:
                response = client.get("https://api.github.com/users/octocat")
                logger.info(f"Response status: {response.status_code}")
                span.add_event("user_data_fetched", {
                    "user.login": "octocat",
                    "response.status": response.status_code
                })
            except httpx.HTTPError as e:
                logger.error(f"HTTP request failed: {e}")
                span.record_exception(e)


def http_retry_example():
    """
    HTTP重试示例 - 展示重试逻辑中的追踪
    """
    logger.info("\n=== HTTP Retry Example ===")
    
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("http-with-retry") as parent_span:
        parent_span.set_attribute("retry.max_attempts", 3)
        
        max_retries = 3
        for attempt in range(max_retries):
            with tracer.start_as_current_span(f"http-attempt-{attempt + 1}") as span:
                span.set_attribute(SpanAttributes.HTTP_METHOD, "POST")
                span.set_attribute(SpanAttributes.HTTP_URL, "https://api.example.com/data")
                span.set_attribute("retry.attempt", attempt + 1)
                
                # 模拟请求
                time.sleep(0.1)
                
                # 模拟失败(前2次)和成功(第3次)
                if attempt < 2:
                    status_code = 503  # Service Unavailable
                    span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, status_code)
                    span.set_status(trace.Status(trace.StatusCode.ERROR, "Service Unavailable"))
                    span.add_event("retry_needed", {"reason": "503_error"})
                    logger.warning(f"Attempt {attempt + 1} failed with 503")
                else:
                    status_code = 200
                    span.set_attribute(SpanAttributes.HTTP_STATUS_CODE, status_code)
                    span.set_status(trace.Status(trace.StatusCode.OK))
                    span.add_event("request_succeeded")
                    logger.info(f"Attempt {attempt + 1} succeeded")
                    parent_span.add_event("retry_succeeded", {"attempts": attempt + 1})
                    break


def http_batch_requests():
    """
    批量HTTP请求示例
    """
    logger.info("\n=== Batch HTTP Requests ===")
    
    tracer = trace.get_tracer(__name__)
    
    with tracer.start_as_current_span("batch-http-requests") as parent_span:
        urls = [
            "https://api.github.com/users/octocat",
            "https://api.github.com/users/github",
            "https://api.github.com/users/torvalds"
        ]
        
        parent_span.set_attribute("batch.size", len(urls))
        
        for i, url in enumerate(urls):
            with tracer.start_as_current_span(f"fetch-user-{i + 1}") as span:
                span.set_attribute(SpanAttributes.HTTP_METHOD, "GET")
                span.set_attribute(SpanAttributes.HTTP_URL, url)
                span.set_attribute("batch.index", i)
                
                # 模拟请求
                time.sleep(0.05)
                logger.info(f"Fetched {url}")


def main():
    """主函数"""
    print("=" * 80)
    print("HTTP语义约定 - 客户端追踪示例")
    print("=" * 80)
    print()
    
    # 设置遥测
    provider = setup_telemetry()
    
    try:
        # 1. 手动追踪
        print("1. Manual HTTP Tracing")
        print("-" * 80)
        manual_http_tracing()
        time.sleep(0.5)
        
        # 2. 自动追踪
        print("\n2. Automatic HTTP Tracing")
        print("-" * 80)
        automatic_http_tracing()
        time.sleep(0.5)
        
        # 3. 重试示例
        print("\n3. HTTP Retry Example")
        print("-" * 80)
        http_retry_example()
        time.sleep(0.5)
        
        # 4. 批量请求
        print("\n4. Batch HTTP Requests")
        print("-" * 80)
        http_batch_requests()
        
        # 确保导出
        provider.force_flush()
        
        print("\n" + "=" * 80)
        print("✅ All examples completed!")
        print("=" * 80)
        print("\nKey takeaways:")
        print("1. Use semantic conventions for consistent attribute names")
        print("2. Set appropriate span status based on HTTP status codes")
        print("3. Record exceptions for error cases")
        print("4. Add events for important milestones")
        print("5. Automatic instrumentation handles most cases")
        
    except Exception as e:
        logger.error(f"An error occurred: {e}")
    finally:
        provider.shutdown()


if __name__ == "__main__":
    main()

