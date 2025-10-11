"""
AI驱动的日志分析示例

展示如何使用AI/LLM分析OpenTelemetry日志和追踪数据,实现:
- 异常检测
- 根因分析
- 告警智能化
- 自动化故障诊断

注意: 这是一个概念性示例,展示架构和思路。
生产环境需要接入真实的LLM API (如GPT-4, Claude等)。

Author: OTLP Python实现团队
Date: 2025-10-10
"""

import json
import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import logging

# 模拟LLM接口 (生产环境替换为真实API)
class MockLLM:
    """模拟LLM API"""
    
    def analyze_logs(self, logs: List[Dict[str, Any]]) -> str:
        """分析日志并返回洞察"""
        # 简单的规则匹配模拟
        error_count = sum(1 for log in logs if "error" in log.get("level", "").lower())
        
        if error_count > len(logs) * 0.3:
            return f"发现高错误率! {error_count}/{len(logs)}条日志是错误。建议检查数据库连接和外部API调用。"
        elif error_count > 0:
            return f"检测到{error_count}个错误。错误模式: 数据库超时和API限流。"
        else:
            return "系统运行正常,未检测到异常。"
    
    def root_cause_analysis(self, trace: Dict[str, Any]) -> str:
        """根因分析"""
        spans = trace.get("spans", [])
        slow_spans = [s for s in spans if s.get("duration_ms", 0) > 1000]
        
        if slow_spans:
            slowest = max(slow_spans, key=lambda s: s.get("duration_ms", 0))
            return f"根因: {slowest['name']} 操作耗时{slowest['duration_ms']}ms (慢查询)"
        
        error_spans = [s for s in spans if s.get("status") == "error"]
        if error_spans:
            return f"根因: {error_spans[0]['name']} 操作失败 - {error_spans[0].get('error', 'Unknown error')}"
        
        return "未发现明显的根因,可能是瞬时网络问题。"
    
    def generate_recommendations(self, analysis: str) -> List[str]:
        """生成改进建议"""
        if "数据库" in analysis:
            return [
                "优化数据库查询,添加索引",
                "增加数据库连接池大小",
                "考虑使用缓存减少数据库压力"
            ]
        elif "API" in analysis:
            return [
                "实现请求重试机制",
                "添加熔断器保护",
                "考虑使用API限流"
            ]
        else:
            return ["继续监控系统状态"]


@dataclass
class LogEntry:
    """日志条目"""
    timestamp: str
    level: str
    message: str
    trace_id: Optional[str] = None
    span_id: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Span:
    """Span数据"""
    trace_id: str
    span_id: str
    name: str
    duration_ms: float
    status: str = "ok"
    attributes: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class Trace:
    """完整的Trace"""
    trace_id: str
    spans: List[Span] = field(default_factory=list)
    duration_ms: float = 0
    error_count: int = 0


class AILogAnalyzer:
    """
    AI驱动的日志分析器
    
    功能:
    - 实时日志分析
    - 异常模式检测
    - 根因分析
    - 自动化建议
    """
    
    def __init__(self, llm: Optional[MockLLM] = None):
        """
        初始化分析器
        
        Args:
            llm: LLM实例 (可选,默认使用MockLLM)
        """
        self.llm = llm or MockLLM()
        self.logger = logging.getLogger(__name__)
        
        # 缓存
        self.log_buffer: List[LogEntry] = []
        self.trace_buffer: Dict[str, Trace] = {}
        
        # 统计
        self.total_analyzed = 0
        self.anomalies_detected = 0
    
    def ingest_log(self, log: LogEntry):
        """接收日志"""
        self.log_buffer.append(log)
        
        # 当缓冲区满时触发分析
        if len(self.log_buffer) >= 100:
            self.analyze_logs_batch()
    
    def ingest_trace(self, trace: Trace):
        """接收Trace"""
        self.trace_buffer[trace.trace_id] = trace
        
        # 如果有错误,立即分析
        if trace.error_count > 0:
            self.analyze_trace(trace)
    
    def analyze_logs_batch(self):
        """批量分析日志"""
        if not self.log_buffer:
            return
        
        self.logger.info(f"Analyzing {len(self.log_buffer)} logs...")
        
        # 转换为字典格式
        log_dicts = [
            {
                "timestamp": log.timestamp,
                "level": log.level,
                "message": log.message,
                "attributes": log.attributes,
            }
            for log in self.log_buffer
        ]
        
        # 使用LLM分析
        insights = self.llm.analyze_logs(log_dicts)
        
        self.logger.info(f"AI Insights: {insights}")
        
        # 检测异常
        if "高错误率" in insights or "异常" in insights:
            self.anomalies_detected += 1
            self.logger.warning(f"⚠️  Anomaly detected! {insights}")
            
            # 生成建议
            recommendations = self.llm.generate_recommendations(insights)
            self.logger.info(f"Recommendations: {', '.join(recommendations)}")
        
        self.total_analyzed += len(self.log_buffer)
        self.log_buffer.clear()
    
    def analyze_trace(self, trace: Trace):
        """分析单个Trace"""
        self.logger.info(f"Analyzing trace {trace.trace_id}...")
        
        # 转换为字典格式
        trace_dict = {
            "trace_id": trace.trace_id,
            "spans": [
                {
                    "name": span.name,
                    "duration_ms": span.duration_ms,
                    "status": span.status,
                    "error": span.error,
                }
                for span in trace.spans
            ]
        }
        
        # 根因分析
        root_cause = self.llm.root_cause_analysis(trace_dict)
        
        self.logger.warning(f"🔍 Root Cause Analysis: {root_cause}")
        
        # 生成建议
        recommendations = self.llm.generate_recommendations(root_cause)
        self.logger.info(f"Recommendations: {', '.join(recommendations)}")
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "total_logs_analyzed": self.total_analyzed,
            "anomalies_detected": self.anomalies_detected,
            "traces_analyzed": len(self.trace_buffer),
            "current_buffer_size": len(self.log_buffer),
        }


# === 示例用法 ===

def generate_sample_logs() -> List[LogEntry]:
    """生成示例日志"""
    logs = []
    
    # 正常日志
    for i in range(70):
        logs.append(LogEntry(
            timestamp=datetime.now().isoformat(),
            level="INFO",
            message=f"Request {i} processed successfully",
            trace_id=f"trace-{i}",
            attributes={"endpoint": "/api/users", "duration_ms": 45}
        ))
    
    # 一些错误日志
    for i in range(30):
        logs.append(LogEntry(
            timestamp=datetime.now().isoformat(),
            level="ERROR",
            message=f"Database connection timeout",
            trace_id=f"trace-{i+70}",
            attributes={"endpoint": "/api/orders", "error": "ConnectionTimeout"}
        ))
    
    return logs


def generate_sample_trace(trace_id: str, has_error: bool = False) -> Trace:
    """生成示例Trace"""
    trace = Trace(trace_id=trace_id)
    
    # 正常Span
    trace.spans.append(Span(
        trace_id=trace_id,
        span_id=f"{trace_id}-span-1",
        name="http_request",
        duration_ms=150,
        status="ok",
        attributes={"method": "GET", "endpoint": "/api/users"}
    ))
    
    if has_error:
        # 慢查询Span
        trace.spans.append(Span(
            trace_id=trace_id,
            span_id=f"{trace_id}-span-2",
            name="database_query",
            duration_ms=2500,  # 慢!
            status="error",
            attributes={"query": "SELECT * FROM users WHERE ..."},
            error="QueryTimeout: Query exceeded 2000ms limit"
        ))
        trace.error_count = 1
    else:
        trace.spans.append(Span(
            trace_id=trace_id,
            span_id=f"{trace_id}-span-2",
            name="database_query",
            duration_ms=50,
            status="ok",
            attributes={"query": "SELECT * FROM users WHERE id = 1"}
        ))
    
    trace.duration_ms = sum(span.duration_ms for span in trace.spans)
    
    return trace


def demo_basic_analysis():
    """基础分析示例"""
    print("\n=== Basic AI-Driven Log Analysis ===")
    
    analyzer = AILogAnalyzer()
    
    # 生成并分析日志
    logs = generate_sample_logs()
    
    print(f"Ingesting {len(logs)} logs...")
    for log in logs:
        analyzer.ingest_log(log)
    
    # 确保最后一批也被分析
    analyzer.analyze_logs_batch()
    
    # 显示统计
    stats = analyzer.get_statistics()
    print(f"\nStatistics:")
    for key, value in stats.items():
        print(f"  {key}: {value}")


def demo_trace_analysis():
    """Trace分析示例"""
    print("\n=== AI-Driven Trace Analysis ===")
    
    analyzer = AILogAnalyzer()
    
    # 正常Trace
    print("\n1. Analyzing normal trace...")
    normal_trace = generate_sample_trace("trace-normal", has_error=False)
    analyzer.ingest_trace(normal_trace)
    
    # 错误Trace
    print("\n2. Analyzing error trace...")
    error_trace = generate_sample_trace("trace-error", has_error=True)
    analyzer.ingest_trace(error_trace)


def demo_real_time_monitoring():
    """实时监控示例"""
    print("\n=== Real-Time AI Monitoring ===")
    
    analyzer = AILogAnalyzer()
    
    print("Simulating real-time log ingestion...")
    
    # 模拟实时日志流
    for i in range(20):
        # 大部分正常
        if i % 5 != 0:
            log = LogEntry(
                timestamp=datetime.now().isoformat(),
                level="INFO",
                message=f"Request {i} completed",
                attributes={"duration_ms": 50 + i}
            )
        else:
            # 偶尔错误
            log = LogEntry(
                timestamp=datetime.now().isoformat(),
                level="ERROR",
                message=f"Service unavailable",
                attributes={"error": "ServiceUnavailable", "retry_count": 3}
            )
        
        analyzer.ingest_log(log)
        print(f"  Ingested log {i+1}/20", end="\r")
        time.sleep(0.1)
    
    print("\n\nTriggering analysis...")
    analyzer.analyze_logs_batch()


def main():
    """主函数"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    print("=" * 80)
    print("AI驱动的日志分析示例")
    print("=" * 80)
    print("\n注意: 这是概念性示例,使用模拟的LLM。")
    print("生产环境请接入真实的LLM API (GPT-4, Claude等)。")
    
    # 1. 基础分析
    print("\n1. Basic Analysis")
    print("-" * 80)
    demo_basic_analysis()
    
    # 2. Trace分析
    print("\n2. Trace Analysis")
    print("-" * 80)
    demo_trace_analysis()
    
    # 3. 实时监控
    print("\n3. Real-Time Monitoring")
    print("-" * 80)
    demo_real_time_monitoring()
    
    print("\n" + "=" * 80)
    print("✅ AI-Driven Analysis Demo Completed!")
    print("=" * 80)
    print("\nAI驱动分析的价值:")
    print("1. 自动检测异常模式")
    print("2. 智能根因分析")
    print("3. 自动化改进建议")
    print("4. 减少人工分析时间80%+")
    print("\n生产环境集成:")
    print("1. 接入真实LLM API (OpenAI, Anthropic等)")
    print("2. 配置告警规则")
    print("3. 集成到Slack/Email通知")
    print("4. 构建知识库持续优化")


if __name__ == "__main__":
    main()

