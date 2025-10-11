"""
OTLP HTTP传输 - 简单追踪示例

这个示例展示如何使用OTLP HTTP导出器发送追踪数据到OTLP Collector。

运行前准备:
1. 启动OTLP Collector (HTTP端口4318):
   docker run -p 4318:4318 otel/opentelemetry-collector:latest

2. 或使用Jaeger:
   docker run -d --name jaeger \
     -e COLLECTOR_OTLP_ENABLED=true \
     -p 16686:16686 \
     -p 4318:4318 \
     jaegertracing/all-in-one:latest

3. 运行本示例:
   python 01_simple_trace.py

4. 查看Trace:
   浏览器访问 http://localhost:16686

Author: OTLP Python实现团队
Date: 2025-10-10
"""

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.semconv.resource import ResourceAttributes
import time
import logging

# 配置日志
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def setup_telemetry():
    """
    设置OpenTelemetry

    配置Resource, TracerProvider和OTLP HTTP导出器
    """
    # 1. 创建Resource (标识服务)
    resource = Resource.create(
        {
            ResourceAttributes.SERVICE_NAME: "simple-http-trace-app",
            ResourceAttributes.SERVICE_VERSION: "1.0.0",
            ResourceAttributes.SERVICE_NAMESPACE: "demo",
            ResourceAttributes.DEPLOYMENT_ENVIRONMENT: "development",
        }
    )

    # 2. 创建TracerProvider
    provider = TracerProvider(resource=resource)
    trace.set_tracer_provider(provider)

    # 3. 配置OTLP HTTP导出器
    # 默认endpoint: http://localhost:4318/v1/traces
    otlp_exporter = OTLPSpanExporter(
        endpoint="http://localhost:4318/v1/traces",
        # 可选配置:
        # headers={"Authorization": "Bearer token"},
        # timeout=10,
        # compression=Compression.Gzip,
    )

    # 4. 添加BatchSpanProcessor (批量导出,提高性能)
    span_processor = BatchSpanProcessor(
        otlp_exporter,
        max_queue_size=2048,  # 队列大小
        max_export_batch_size=512,  # 批量大小
        export_timeout_millis=30000,  # 导出超时
    )
    provider.add_span_processor(span_processor)

    logger.info("OpenTelemetry configured with OTLP HTTP exporter")
    return provider


def simulate_business_logic():
    """
    模拟业务逻辑,创建Span树

    Span结构:
    - main-operation
      - database-query
      - external-api-call
        - http-request
      - process-data
    """
    tracer = trace.get_tracer(__name__)

    # 主操作
    with tracer.start_as_current_span("main-operation") as main_span:
        main_span.set_attribute("operation.type", "main")
        main_span.set_attribute("user.id", "user-123")
        logger.info("Executing main operation...")

        # 模拟数据库查询
        with tracer.start_as_current_span("database-query") as db_span:
            db_span.set_attribute("db.system", "postgresql")
            db_span.set_attribute("db.name", "mydb")
            db_span.set_attribute("db.statement", "SELECT * FROM users WHERE id = ?")
            db_span.set_attribute("db.operation", "SELECT")
            time.sleep(0.05)  # 模拟查询延迟
            logger.info("  Database query completed")

        # 模拟外部API调用
        with tracer.start_as_current_span("external-api-call") as api_span:
            api_span.set_attribute("http.method", "GET")
            api_span.set_attribute("http.url", "https://api.example.com/data")
            api_span.set_attribute("http.scheme", "https")
            api_span.set_attribute("net.peer.name", "api.example.com")

            # 嵌套的HTTP请求
            with tracer.start_as_current_span("http-request") as http_span:
                http_span.set_attribute("http.status_code", 200)
                http_span.set_attribute("http.response.body.size", 1024)
                time.sleep(0.08)  # 模拟网络延迟
                logger.info("  External API call completed")

        # 模拟数据处理
        with tracer.start_as_current_span("process-data") as process_span:
            process_span.set_attribute("data.records", 100)
            process_span.set_attribute("data.bytes", 10240)
            time.sleep(0.03)  # 模拟处理时间

            # 添加事件
            process_span.add_event(
                "Processing started", {"records": 100, "batch_id": "batch-001"}
            )
            time.sleep(0.02)
            process_span.add_event(
                "Processing completed",
                {"records_processed": 100, "errors": 0, "duration_ms": 20},
            )
            logger.info("  Data processing completed")

        main_span.add_event("Main operation completed successfully")
        logger.info("Main operation finished")


def simulate_error_case():
    """
    模拟错误场景,展示异常追踪
    """
    tracer = trace.get_tracer(__name__)

    with tracer.start_as_current_span("error-operation") as span:
        span.set_attribute("operation.type", "error_demo")
        logger.info("Simulating error scenario...")

        try:
            # 模拟一个会失败的操作
            with tracer.start_as_current_span("failing-operation") as fail_span:
                fail_span.set_attribute("will_fail", True)
                time.sleep(0.01)

                # 抛出异常
                raise ValueError("Simulated error for demonstration")

        except ValueError as e:
            # 记录异常到Span
            span.record_exception(e)
            span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
            logger.error(f"  Operation failed: {e}")


def main():
    """主函数"""
    print("=" * 80)
    print("OTLP HTTP传输 - 简单追踪示例")
    print("=" * 80)
    print()

    # 设置遥测
    provider = setup_telemetry()

    try:
        # 1. 正常业务逻辑
        print("1. Simulating normal business logic...")
        simulate_business_logic()
        print()

        # 2. 错误场景
        print("2. Simulating error scenario...")
        simulate_error_case()
        print()

        # 3. 再执行几次,生成更多数据
        print("3. Generating more traces...")
        for i in range(3):
            logger.info(f"Iteration {i + 1}/3")
            simulate_business_logic()
            time.sleep(0.1)
        print()

        # 强制flush,确保所有Span都被导出
        print("4. Flushing traces to collector...")
        provider.force_flush(timeout_millis=5000)
        print()

        print("=" * 80)
        print("✅ Traces exported successfully!")
        print("=" * 80)
        print()
        print("Next steps:")
        print("1. Open Jaeger UI: http://localhost:16686")
        print("2. Select service: simple-http-trace-app")
        print("3. Click 'Find Traces'")
        print("4. Explore the trace tree and span details")
        print()

    except Exception as e:
        logger.error(f"An error occurred: {e}")
        print(f"\n❌ Error: {e}")
        print("\nTroubleshooting:")
        print("1. Make sure OTLP Collector is running on port 4318")
        print("2. Check: docker ps | grep jaeger")
        print("3. Check collector logs: docker logs <container-id>")
    finally:
        # 清理
        provider.shutdown()


if __name__ == "__main__":
    main()

