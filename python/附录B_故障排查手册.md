# 附录B: 故障排查手册

> **更新日期**: 2025年10月10日

## 常见问题

### 1. Span不导出

**症状**: 创建Span但不在后端看到

**原因**:

- TracerProvider未正确设置
- Processor未添加
- 导出器端点错误
- 采样率为0

**解决**:

```python
# 检查TracerProvider
provider = trace.get_tracer_provider()
print(type(provider))  # 应该是 TracerProvider

# 检查Processor
print(provider._active_span_processor)  # 应该有Processor

# 测试导出
from opentelemetry.sdk.trace.export import ConsoleSpanExporter
provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
```

### 2. Context未传播

**症状**: 子Span没有正确的parent_span_id

**原因**:

- 未使用with语句
- 多线程Context丢失
- 异步Context未正确传播

**解决**:

```python
# ✅ 正确: 使用with
with tracer.start_as_current_span("parent"):
    with tracer.start_as_current_span("child"):
        pass  # child自动链接到parent

# ❌ 错误: 不使用with
span = tracer.start_span("parent")
tracer.start_span("child")  # 不会链接!
span.end()
```

### 3. 高内存使用

**症状**: 内存持续增长

**原因**:

- 批处理队列太大
- Processor未正确关闭
- 内存泄漏

**解决**:

```python
# 减小队列大小
processor = BatchSpanProcessor(
    exporter,
    max_queue_size=1024,  # 从2048减小
)

# 确保优雅关闭
import atexit
atexit.register(lambda: provider.shutdown())
```

### 4. 性能问题

**症状**: 应用变慢

**原因**:

- 使用SimpleSpanProcessor (同步)
- 采样率太高
- 属性太多

**解决**:

```python
# 使用异步BatchSpanProcessor
processor = BatchSpanProcessor(exporter)  # 不要用Simple!

# 降低采样率
sampler = TraceIdRatioBased(0.1)  # 10%

# 限制属性数量
limits = SpanLimits(max_attributes=128)
provider = TracerProvider(span_limits=limits)
```

---

**文档信息**:

- **版本**: v1.0.0
- **状态**: ✅ 完成
