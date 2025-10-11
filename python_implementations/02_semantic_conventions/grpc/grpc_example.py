"""
gRPC语义约定示例

展示如何使用OpenTelemetry标准的gRPC语义约定进行RPC调用追踪。

参考标准:
- OpenTelemetry Semantic Conventions for RPC
- https://opentelemetry.io/docs/specs/semconv/rpc/

Author: OTLP Python实现团队
Date: 2025-10-11
Python Version: 3.11+
"""

import time
import logging
from typing import Optional

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, BatchSpanProcessor
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.semconv.trace import SpanAttributes
from opentelemetry.propagate import inject, extract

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


class GrpcClientInstrumented:
    """
    带OpenTelemetry instrumentation的gRPC客户端示例
    
    展示如何在gRPC客户端调用时创建正确的span。
    """
    
    def __init__(
        self,
        tracer: trace.Tracer,
        server_address: str = "localhost:50051"
    ):
        """
        初始化gRPC客户端
        
        Args:
            tracer: OpenTelemetry tracer
            server_address: gRPC服务器地址
        """
        self.tracer = tracer
        self.server_address = server_address
        
        # 实际应用中,这里会初始化真实的gRPC stub
        # import grpc
        # channel = grpc.insecure_channel(server_address)
        # self.stub = YourServiceStub(channel)
        
        logger.info(f"gRPC client initialized: {server_address}")
    
    def call_rpc(
        self,
        service: str,
        method: str,
        request_data: dict
    ) -> dict:
        """
        执行gRPC调用
        
        Args:
            service: 服务名称(如: "myapp.UserService")
            method: 方法名称(如: "GetUser")
            request_data: 请求数据
        
        Returns:
            响应数据
        """
        # 创建客户端span
        span_name = f"{service}/{method}"
        
        with self.tracer.start_as_current_span(
            span_name,
            kind=trace.SpanKind.CLIENT
        ) as span:
            # === 标准gRPC语义约定属性 ===
            
            # 1. RPC系统属性
            span.set_attribute(SpanAttributes.RPC_SYSTEM, "grpc")
            span.set_attribute(SpanAttributes.RPC_SERVICE, service)
            span.set_attribute(SpanAttributes.RPC_METHOD, method)
            
            # 2. 网络属性
            host, port = self.server_address.split(":")
            span.set_attribute(SpanAttributes.NET_PEER_NAME, host)
            span.set_attribute(SpanAttributes.NET_PEER_PORT, int(port))
            
            # 3. gRPC特定属性
            # 在实际应用中,这些会从gRPC metadata获取
            span.set_attribute("rpc.grpc.status_code", 0)  # OK
            
            # === 注入trace context到gRPC metadata ===
            metadata = {}
            inject(metadata)
            
            logger.info(f"Calling {span_name}")
            logger.debug(f"Request: {request_data}")
            logger.debug(f"Metadata: {metadata}")
            
            try:
                # 模拟gRPC调用
                # 实际应用中:
                # response = self.stub.GetUser(
                #     request,
                #     metadata=[(k, v) for k, v in metadata.items()]
                # )
                
                time.sleep(0.05)  # 模拟网络延迟
                
                # 模拟响应
                response = {
                    "user_id": request_data.get("user_id"),
                    "name": "John Doe",
                    "email": "john@example.com"
                }
                
                # 记录成功
                span.set_attribute("rpc.grpc.status_code", 0)  # OK
                span.set_status(trace.Status(trace.StatusCode.OK))
                
                span.add_event("rpc.response_received", {
                    "response.size": len(str(response))
                })
                
                logger.info(f"RPC call successful: {span_name}")
                logger.debug(f"Response: {response}")
                
                return response
                
            except Exception as e:
                # 记录错误
                span.record_exception(e)
                span.set_attribute("rpc.grpc.status_code", 13)  # INTERNAL
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                ))
                logger.error(f"RPC call failed: {e}")
                raise


class GrpcServerInstrumented:
    """
    带OpenTelemetry instrumentation的gRPC服务器示例
    
    展示如何在gRPC服务器端处理请求时创建正确的span。
    """
    
    def __init__(self, tracer: trace.Tracer, server_address: str = "0.0.0.0:50051"):
        """
        初始化gRPC服务器
        
        Args:
            tracer: OpenTelemetry tracer
            server_address: 服务器监听地址
        """
        self.tracer = tracer
        self.server_address = server_address
        
        # 实际应用中,这里会初始化真实的gRPC server
        # import grpc
        # self.server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
        # add_YourServiceServicer_to_server(YourServicer(), self.server)
        # self.server.add_insecure_port(server_address)
        
        logger.info(f"gRPC server initialized: {server_address}")
    
    def handle_request(
        self,
        service: str,
        method: str,
        request_data: dict,
        metadata: dict
    ) -> dict:
        """
        处理gRPC请求
        
        Args:
            service: 服务名称
            method: 方法名称
            request_data: 请求数据
            metadata: gRPC metadata(包含trace context)
        
        Returns:
            响应数据
        """
        # === 从metadata提取trace context ===
        context = extract(metadata)
        
        # 创建服务器端span
        span_name = f"{service}/{method}"
        
        with self.tracer.start_as_current_span(
            span_name,
            context=context,
            kind=trace.SpanKind.SERVER
        ) as span:
            # === 标准gRPC语义约定属性 ===
            
            # 1. RPC系统属性
            span.set_attribute(SpanAttributes.RPC_SYSTEM, "grpc")
            span.set_attribute(SpanAttributes.RPC_SERVICE, service)
            span.set_attribute(SpanAttributes.RPC_METHOD, method)
            
            # 2. 网络属性
            # 在实际应用中,这些会从gRPC context获取
            span.set_attribute(SpanAttributes.NET_HOST_NAME, "localhost")
            span.set_attribute(SpanAttributes.NET_HOST_PORT, 50051)
            
            # 客户端地址(如果可用)
            # span.set_attribute(SpanAttributes.NET_PEER_NAME, client_ip)
            # span.set_attribute(SpanAttributes.NET_PEER_PORT, client_port)
            
            # 3. gRPC特定属性
            span.set_attribute("rpc.grpc.request.metadata", str(metadata))
            
            logger.info(f"Handling {span_name}")
            logger.debug(f"Request: {request_data}")
            
            try:
                # === 业务逻辑处理 ===
                response = self._process_request(
                    service, method, request_data, span
                )
                
                # 记录成功
                span.set_attribute("rpc.grpc.status_code", 0)  # OK
                span.set_status(trace.Status(trace.StatusCode.OK))
                
                span.add_event("rpc.response_sent", {
                    "response.size": len(str(response))
                })
                
                logger.info(f"Request processed successfully: {span_name}")
                logger.debug(f"Response: {response}")
                
                return response
                
            except ValueError as e:
                # 业务错误(INVALID_ARGUMENT)
                span.record_exception(e)
                span.set_attribute("rpc.grpc.status_code", 3)  # INVALID_ARGUMENT
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                ))
                logger.error(f"Invalid request: {e}")
                raise
                
            except Exception as e:
                # 系统错误(INTERNAL)
                span.record_exception(e)
                span.set_attribute("rpc.grpc.status_code", 13)  # INTERNAL
                span.set_status(trace.Status(
                    trace.StatusCode.ERROR,
                    description=str(e)
                ))
                logger.error(f"Internal error: {e}")
                raise
    
    def _process_request(
        self,
        service: str,
        method: str,
        request_data: dict,
        parent_span: trace.Span
    ) -> dict:
        """
        实际的业务处理逻辑
        
        Args:
            service: 服务名称
            method: 方法名称
            request_data: 请求数据
            parent_span: 父span
        
        Returns:
            响应数据
        """
        # 创建子span用于业务处理
        with self.tracer.start_as_current_span(
            f"{method}.process",
            context=trace.set_span_in_context(parent_span)
        ) as span:
            # 模拟业务处理
            if method == "GetUser":
                user_id = request_data.get("user_id")
                if not user_id:
                    raise ValueError("user_id is required")
                
                span.set_attribute("user.id", user_id)
                
                # 模拟数据库查询
                time.sleep(0.05)
                
                return {
                    "user_id": user_id,
                    "name": "John Doe",
                    "email": "john@example.com",
                    "status": "active"
                }
            
            elif method == "CreateUser":
                name = request_data.get("name")
                email = request_data.get("email")
                
                if not name or not email:
                    raise ValueError("name and email are required")
                
                span.set_attribute("user.name", name)
                span.set_attribute("user.email", email)
                
                # 模拟数据库插入
                time.sleep(0.08)
                
                user_id = f"USER-{int(time.time())}"
                
                return {
                    "user_id": user_id,
                    "name": name,
                    "email": email,
                    "created_at": time.time()
                }
            
            else:
                raise ValueError(f"Unknown method: {method}")


def demonstrate_grpc_tracing():
    """演示gRPC调用的端到端追踪"""
    
    print("=" * 80)
    print("gRPC OpenTelemetry追踪示例")
    print("=" * 80)
    print()
    
    # 1. 设置客户端服务的遥测
    print("1. 设置Client服务")
    print("-" * 80)
    client_tracer = setup_telemetry("grpc-client-service")
    client = GrpcClientInstrumented(client_tracer, "localhost:50051")
    
    # 2. 设置服务器端服务的遥测
    print("\n2. 设置Server服务")
    print("-" * 80)
    server_tracer = setup_telemetry("grpc-server-service")
    server = GrpcServerInstrumented(server_tracer, "0.0.0.0:50051")
    
    # 3. 模拟客户端调用
    print("\n3. 执行gRPC调用")
    print("-" * 80)
    
    # 调用1: GetUser
    print("\n--- 调用: GetUser ---")
    try:
        # 客户端发起调用
        response = client.call_rpc(
            service="myapp.UserService",
            method="GetUser",
            request_data={"user_id": "USER-123"}
        )
        
        # 模拟服务器端处理(使用从客户端注入的metadata)
        metadata = {
            "traceparent": "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
        }
        
        server_response = server.handle_request(
            service="myapp.UserService",
            method="GetUser",
            request_data={"user_id": "USER-123"},
            metadata=metadata
        )
        
    except Exception as e:
        logger.error(f"GetUser failed: {e}")
    
    # 调用2: CreateUser
    print("\n--- 调用: CreateUser ---")
    try:
        response = client.call_rpc(
            service="myapp.UserService",
            method="CreateUser",
            request_data={
                "name": "Jane Smith",
                "email": "jane@example.com"
            }
        )
        
        metadata = {
            "traceparent": "00-1bf7651916cd43dd8448eb211c80319d-c8bd6b7169203332-01"
        }
        
        server_response = server.handle_request(
            service="myapp.UserService",
            method="CreateUser",
            request_data={
                "name": "Jane Smith",
                "email": "jane@example.com"
            },
            metadata=metadata
        )
        
    except Exception as e:
        logger.error(f"CreateUser failed: {e}")
    
    # 4. 强制刷新
    print("\n4. 刷新spans")
    print("-" * 80)
    trace.get_tracer_provider().force_flush()
    
    print()
    print("=" * 80)
    print("✅ gRPC追踪示例完成!")
    print("=" * 80)
    print()
    print("关键点:")
    print("1. Client使用SpanKind.CLIENT创建span")
    print("2. 通过inject()将trace context注入到gRPC metadata")
    print("3. Server使用extract()从metadata提取trace context")
    print("4. Server使用SpanKind.SERVER创建span,链接到client span")
    print("5. 使用标准的gRPC语义约定属性")
    print()
    print("标准属性包括:")
    print("- rpc.system: grpc")
    print("- rpc.service: 服务名称(如: myapp.UserService)")
    print("- rpc.method: 方法名称(如: GetUser)")
    print("- rpc.grpc.status_code: gRPC状态码(0=OK, 3=INVALID_ARGUMENT, 13=INTERNAL)")
    print("- net.peer.name/net.peer.port: 对端地址")
    print("- net.host.name/net.host.port: 本地地址")
    print()
    print("gRPC状态码映射:")
    print("- 0: OK")
    print("- 1: CANCELLED")
    print("- 2: UNKNOWN")
    print("- 3: INVALID_ARGUMENT")
    print("- 4: DEADLINE_EXCEEDED")
    print("- 5: NOT_FOUND")
    print("- 13: INTERNAL")
    print("- 14: UNAVAILABLE")


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    demonstrate_grpc_tracing()

