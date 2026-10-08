# 测试指南

## 📁 测试结构

```
backend/
├── tests/
│   ├── conftest.py                      # 共享 fixtures
│   ├── __init__.py
│   └── integration/                     # 集成测试
│       ├── __init__.py
│       ├── test_memory_service.py       # 记忆服务测试
│       ├── test_emotion_engine.py       # 情绪引擎测试
│       └── test_api_endpoints.py        # API 端到端测试
├── pytest.ini                           # pytest 配置
└── requirements.txt                     # 依赖（包含 pytest）
```

---

## 🚀 快速开始

### 1. 安装测试依赖

```bash
cd backend
pip install pytest pytest-cov
```

或者把这些加入 `requirements.txt`：
```
pytest==7.4.3
pytest-cov==4.1.0
```

### 2. 运行所有测试

```bash
cd backend
pytest
```

### 3. 运行特定测试

```bash
# 运行单个文件
pytest tests/integration/test_memory_service.py

# 运行单个测试类
pytest tests/integration/test_memory_service.py::TestMemoryServiceCRUD

# 运行单个测试函数
pytest tests/integration/test_memory_service.py::TestMemoryServiceCRUD::test_create_memory_success

# 运行标记的测试
pytest -m integration  # 只运行集成测试
pytest -m "not slow"   # 跳过慢速测试
```

---

## 📊 测试选项

### 详细输出

```bash
pytest -v              # 详细模式（显示每个测试名称）
pytest -vv             # 超详细模式（显示更多细节）
pytest -s              # 显示 print 输出
```

### 覆盖率报告

```bash
# 生成覆盖率报告
pytest --cov=app --cov-report=term

# 生成 HTML 报告
pytest --cov=app --cov-report=html
# 然后打开 htmlcov/index.html

# 只看特定模块的覆盖率
pytest --cov=app.services --cov-report=term-missing
```

### 失败时停止

```bash
pytest -x              # 第一个失败后停止
pytest --maxfail=3     # 3 个失败后停止
```

### 重新运行失败的测试

```bash
pytest --lf            # 只运行上次失败的测试（last failed）
pytest --ff            # 先运行失败的，再运行成功的（failed first）
```

### 并行运行（更快）

```bash
pip install pytest-xdist
pytest -n auto         # 使用所有 CPU 核心
pytest -n 4            # 使用 4 个进程
```

---

## 🎯 PyCharm 中运行

### 方法 1：点击运行按钮
- 打开测试文件
- 点击行号旁边的绿色 ▶️ 按钮
- 选择 "Run 'pytest in test_xxx'"

### 方法 2：右键运行
- 右键点击测试文件/函数/类
- 选择 "Run 'pytest in ...'"

### 方法 3：配置运行配置
1. 菜单 → Run → Edit Configurations
2. 点击 + → Python tests → pytest
3. 配置：
   - Target: `tests/`
   - Working directory: `backend/`
   - Environment: `PYTHONPATH=.`
4. 点击 OK，然后运行

### 查看结果
- 下方 "Run" 面板显示测试结果
- ✅ 绿色 = 通过
- ❌ 红色 = 失败
- 点击测试可以跳转到代码
- 右键可以导出 HTML 报告

---

## 📝 编写新测试

### 1. 创建测试文件

文件名必须以 `test_` 开头：
```
tests/integration/test_my_feature.py
```

### 2. 编写测试函数

```python
import pytest

@pytest.mark.integration
def test_my_feature(app, test_user):
    """测试描述"""
    with app.app_context():
        # 准备数据
        ...
        
        # 执行操作
        result = my_function()
        
        # 验证结果
        assert result == expected
```

### 3. 使用 fixtures

```python
def test_with_user(app, test_user):
    """test_user 会自动创建"""
    with app.app_context():
        assert test_user.username == 'test_user'

def test_with_auth(client, auth_headers):
    """auth_headers 包含登录 token"""
    response = client.get('/api/memories/', headers=auth_headers)
    assert response.status_code == 200
```

### 4. 参数化测试

```python
@pytest.mark.parametrize("input,expected", [
    ("hello", "HELLO"),
    ("world", "WORLD"),
    ("123", "123"),
])
def test_uppercase(input, expected):
    assert input.upper() == expected
```

---

## 🐛 调试测试

### 在测试中断点调试

1. 在测试代码中设置断点
2. 右键测试 → Debug 'pytest in ...'
3. 调试器会在断点处停止

### 使用 pdb

```python
def test_debug(app, test_user):
    with app.app_context():
        result = my_function()
        import pdb; pdb.set_trace()  # 在这里停止
        assert result == expected
```

### 查看失败详情

```bash
pytest --tb=long       # 完整回溯
pytest --tb=short      # 简短回溯（默认）
pytest --tb=line       # 单行回溯
```

---

## ✅ 测试最佳实践

### 1. 测试命名
- 文件：`test_<模块名>.py`
- 类：`Test<功能名>`
- 函数：`test_<具体场景>`

```python
# ✅ 好的命名
def test_create_memory_success()
def test_create_memory_invalid_category()
def test_update_memory_not_found()

# ❌ 不好的命名
def test_memory()
def test_1()
def test_bug_fix()
```

### 2. 一个测试只测一件事

```python
# ✅ 好
def test_create_memory():
    memory = create_memory()
    assert memory.id is not None

def test_retrieve_memory():
    memory = create_memory()
    retrieved = get_memory(memory.id)
    assert retrieved.id == memory.id

# ❌ 不好（一个测试做太多事）
def test_memory_crud():
    memory = create_memory()
    assert memory.id is not None
    retrieved = get_memory(memory.id)
    assert retrieved.id == memory.id
    updated = update_memory(memory.id)
    assert updated.value == 'new'
    delete_memory(memory.id)
```

### 3. 使用描述性的断言消息

```python
# ✅ 好
assert len(memories) == 3, f"期望 3 条记忆，实际 {len(memories)} 条"

# ❌ 不好
assert len(memories) == 3
```

### 4. 测试边界条件

```python
def test_injection_max_chars():
    # 测试正常情况
    injection = build_injection(user_id, max_chars=1000)
    assert len(injection) < 1000
    
    # 测试边界：0
    injection = build_injection(user_id, max_chars=0)
    assert injection == ''
    
    # 测试边界：很大的数
    injection = build_injection(user_id, max_chars=999999)
    assert injection != ''
```

### 5. 测试异常情况

```python
def test_delete_nonexistent_memory():
    with pytest.raises(AppError) as exc_info:
        delete_memory('invalid-id')
    
    assert exc_info.value.status_code == 404
    assert '不存在' in str(exc_info.value)
```

---

## 🔄 CI/CD 集成

测试会在每次 `git push` 时自动运行（见 `.github/workflows/test.yml`）。

本地运行与 CI 相同的测试：
```bash
pytest --cov=app --cov-report=term
```

---

## 📈 覆盖率目标

| 模块 | 目标覆盖率 |
|------|----------|
| `app/services/` | 90%+ |
| `app/models/` | 80%+ |
| `app/api/` | 70%+ |
| `app/utils/` | 80%+ |

查看当前覆盖率：
```bash
pytest --cov=app --cov-report=term-missing
```

---

## 🎓 学习资源

- [pytest 官方文档](https://docs.pytest.org/)
- [pytest fixtures 指南](https://docs.pytest.org/en/stable/fixture.html)
- [参数化测试](https://docs.pytest.org/en/stable/parametrize.html)

---

## ❓ 常见问题

### Q: 测试失败了，但我的代码是对的？
A: 检查测试数据库是否干净。每个测试应该使用内存数据库（`:memory:`），测试结束后自动清理。

### Q: 测试很慢怎么办？
A: 
1. 使用 `pytest -n auto` 并行运行
2. 使用 `pytest -m "not slow"` 跳过慢测试
3. 检查是否在测试中调用了真实的外部 API

### Q: 如何测试需要登录的 API？
A: 使用 `auth_headers` fixture：
```python
def test_api(client, auth_headers):
    response = client.get('/api/memories/', headers=auth_headers)
```

### Q: 如何 mock 外部服务（如 LLM API）？
A: 使用 `unittest.mock` 或 `pytest-mock`：
```python
def test_chat(mocker):
    mocker.patch('app.providers.llm.chatanywhere.ChatAnywhereProvider.chat',
                 return_value="模拟的回复")
    # 测试代码...
```

---

## 🎉 开始测试吧！

```bash
cd backend
pytest -v
```

祝你测试愉快！🚀
