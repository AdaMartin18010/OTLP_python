# 🧪 测试套件

> OpenTelemetry Python实现的完整测试套件

---

## 📋 测试概览

本测试套件提供**完整的测试覆盖**,包括:

- ✅ **单元测试** (Unit Tests): 快速、隔离的组件测试
- ✅ **集成测试** (Integration Tests): 组件间交互测试
- ✅ **端到端测试** (E2E Tests): 完整流程测试
- ✅ **性能测试** (Performance Tests): 性能基准测试

---

## 🚀 快速开始

### 1. 安装依赖

```bash
cd python_implementations
pip install -r tests/requirements.txt
```

### 2. 运行所有测试

```bash
pytest
```

### 3. 运行特定类型的测试

```bash
# 只运行单元测试
pytest -m unit

# 只运行集成测试
pytest -m integration

# 只运行快速测试 (排除slow)
pytest -m "not slow"
```

### 4. 查看覆盖率报告

```bash
pytest --cov=. --cov-report=html
open htmlcov/index.html  # 或浏览器打开
```

---

## 📁 目录结构

```text
tests/
├── __init__.py                 # 测试套件初始化
├── conftest.py                 # Pytest配置和共享fixtures
├── requirements.txt            # 测试依赖
├── README.md                   # 本文件
│
├── unit/                       # 单元测试
│   ├── __init__.py
│   ├── test_telemetry_sdk.py           # TelemetrySDK测试
│   ├── test_samplers.py                # 采样策略测试
│   ├── test_sensitive_data_filter.py   # 数据过滤测试
│   ├── test_span_builder.py            # Span构建器测试
│   └── test_exporters.py               # 导出器测试
│
├── integration/                # 集成测试
│   ├── __init__.py
│   ├── test_microservices.py           # 微服务集成测试
│   ├── test_trace_propagation.py       # 追踪传播测试
│   └── test_cloud_platforms.py         # 云平台集成测试
│
└── e2e/                        # 端到端测试
    ├── __init__.py
    └── test_order_flow.py              # 订单完整流程测试
```

---

## 🎯 测试标记 (Markers)

使用pytest标记来组织和过滤测试:

| 标记 | 描述 | 使用示例 |
|------|------|----------|
| `@pytest.mark.unit` | 单元测试 | `pytest -m unit` |
| `@pytest.mark.integration` | 集成测试 | `pytest -m integration` |
| `@pytest.mark.e2e` | 端到端测试 | `pytest -m e2e` |
| `@pytest.mark.slow` | 慢速测试 | `pytest -m "not slow"` |
| `@pytest.mark.smoke` | 冒烟测试 | `pytest -m smoke` |

---

## 📊 测试覆盖率目标

| 模块 | 目标覆盖率 | 当前状态 |
|------|-----------|---------|
| 核心协议 | >80% | 🎯 目标中 |
| 数据模型 | >90% | 🎯 目标中 |
| 采样策略 | >85% | 🎯 目标中 |
| 安全合规 | >90% | 🎯 目标中 |
| 微服务示例 | >75% | 🎯 目标中 |
| **总体** | **>80%** | **🎯 目标中** |

---

## 🧪 测试示例

### 单元测试示例

```python
import pytest

class TestTelemetrySDK:
    @pytest.mark.unit
    def test_sdk_initialization(self):
        """测试SDK初始化"""
        from telemetry_sdk import TelemetrySDK
        
        sdk = TelemetrySDK(service_name="test-service")
        sdk.initialize()
        
        assert sdk._is_initialized == True
        sdk.shutdown()
```

### 集成测试示例

```python
import pytest
import httpx

class TestMicroservicesIntegration:
    @pytest.mark.integration
    @pytest.mark.asyncio
    async def test_order_flow(self):
        """测试订单流程"""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "http://localhost:8004/orders",
                json={"user_id": 1001, "items": [...]}
            )
            assert response.status_code == 200
```

### 使用Fixtures

```python
def test_create_span(tracer, sample_span_attributes):
    """使用共享fixtures"""
    with tracer.start_as_current_span("test-span") as span:
        for key, value in sample_span_attributes.items():
            span.set_attribute(key, value)
        assert len(span.attributes) > 0
```

---

## 🛠️ 常用命令

### 基础运行

```bash
# 运行所有测试
pytest

# 详细输出
pytest -v

# 非常详细的输出
pytest -vv

# 显示print输出
pytest -s
```

### 按类型运行

```bash
# 单元测试
pytest tests/unit/

# 集成测试
pytest tests/integration/

# 特定文件
pytest tests/unit/test_telemetry_sdk.py

# 特定测试
pytest tests/unit/test_telemetry_sdk.py::TestTelemetrySDKInitialization::test_sdk_creates_with_service_name
```

### 覆盖率报告

```bash
# 生成HTML报告
pytest --cov=. --cov-report=html

# 生成XML报告 (用于CI)
pytest --cov=. --cov-report=xml

# 终端报告
pytest --cov=. --cov-report=term-missing

# 只显示未覆盖的行
pytest --cov=. --cov-report=term:skip-covered
```

### 性能测试

```bash
# 使用pytest-benchmark
pytest --benchmark-only

# 比较基准
pytest --benchmark-compare
```

### 调试

```bash
# 在失败时进入pdb
pytest --pdb

# 在第一个失败后停止
pytest -x

# 重新运行失败的测试
pytest --lf

# 重新运行所有失败的,然后运行剩余的
pytest --ff
```

---

## 🔍 持续集成 (CI)

### GitHub Actions示例

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        pip install -r tests/requirements.txt
    
    - name: Run tests
      run: |
        pytest --cov=. --cov-report=xml
    
    - name: Upload coverage
      uses: codecov/codecov-action@v3
```

---

## 📈 性能基准

### 当前性能基准

| 操作 | 目标 | 测试方法 |
|------|------|----------|
| Span创建 | <1ms | `test_span_creation_performance` |
| Metric记录 | <0.5ms | `test_metric_record_performance` |
| 数据过滤 | <1ms/1000字符 | `test_filter_performance` |
| SDK初始化 | <100ms | `test_sdk_initialization_performance` |

### 运行性能测试

```bash
# 使用pytest-benchmark
pytest tests/unit/ --benchmark-only -v

# 生成性能报告
pytest tests/unit/ --benchmark-autosave
```

---

## 🐛 故障排查

### 问题1: 测试失败

**症状**: 某些测试失败

**解决方案**:
1. 检查依赖是否安装: `pip list | grep pytest`
2. 清理缓存: `pytest --cache-clear`
3. 查看详细输出: `pytest -vv --tb=long`

### 问题2: 导入错误

**症状**: `ModuleNotFoundError`

**解决方案**:
```bash
# 确保在正确目录
cd python_implementations

# 安装所有依赖
pip install -r tests/requirements.txt

# 检查Python路径
python -c "import sys; print(sys.path)"
```

### 问题3: 覆盖率低

**症状**: 覆盖率报告显示较低

**解决方案**:
1. 识别未覆盖的代码: `pytest --cov=. --cov-report=term-missing`
2. 添加针对性测试
3. 使用`# pragma: no cover`标记不需要测试的代码

---

## 📚 最佳实践

### 1. 测试命名

```python
# ✅ 好的命名
def test_sdk_initialization_with_service_name():
    pass

# ❌ 不好的命名
def test1():
    pass
```

### 2. 测试隔离

```python
# ✅ 每个测试独立
@pytest.fixture
def clean_env():
    original = os.environ.copy()
    yield
    os.environ.clear()
    os.environ.update(original)

# ❌ 测试间相互依赖
def test_a():
    global state
    state = "modified"

def test_b():
    # 依赖test_a的状态
    assert state == "modified"
```

### 3. 使用Fixtures

```python
# ✅ 复用fixtures
def test_with_fixture(tracer, meter, logger):
    # 使用共享资源
    pass

# ❌ 每个测试重复创建
def test_without_fixture():
    tracer = create_tracer()  # 重复代码
    meter = create_meter()
    ...
```

### 4. 断言清晰

```python
# ✅ 清晰的断言消息
assert result == expected, f"Expected {expected}, got {result}"

# ❌ 无消息的断言
assert result == expected
```

---

## 🎓 参考资源

- [Pytest官方文档](https://docs.pytest.org/)
- [pytest-cov文档](https://pytest-cov.readthedocs.io/)
- [OpenTelemetry Python SDK](https://opentelemetry-python.readthedocs.io/)
- [测试最佳实践](https://docs.python-guide.org/writing/tests/)

---

## 📞 获取帮助

- 🐛 **问题反馈**: [GitHub Issues](https://github.com/your-org/otlp-python/issues)
- 💬 **讨论**: [GitHub Discussions](https://github.com/your-org/otlp-python/discussions)
- 📖 **文档**: [README.md](../README.md)

---

**Made with ❤️ by OTLP Python Team**

*最后更新: 2025-10-11*

