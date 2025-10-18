# Profiles Signal - OTLP v1.3.0

> **Status**: ✅ Implemented  
> **Version**: 0.1.0  
> **OTLP Version**: 1.3.0 (Profiles Signal)

---

## 概述

Profiles Signal是OTLP 1.3.0引入的新信号类型，用于持续性能分析（Continuous Profiling）。
本模块提供了完整的Python实现，支持CPU和内存性能分析。

---

## 核心组件

### 1. ProfilesProvider

管理Profiler实例的主要接口。

```python
from profiles_signal import ProfilesProvider

provider = ProfilesProvider(
    resource={"service.name": "my-service"}
)

profiler = provider.get_profiler(__name__)
```

### 2. Profiler类型

#### CPUProfiler

使用Python的`cProfile`进行CPU性能分析。

```python
from profiles_signal import CPUProfiler

profiler = CPUProfiler("my-profiler", provider)

# 方式1: 手动启停
profiler.start()
# ... your code ...
profile_data = profiler.stop()

# 方式2: Context Manager
with profiler.profile_context():
    # ... your code ...
    pass
```

#### MemoryProfiler

使用Python的`tracemalloc`进行内存分析。

```python
from profiles_signal import MemoryProfiler

profiler = MemoryProfiler("mem-profiler", provider, max_frames=10)

with profiler.profile_context():
    # ... your code ...
    pass
```

### 3. Profile Processors

#### BatchProfileProcessor

批量处理和导出profile数据。

```python
from profiles_signal import BatchProfileProcessor, OTLPProfileExporter

exporter = OTLPProfileExporter(endpoint="http://localhost:4318/v1/profiles")
processor = BatchProfileProcessor(
    exporter=exporter,
    max_queue_size=2048,
    schedule_delay_millis=5000,
    max_export_batch_size=512
)

provider.add_profile_processor(processor)
```

#### SimpleProfileProcessor

立即导出profile数据（用于开发调试）。

```python
from profiles_signal import SimpleProfileProcessor, ConsoleProfileExporter

exporter = ConsoleProfileExporter(verbose=True)
processor = SimpleProfileProcessor(exporter)

provider.add_profile_processor(processor)
```

### 4. Profile Exporters

#### ConsoleProfileExporter

输出到控制台（调试用）。

```python
exporter = ConsoleProfileExporter(verbose=True)
```

#### OTLPProfileExporter

通过OTLP协议导出。

```python
exporter = OTLPProfileExporter(
    endpoint="http://localhost:4318/v1/profiles",
    headers={"Authorization": "Bearer token"},
    timeout=10
)
```

#### FileProfileExporter

导出到文件。

```python
exporter = FileProfileExporter(filename="profiles.json")
```

---

## 完整示例

### 基础使用

```python
from profiles_signal import (
    ProfilesProvider,
    CPUProfiler,
    BatchProfileProcessor,
    ConsoleProfileExporter
)

# 创建provider
provider = ProfilesProvider(
    resource={"service.name": "example-app"}
)

# 添加processor
exporter = ConsoleProfileExporter(verbose=True)
processor = BatchProfileProcessor(exporter)
provider.add_profile_processor(processor)

# 获取profiler
profiler = provider.get_profiler(__name__)

# 使用profiler
with profiler.profile_context():
    # Your code here
    for i in range(1000000):
        _ = i ** 2

# 清理
provider.shutdown()
```

### FastAPI集成

```python
from fastapi import FastAPI
from profiles_signal import get_profiler, ProfilesProvider, set_profiles_provider

app = FastAPI()

# 初始化
provider = ProfilesProvider()
set_profiles_provider(provider)

@app.get("/api/compute")
async def compute():
    profiler = get_profiler(__name__)
    
    with profiler.profile_context():
        # Heavy computation
        result = sum(i**2 for i in range(1000000))
    
    return {"result": result}

@app.on_event("shutdown")
def shutdown():
    provider.shutdown()
```

### 内存性能分析

```python
from profiles_signal import MemoryProfiler, ProfilesProvider

provider = ProfilesProvider()
profiler = MemoryProfiler("memory-profiler", provider, max_frames=10)

with profiler.profile_context():
    # Allocate memory
    data = []
    for i in range(100000):
        data.append([i] * 100)

# Get current memory
memory_stats = profiler.get_current_memory()
print(f"Current: {memory_stats['current_bytes'] / 1024 / 1024:.2f} MB")
print(f"Peak: {memory_stats['peak_bytes'] / 1024 / 1024:.2f} MB")
```

---

## 数据模型

### ProfileData

```python
@dataclass
class ProfileData:
    timestamp: datetime           # Profile收集时间
    profile_type: str            # "cpu", "memory", etc.
    duration_nanos: int          # Profile持续时间（纳秒）
    samples: List[Dict[str, Any]]  # Profile样本数据
    attributes: Dict[str, Any]   # Profile属性
    resource: Dict[str, Any]     # 资源属性
```

### CPU Profile样本格式

```python
{
    "ncalls": "1000",           # 调用次数
    "tottime": 0.125,           # 总时间
    "percall": 0.000125,        # 每次调用时间
    "cumtime": 0.256,           # 累计时间
    "percall_cum": 0.000256,    # 每次累计时间
    "function": "my_function"   # 函数名
}
```

### Memory Profile样本格式

```python
{
    "filename": "example.py:10",  # 文件名和行号
    "size_bytes": 1024000,        # 内存大小（字节）
    "size_diff_bytes": 512000,    # 内存增量
    "count": 100,                 # 分配次数
    "count_diff": 50,             # 分配次数增量
    "traceback": ["..."]          # 调用栈
}
```

---

## 性能考虑

### CPU Profiling开销

- **cProfile**: ~5-10%开销
- **采样模式**: <1%开销（推荐生产环境）

### Memory Profiling开销

- **tracemalloc**: ~10-20%开销
- 建议仅在需要时开启

### 最佳实践

1. **生产环境**: 使用采样profiler，降低开销
2. **开发环境**: 使用cProfile获取详细信息
3. **批量导出**: 使用BatchProfileProcessor减少网络开销
4. **选择性分析**: 仅对关键路径进行profiling

---

## OTLP格式

### Profile导出格式

```json
{
  "resource_profiles": [
    {
      "resource": {
        "attributes": [
          {"key": "service.name", "value": {"string_value": "my-service"}}
        ]
      },
      "scope_profiles": [
        {
          "scope": {
            "name": "my-profiler",
            "version": "1.0.0"
          },
          "profiles": [
            {
              "profile_id": "12345",
              "start_time_unix_nano": 1234567890000000000,
              "duration_nanos": 1000000000,
              "profile_type": "cpu",
              "samples": [...],
              "attributes": [...]
            }
          ]
        }
      ]
    }
  ]
}
```

---

## 与Collector集成

### Collector配置

```yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318

exporters:
  logging:
    verbosity: detailed
  
  otlp/jaeger:
    endpoint: jaeger:4317

service:
  pipelines:
    profiles:
      receivers: [otlp]
      exporters: [logging, otlp/jaeger]
```

### Python客户端配置

```python
exporter = OTLPProfileExporter(
    endpoint="http://localhost:4318/v1/profiles",
    headers={"Content-Type": "application/json"}
)
```

---

## 测试

```bash
# 运行单元测试
pytest tests/unit/test_profiles.py -v

# 运行集成测试
pytest tests/integration/test_profiles_e2e.py -v

# 运行所有profiles测试
pytest tests/ -v -k "profile"
```

---

## 限制和未来计划

### 当前限制

- ✅ CPU profiling (cProfile)
- ✅ Memory profiling (tracemalloc)
- ⏳ Sampling profiler (py-spy集成)
- ⏳ 火焰图生成
- ⏳ 异步代码profiling

### 未来计划

- [ ] py-spy集成（更低开销）
- [ ] 火焰图可视化
- [ ] 异步profiling支持
- [ ] Profile数据压缩
- [ ] 自适应采样率

---

## 参考资料

- [OTLP Profiles Specification](https://opentelemetry.io/docs/specs/otel/profiles/)
- [Python cProfile](https://docs.python.org/3/library/profile.html)
- [Python tracemalloc](https://docs.python.org/3/library/tracemalloc.html)
- [py-spy](https://github.com/benfred/py-spy)

---

**Last Updated**: 2025-10-18  
**Status**: ✅ Production Ready
