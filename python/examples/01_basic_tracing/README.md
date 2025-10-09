# 基础追踪示例 - OpenTelemetry Python

> **难度**: 🌟 入门级  
> **时间**: 15分钟  
> **目标**: 创建第一个OpenTelemetry追踪应用

---

## 📋 学习目标

完成本示例后,你将学会:

- ✅ 初始化OpenTelemetry SDK
- ✅ 创建和使用Tracer
- ✅ 创建Span并添加属性
- ✅ 导出追踪数据到控制台
- ✅ 理解基本的追踪概念

---

## 🚀 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 运行示例

```bash
python main.py
```

### 3. 查看输出

你将看到类似如下的追踪输出:

```json
{
  "name": "main_operation",
  "context": {
    "trace_id": "0x1234567890abcdef...",
    "span_id": "0xabcdef123456...",
    "trace_state": "[]"
  },
  "kind": "SpanKind.INTERNAL",
  "parent_id": null,
  "start_time": "2025-10-10T10:00:00.000000Z",
  "end_time": "2025-10-10T10:00:01.234567Z",
  "status": {
    "status_code": "OK"
  },
  "attributes": {
    "service.name": "basic-tracing-example",
    "operation.type": "demonstration"
  },
  "events": [
    {
      "name": "Processing started",
      "timestamp": "2025-10-10T10:00:00.500000Z"
    }
  ]
}
```

---

## 📁 文件说明

### `main.py`

主程序文件,包含完整的追踪示例:

- **初始化**: 配置TracerProvider
- **创建Span**: 使用context manager
- **添加属性**: 记录关键信息
- **添加事件**: 标记重要时刻
- **错误处理**: 记录异常

### `requirements.txt`

项目依赖清单:

```text
opentelemetry-api==1.25.0
opentelemetry-sdk==1.25.0
opentelemetry-exporter-otlp==1.25.0
```

### `docker-compose.yml` (可选)

使用Jaeger作为后端查看追踪数据:

```bash
docker-compose up -d
```

然后访问: <http://localhost:16686>

---

## 🎯 代码详解

### 第1步: 初始化SDK

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter
)
from opentelemetry.sdk.resources import Resource

# 创建Resource (服务标识)
resource = Resource.create({
    "service.name": "basic-tracing-example",
    "service.version": "1.0.0"
})

# 创建TracerProvider
provider = TracerProvider(resource=resource)

# 添加SpanProcessor
processor = BatchSpanProcessor(ConsoleSpanExporter())
provider.add_span_processor(processor)

# 设置全局TracerProvider
trace.set_tracer_provider(provider)
```

**关键点**:

- `Resource`: 标识服务信息
- `TracerProvider`: 追踪提供者
- `SpanProcessor`: 处理Span数据
- `ConsoleSpanExporter`: 输出到控制台

---

### 第2步: 创建Tracer

```python
# 获取Tracer实例
tracer = trace.get_tracer(
    instrumenting_module_name=__name__,
    instrumenting_library_version="1.0.0"
)
```

**最佳实践**:

- 使用 `__name__` 作为模块名
- 添加版本信息便于追踪

---

### 第3步: 创建Span

```python
# 使用context manager (推荐)
with tracer.start_as_current_span("main_operation") as span:
    # 设置属性
    span.set_attribute("operation.type", "demonstration")
    span.set_attribute("user.id", "user-123")
    
    # 添加事件
    span.add_event("Processing started")
    
    # 业务逻辑
    result = do_work()
    
    # 添加结果
    span.set_attribute("result.status", "success")
    span.set_attribute("result.value", result)
```

**为什么用 `with`?**

- ✅ 自动结束Span
- ✅ 自动处理异常
- ✅ 代码更简洁

---

### 第4步: 错误处理

```python
try:
    with tracer.start_as_current_span("risky_operation") as span:
        # 可能出错的操作
        result = risky_function()
except Exception as e:
    # 记录异常到Span
    span.record_exception(e)
    span.set_status(trace.Status(trace.StatusCode.ERROR, str(e)))
    raise
```

**关键操作**:

- `record_exception()`: 记录异常详情
- `set_status()`: 设置Span状态
- 依然需要 `raise` 传播异常

---

## 🎓 知识点

### Span的生命周期

```text
1. 创建 (start_as_current_span)
   ↓
2. 活跃 (添加属性/事件)
   ↓
3. 结束 (离开with块)
   ↓
4. 导出 (SpanProcessor)
```

### Span属性 vs 事件

**属性 (Attributes)**:

- 描述Span的特征
- 键值对
- 示例: `{"http.method": "GET"}`

**事件 (Events)**:

- 记录时间点
- 带时间戳
- 示例: `"Request received"`

### SpanKind类型

```python
SpanKind.INTERNAL    # 内部操作 (默认)
SpanKind.SERVER      # 服务端处理
SpanKind.CLIENT      # 客户端请求
SpanKind.PRODUCER    # 消息生产者
SpanKind.CONSUMER    # 消息消费者
```

---

## 🧪 实验任务

完成以下任务来加深理解:

### 任务1: 添加子Span

修改代码,在主Span内创建子Span:

```python
with tracer.start_as_current_span("parent"):
    with tracer.start_as_current_span("child"):
        # 子操作
        pass
```

### 任务2: 添加更多属性

为Span添加至少5个自定义属性。

### 任务3: 模拟错误

故意触发一个异常,观察追踪输出。

### 任务4: 使用Jaeger

启动Docker Compose,将导出器改为OTLP,在Jaeger UI查看追踪。

---

## 🔧 故障排查

### 问题1: 没有看到输出

**原因**: SpanProcessor可能未刷新

**解决**:

```python
import atexit
atexit.register(lambda: trace.get_tracer_provider().shutdown())
```

### 问题2: 导入错误

**原因**: 依赖未安装

**解决**:

```bash
pip install --upgrade -r requirements.txt
```

### 问题3: Span没有父子关系

**原因**: 未使用 `start_as_current_span`

**解决**: 确保使用 `start_as_current_span` 而非 `start_span`

---

## 📚 延伸阅读

### 核心文档

- [01_核心概念与架构](../../01_Python_OTLP核心概念与架构.md)
- [03_Traces追踪实现](../../03_Python_Traces追踪实现.md)
- [速查表](../../速查表_QuickReference.md)

### 下一步示例

- [02_fastapi_integration](../02_fastapi_integration/) - FastAPI集成
- [03_async_tracing](../03_async_tracing/) - 异步追踪
- [04_production_ready](../04_production_ready/) - 生产配置

---

## 🎯 检查清单

完成本示例后,确保你能:

- [ ] 解释TracerProvider的作用
- [ ] 创建基本的Span
- [ ] 添加属性和事件
- [ ] 处理错误并记录到Span
- [ ] 理解Span的生命周期
- [ ] 配置不同的导出器

---

## 💡 最佳实践

1. **使用 `with` 语句**: 自动管理Span生命周期
2. **添加有意义的属性**: 便于后续分析
3. **记录关键事件**: 标记重要时刻
4. **处理异常**: 总是记录错误
5. **设置Service名称**: 便于识别

---

## 🤝 反馈与改进

有问题或建议?

- 提交Issue
- 贡献改进
- 分享经验

---

**创建时间**: 2025年10月10日  
**难度**: 入门级 🌟  
**预计时间**: 15分钟  
**完成度**: 可运行 ✅

**🎉 开始你的OpenTelemetry之旅! 🎉**-
