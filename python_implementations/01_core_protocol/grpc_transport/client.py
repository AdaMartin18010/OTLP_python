"""
OTLP gRPC客户端实现

功能:
- 支持Traces/Metrics/Logs的gRPC导出
- 自动重试和错误恢复
- 连接池管理
- 压缩支持
- TLS/mTLS支持
- 性能优化

作者: OTLP Python实现团队
日期: 2025-10-10
"""

import time
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
from enum import Enum

import grpc
from grpc import Channel, Compression
from grpc._channel import _InactiveRpcError

from opentelemetry.proto.collector.trace.v1 import trace_service_pb2, trace_service_pb2_grpc
from opentelemetry.proto.collector.metrics.v1 import metrics_service_pb2, metrics_service_pb2_grpc
from opentelemetry.proto.collector.logs.v1 import logs_service_pb2, logs_service_pb2_grpc
from opentelemetry.proto.trace.v1 import trace_pb2
from opentelemetry.proto.metrics.v1 import metrics_pb2
from opentelemetry.proto.logs.v1 import logs_pb2


class CompressionType(Enum):
    """gRPC压缩类型"""

    NONE = "none"
    GZIP = "gzip"
    DEFLATE = "deflate"


class RetryPolicy(Enum):
    """重试策略"""

    NONE = "none"
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    FIXED_DELAY = "fixed_delay"


@dataclass
class ExportResult:
    """导出结果"""

    success: bool
    message: str = ""
    status_code: Optional[grpc.StatusCode] = None
    retry_count: int = 0
    duration_ms: float = 0.0


@dataclass
class gRPCConfig:
    """gRPC客户端配置"""

    endpoint: str = "localhost:4317"
    insecure: bool = True
    timeout: int = 30
    compression: CompressionType = CompressionType.GZIP
    max_message_size: int = 4 * 1024 * 1024  # 4MB
    
    # 重试配置
    retry_enabled: bool = True
    retry_policy: RetryPolicy = RetryPolicy.EXPONENTIAL_BACKOFF
    retry_max_attempts: int = 5
    retry_initial_backoff: float = 1.0  # 秒
    retry_max_backoff: float = 30.0  # 秒
    retry_backoff_multiplier: float = 2.0
    
    # TLS配置
    credentials: Optional[grpc.ChannelCredentials] = None
    
    # Headers
    headers: Optional[Dict[str, str]] = None


class OTLPgRPCClient:
    """
    OTLP gRPC客户端
    
    功能:
    - Traces/Metrics/Logs的gRPC导出
    - 自动重试
    - 连接池
    - 压缩
    - TLS支持
    
    使用示例:
    ```python
    client = OTLPgRPCClient(
        endpoint="localhost:4317",
        insecure=True,
        compression=CompressionType.GZIP,
    )
    
    # 导出Traces
    spans = [...]
    result = client.export_traces(spans)
    
    # 导出Metrics
    metrics = [...]
    result = client.export_metrics(metrics)
    
    # 关闭连接
    client.close()
    ```
    """

    def __init__(self, config: Optional[gRPCConfig] = None, **kwargs: Any) -> None:
        """
        初始化gRPC客户端
        
        Args:
            config: gRPC配置对象
            **kwargs: 覆盖配置的关键字参数
        """
        # 合并配置
        if config is None:
            config = gRPCConfig(**kwargs)
        else:
            for key, value in kwargs.items():
                if hasattr(config, key):
                    setattr(config, key, value)
        
        self.config = config
        self._channel: Optional[Channel] = None
        self._trace_stub: Optional[trace_service_pb2_grpc.TraceServiceStub] = None
        self._metrics_stub: Optional[metrics_service_pb2_grpc.MetricsServiceStub] = None
        self._logs_stub: Optional[logs_service_pb2_grpc.LogsServiceStub] = None
        
        self._initialize_channel()

    def _initialize_channel(self) -> None:
        """初始化gRPC通道"""
        # 构建通道选项
        options = [
            ("grpc.max_send_message_length", self.config.max_message_size),
            ("grpc.max_receive_message_length", self.config.max_message_size),
        ]
        
        # 设置压缩
        if self.config.compression != CompressionType.NONE:
            options.append(("grpc.default_compression_algorithm", 
                          self._get_compression_algorithm()))
        
        # 创建通道
        if self.config.insecure:
            self._channel = grpc.insecure_channel(
                self.config.endpoint,
                options=options,
            )
        else:
            credentials = self.config.credentials or grpc.ssl_channel_credentials()
            self._channel = grpc.secure_channel(
                self.config.endpoint,
                credentials,
                options=options,
            )
        
        # 创建存根
        self._trace_stub = trace_service_pb2_grpc.TraceServiceStub(self._channel)
        self._metrics_stub = metrics_service_pb2_grpc.MetricsServiceStub(self._channel)
        self._logs_stub = logs_service_pb2_grpc.LogsServiceStub(self._channel)

    def _get_compression_algorithm(self) -> Compression:
        """获取gRPC压缩算法"""
        compression_map = {
            CompressionType.GZIP: Compression.Gzip,
            CompressionType.DEFLATE: Compression.Deflate,
        }
        return compression_map.get(self.config.compression, Compression.NoCompression)

    def _get_metadata(self) -> List[tuple]:
        """获取gRPC元数据(headers)"""
        metadata = []
        if self.config.headers:
            for key, value in self.config.headers.items():
                metadata.append((key.lower(), value))
        return metadata

    def _should_retry(self, error: _InactiveRpcError, attempt: int) -> bool:
        """
        判断是否应该重试
        
        Args:
            error: gRPC错误
            attempt: 当前重试次数
            
        Returns:
            是否应该重试
        """
        if not self.config.retry_enabled:
            return False
        
        if attempt >= self.config.retry_max_attempts:
            return False
        
        # 可重试的错误码
        retryable_codes = {
            grpc.StatusCode.UNAVAILABLE,
            grpc.StatusCode.DEADLINE_EXCEEDED,
            grpc.StatusCode.RESOURCE_EXHAUSTED,
            grpc.StatusCode.ABORTED,
            grpc.StatusCode.INTERNAL,
        }
        
        return error.code() in retryable_codes

    def _calculate_backoff(self, attempt: int) -> float:
        """
        计算退避时间
        
        Args:
            attempt: 当前重试次数
            
        Returns:
            退避时间(秒)
        """
        if self.config.retry_policy == RetryPolicy.FIXED_DELAY:
            return self.config.retry_initial_backoff
        
        # 指数退避
        backoff = self.config.retry_initial_backoff * (
            self.config.retry_backoff_multiplier ** (attempt - 1)
        )
        return min(backoff, self.config.retry_max_backoff)

    def export_traces(
        self,
        resource_spans: Union[List[trace_pb2.ResourceSpans], trace_service_pb2.ExportTraceServiceRequest],
    ) -> ExportResult:
        """
        导出Traces到OTLP Collector
        
        Args:
            resource_spans: ResourceSpans列表或完整请求对象
            
        Returns:
            导出结果
        """
        # 构建请求
        if isinstance(resource_spans, trace_service_pb2.ExportTraceServiceRequest):
            request = resource_spans
        else:
            request = trace_service_pb2.ExportTraceServiceRequest(
                resource_spans=resource_spans
            )
        
        start_time = time.time()
        attempt = 0
        
        while True:
            attempt += 1
            
            try:
                # 调用gRPC方法
                response = self._trace_stub.Export(
                    request,
                    timeout=self.config.timeout,
                    metadata=self._get_metadata(),
                    compression=self._get_compression_algorithm(),
                )
                
                duration_ms = (time.time() - start_time) * 1000
                
                return ExportResult(
                    success=True,
                    message="Traces exported successfully",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )
            
            except _InactiveRpcError as e:
                if not self._should_retry(e, attempt):
                    duration_ms = (time.time() - start_time) * 1000
                    return ExportResult(
                        success=False,
                        message=f"gRPC error: {e.details()}",
                        status_code=e.code(),
                        retry_count=attempt - 1,
                        duration_ms=duration_ms,
                    )
                
                # 退避
                backoff = self._calculate_backoff(attempt)
                time.sleep(backoff)
                
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                return ExportResult(
                    success=False,
                    message=f"Unexpected error: {str(e)}",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )

    def export_metrics(
        self,
        resource_metrics: Union[List[metrics_pb2.ResourceMetrics], metrics_service_pb2.ExportMetricsServiceRequest],
    ) -> ExportResult:
        """
        导出Metrics到OTLP Collector
        
        Args:
            resource_metrics: ResourceMetrics列表或完整请求对象
            
        Returns:
            导出结果
        """
        # 构建请求
        if isinstance(resource_metrics, metrics_service_pb2.ExportMetricsServiceRequest):
            request = resource_metrics
        else:
            request = metrics_service_pb2.ExportMetricsServiceRequest(
                resource_metrics=resource_metrics
            )
        
        start_time = time.time()
        attempt = 0
        
        while True:
            attempt += 1
            
            try:
                response = self._metrics_stub.Export(
                    request,
                    timeout=self.config.timeout,
                    metadata=self._get_metadata(),
                    compression=self._get_compression_algorithm(),
                )
                
                duration_ms = (time.time() - start_time) * 1000
                
                return ExportResult(
                    success=True,
                    message="Metrics exported successfully",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )
            
            except _InactiveRpcError as e:
                if not self._should_retry(e, attempt):
                    duration_ms = (time.time() - start_time) * 1000
                    return ExportResult(
                        success=False,
                        message=f"gRPC error: {e.details()}",
                        status_code=e.code(),
                        retry_count=attempt - 1,
                        duration_ms=duration_ms,
                    )
                
                backoff = self._calculate_backoff(attempt)
                time.sleep(backoff)
                
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                return ExportResult(
                    success=False,
                    message=f"Unexpected error: {str(e)}",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )

    def export_logs(
        self,
        resource_logs: Union[List[logs_pb2.ResourceLogs], logs_service_pb2.ExportLogsServiceRequest],
    ) -> ExportResult:
        """
        导出Logs到OTLP Collector
        
        Args:
            resource_logs: ResourceLogs列表或完整请求对象
            
        Returns:
            导出结果
        """
        # 构建请求
        if isinstance(resource_logs, logs_service_pb2.ExportLogsServiceRequest):
            request = resource_logs
        else:
            request = logs_service_pb2.ExportLogsServiceRequest(
                resource_logs=resource_logs
            )
        
        start_time = time.time()
        attempt = 0
        
        while True:
            attempt += 1
            
            try:
                response = self._logs_stub.Export(
                    request,
                    timeout=self.config.timeout,
                    metadata=self._get_metadata(),
                    compression=self._get_compression_algorithm(),
                )
                
                duration_ms = (time.time() - start_time) * 1000
                
                return ExportResult(
                    success=True,
                    message="Logs exported successfully",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )
            
            except _InactiveRpcError as e:
                if not self._should_retry(e, attempt):
                    duration_ms = (time.time() - start_time) * 1000
                    return ExportResult(
                        success=False,
                        message=f"gRPC error: {e.details()}",
                        status_code=e.code(),
                        retry_count=attempt - 1,
                        duration_ms=duration_ms,
                    )
                
                backoff = self._calculate_backoff(attempt)
                time.sleep(backoff)
                
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                return ExportResult(
                    success=False,
                    message=f"Unexpected error: {str(e)}",
                    retry_count=attempt - 1,
                    duration_ms=duration_ms,
                )

    def check_health(self) -> bool:
        """
        检查gRPC连接健康状态
        
        Returns:
            连接是否健康
        """
        try:
            # 使用gRPC健康检查
            grpc.channel_ready_future(self._channel).result(timeout=5)
            return True
        except grpc.FutureTimeoutError:
            return False
        except Exception:
            return False

    def close(self) -> None:
        """关闭gRPC通道"""
        if self._channel:
            self._channel.close()
            self._channel = None
            self._trace_stub = None
            self._metrics_stub = None
            self._logs_stub = None

    def __enter__(self) -> "OTLPgRPCClient":
        """上下文管理器入口"""
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """上下文管理器出口"""
        self.close()

    def __del__(self) -> None:
        """析构函数"""
        self.close()


# 便捷函数
def create_grpc_client(
    endpoint: str = "localhost:4317",
    insecure: bool = True,
    **kwargs: Any,
) -> OTLPgRPCClient:
    """
    创建gRPC客户端的便捷函数
    
    Args:
        endpoint: gRPC端点
        insecure: 是否使用不安全连接
        **kwargs: 其他配置参数
        
    Returns:
        gRPC客户端实例
    """
    config = gRPCConfig(endpoint=endpoint, insecure=insecure, **kwargs)
    return OTLPgRPCClient(config)

