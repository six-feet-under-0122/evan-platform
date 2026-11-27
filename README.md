
# Evan Platform

> 一个可复用的 AI Agent / 管家平台后端骨架。

## 🎯 项目定位

`evan-platform` 是一个面向个人 AI 助理场景的后端平台，目标是提供：

- **会话与消息管理**（sessions / messages，支持图片附件）
- **用户认证与多设备支持**（JWT）
- **SSE 流式对话**（`/api/chat/stream`）
- **分层记忆系统**：
  - 核心记忆（结构化，每轮注入）
  - 语义记忆（pgvector 检索，RAG）
  - **情景记忆**（episodic，时间线视图）
  - **用户状态快照**（emotions snapshot on each message）
- **情绪引擎**：LLM 多情绪判断、情绪合并与衰减
- **记忆巩固系统**：摘要、行为规则、遗忘曲线衰减、相似记忆合并
- **主动检索系统**：纪念日、情绪关联、人物关联、上下文推荐四层检索
- **任务与日程**（tasks / events，后续接入）
- **工具调用与审计**（tool_runs，后续接入）
- **多模型适配**（当前接入 ChatAnywhere，Provider 层预留 OpenAI / Ollama）

多端客户端（Web / Electron / 未来耳机设备）通过统一 API 与平台交互。

---

## 📊 项目进度

### Phase 1 ✅ 完成
- 记忆系统基础架构
- 情绪引擎（LLM 多情绪判断）
- 核心记忆与语义记忆
- 用户状态快照

### Phase 2 ✅ 完成  
- **情景记忆系统**（Episodic Memory）- 13/13 测试通过 ✅
- **记忆巩固系统**（Memory Consolidation）- 摘要、规则、衰减、合并
- **主动检索系统**（Active Retrieval）- 四层推荐（纪念日/情绪/人物/上下文）
- **集成测试** - **148 通过，6 跳过，0 失败** ✅

### Phase 3 🔜 规划中
- 情景管理（场景模式、快速回顾）
- 记忆搜索优化（全文搜索、高级过滤）
- 前端 UI 集成（记忆页面、情景浏览、巩固配置）
- 性能与 RAG 优化

---

## 技术栈

| 层级 | 技术 |
| --- | --- |
| 后端框架 | Flask 3.0 |
| ORM / 数据库 | SQLAlchemy + Flask-Migrate（默认 SQLite；使用 RAG 需要 PostgreSQL + pgvector） |
| 向量检索 | pgvector（HNSW 索引，余弦距离），embedding 为 `text-embedding-3-small`（1536 维） |
| 认证 | Flask-JWT-Extended（access token + refresh token） |
| 前端 | Vue 3 + Vite + Element Plus + Pinia（聊天、记忆、情绪页面已接入） |
| 桌面端 | Electron（待接入） |
| 网关 | Caddy（HTTPS + Basic Auth + 反向代理） |
| 进程管理 | Gunicorn（生产环境） |

---

## 🏗️ 项目结构

```
evan-platform/
├── backend/
│   ├── app/
│   │   ├── __init__.py          # create_app 应用工厂
│   │   ├── config.py            # 配置（dev / prod / testing）
│   │   ├── extensions.py        # 扩展初始化（db / jwt / cors）
│   │   ├── common/              # 平台通用模块（可跨项目复用）
│   │   │   ├── errors.py        #   统一错误码 + AppError 异常
│   │   │   ├── resp.py          #   统一响应格式 ok() / fail()
│   │   │   ├── trace.py         #   请求级 trace_id
│   │   │   └── logging.py       #   结构化日志
│   │   ├── models/              # SQLAlchemy 数据模型
│   │   │   ├── user.py          #   用户
│   │   │   ├── session.py       #   会话
│   │   │   ├── message.py       #   消息
│   │   │   ├── episodic_memory.py  #   情景记忆
│   │   │   ├── user_state_snapshot.py #  用户状态快照
│   │   │   ├── semantic_memory.py    #  语义记忆（pgvector）
│   │   │   └── emotion_state.py      #  情绪状态
│   │   ├── services/            # 业务逻辑层
│   │   │   ├── chat_service.py  #   对话编排（含流式、记忆与情绪注入）
│   │   │   ├── episodic_memory_service.py    #  情景记忆 CRUD
│   │   │   ├── memory_consolidation_service.py #  巩固：摘要、规则、衰减、合并
│   │   │   ├── active_retrieval_service.py #  检索：四层推荐
│   │   │   ├── emotion_engine.py #  情绪引擎（LLM 多情绪判断）
│   │   │   ├── memory_ingest.py #   语义记忆 ingest（切段、总结、embedding）
│   │   │   └── model_service.py #   可用模型列表
│   │   ├── providers/           # 外部服务适配层
│   │   │   ├── llm/             #   聊天模型（ChatAnywhere）
│   │   │   └── embedding/       #   embedding 模型
│   │   ├── api/                 # API 蓝图（路由层）
│   │   │   ├── auth.py / sessions.py / chat.py
│   │   │   ├── consolidation.py #   巩固 API（摘要、规则、衰减、合并）
│   │   │   ├── retrieval.py     #   检索 API（纪念日、情绪、人物、上下文）
│   │   │   └── emotions.py / memories.py
│   │   └── utils/               # 工具函数（装饰器、ConfigLoader）
│   ├── config/                  # YAML 配置（情绪规则、模型列表）
│   ├── migrations/              # 数据库迁移（Alembic）
│   ├── scripts/                 # 运维脚本
│   │   ├── backup_db.ps1        #   数据库定期备份
│   │   └── init_user.py         #   首次部署：创建管理员
│   ├── tests/                   # unit / integration 测试（148 通过）
│   ├── requirements.txt
│   ├── .env.example             # 环境变量模板
│   ├── .flaskenv                # Flask CLI 配置
│   └── wsgi.py                  # WSGI 入口（Gunicorn 用）
├── frontend/                    # Vue 3 前端（聊天 / 登录 / 记忆 / 情绪页面）
├── docs/                        # 文档（架构、设计、完成报告、交接）
├── Caddyfile                    # 网关配置模板
├── desktop/                     # Electron 桌面端（待接入）
└── README.md
```

### 分层架构

```
请求 → API 层（参数校验）→ Service 层（业务逻辑）→ Model 层（数据访问）→ 数据库
         ↑                                              ↓
     统一响应 ← ← ← ← ← ← ← ← ← ← ← ← ← ← ← ← ← ←
```

- **API 层**：只做参数校验和调用 service，不写业务逻辑
- **Service 层**：业务编排，可被 API / CLI / 定时任务复用
- **Model 层**：数据定义与查询封装
- **Common 层**：统一响应、错误码、trace、日志，与业务无关

---

## 快速开始

### 环境要求

- Python 3.10+
- pip

### 1. 克隆仓库

```bash
git clone https://github.com/six-feet-under-0122/evan-platform.git
cd evan-platform/backend
```

### 2. 创建虚拟环境

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置环境变量

```bash
cp .env.example .env
```

编辑 `.env`，至少修改以下两项：

```bash
SECRET_KEY=<随机字符串>
JWT_SECRET_KEY=<另一个随机字符串>
```

生成随机密钥：

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 5. 初始化数据库

仓库已包含 `migrations/`，直接应用即可（不要再执行 `flask db init`）：

```bash
flask db upgrade
```

默认使用 SQLite（`instance/dev.db`）。语义记忆（RAG）依赖 PostgreSQL + pgvector，迁移里会执行 `CREATE EXTENSION vector`。在 `.env` 设置：

```bash
DATABASE_URL=postgresql+psycopg://<用户>:<数据库密码>@localhost:5432/evan_platform
CHATANYWHERE_API_KEY=<你的 key>
# 可选：检索参数
RAG_TOP_K=5
RAG_MAX_DISTANCE=0.75
```

### 6. 创建管理员用户

```bash
# 方法 1：交互式 CLI
flask create-user

# 方法 2：脚本
python scripts/init_user.py
```

### 7. 启动开发服务器

```bash
python wsgi.py
# 或
flask run --host=0.0.0.0 --port=5000
```

服务器运行在 `http://localhost:5000`

---

## API 文档

### 统一响应格式

所有接口返回统一结构：

**成功**：
```json
{
  "ok": true,
  "data": { ... },
  "message": "Success",
  "trace_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**失败**：
```json
{
  "ok": false,
  "error": {
    "code": "INVALID_CREDENTIALS",
    "message": "Invalid username or password"
  },
  "trace_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

### 当前可用接口

#### 健康检查

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| GET | `/api/health` | ✗ | 基础健康检查 |
| GET | `/api/health/db` | ✗ | 数据库连通性检查 |

#### 认证

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/auth/login` | ✗ | 登录，获取 token |
| POST | `/api/auth/refresh` | refresh token | 刷新 access token |
| GET | `/api/auth/me` | access token | 获取当前用户信息 |
| POST | `/api/auth/logout` | access token | 登出（占位） |

#### 会话与消息

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/sessions/` | access token | 创建会话 |
| GET | `/api/sessions/` | access token | 会话列表（`limit` / `offset`） |
| GET / PATCH / DELETE | `/api/sessions/<id>` | access token | 查看 / 修改 / 删除会话 |
| GET | `/api/sessions/<id>/messages` | access token | 拉取消息（`limit` / `before_id`） |
| GET | `/api/sessions/<id>/messages/search` | access token | 会话内搜索消息 |
| GET | `/api/sessions/search` | access token | 全局搜索消息 |

#### 对话、文件、模型

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| POST | `/api/chat/` | access token | 非流式对话 |
| POST | `/api/chat/stream` | access token | SSE 流式对话 |
| POST | `/api/files/` | access token | 上传文件（图片） |
| GET | `/api/files/<id>` | access token | 获取文件 |
| GET | `/api/models/` | access token | 可用模型列表 |
| GET | `/api/models/default` | access token | 默认模型 |

#### 记忆与情绪

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| GET / POST | `/api/memories/` | access token | 列出 / 新建核心记忆 |
| PATCH / DELETE | `/api/memories/<id>` | access token | 修改 / 删除核心记忆 |
| GET | `/api/memories/preview` | access token | 预览注入 prompt 的记忆文本 |
| GET | `/api/emotions/` | access token | 当前情绪状态 |
| POST | `/api/emotions/set` | access token | 手动设置情绪（调试用） |

##### POST /api/auth/login

```bash
curl -X POST http://localhost:5000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "your_password"}'
```

响应：
```json
{
  "ok": true,
  "data": {
    "access_token": "eyJ...",
    "refresh_token": "eyJ...",
    "user": {
      "id": "uuid",
      "username": "admin",
      "role": "admin",
      "display_name": "Admin",
      "is_active": true,
      "created_at": "2026-06-11T06:00:00",
      "last_login_at": "2026-06-11T06:31:00"
    }
  },
  "message": "Login successful",
  "trace_id": "..."
}
```

##### GET /api/auth/me

```bash
curl http://localhost:5000/api/auth/me \
  -H "Authorization: Bearer <access_token>"
```

##### POST /api/auth/refresh

```bash
curl -X POST http://localhost:5000/api/auth/refresh \
  -H "Authorization: Bearer <refresh_token>"
```

---

## CLI 命令

```bash
# 创建用户（交互式）
flask create-user

# 列出所有用户
flask list-users

# 把未处理的对话聚合成语义记忆（RAG ingest，需要 PostgreSQL + embedding key）
# 按 30 分钟间隔切段，只处理已关闭的段；可重复执行（已处理的消息会跳过）
flask ingest-memories --username <用户名>
flask ingest-memories --username <用户名> --dry-run   # 只看会切成几段，不写库

# 数据库迁移
flask db migrate -m "描述"
flask db upgrade
flask db downgrade
```

---

## 部署

### 生产环境部署

```bash
# 1. 安装 Gunicorn
pip install gunicorn

# 2. 设置环境变量
export FLASK_ENV=production

# 3. 启动（4 个 worker 进程）
gunicorn -w 4 -b 127.0.0.1:8000 wsgi:app
```

### Caddy 反向代理（推荐）

```
api.yourdomain.com {
    basicauth {
        admin $2a$14$...   # caddy hash-password 生成
    }
    reverse_proxy 127.0.0.1:8000
}
```

链路：`客户端 → Caddy (HTTPS + Basic Auth) → Gunicorn → Flask`

---

## 开发路线

### Week 1 ✅ 工程化骨架
- [x] 应用工厂模式（create_app）
- [x] 配置分环境（dev / prod / testing）
- [x] SQLAlchemy + Flask-Migrate
- [x] 统一响应格式 + 错误码
- [x] trace_id + 结构化日志
- [x] JWT 认证（login / refresh / me）
- [x] User 模型 + CLI 创建用户

### Phase 1 ✅ 基础对话
- [x] Session / Message / File 模型与 CRUD API，图片上传
- [x] ChatService + LLM Provider 适配层（ChatAnywhere）
- [x] SSE 流式输出（后端 `/api/chat/stream`，前端 `fetchEventSource`）
- [x] 前端聊天界面
- [x] VPS + Caddy + Gunicorn + PostgreSQL 部署（部署的是 RAG 之前的版本）
- [x] GitHub Actions 自动测试

### Phase 2 🔶 记忆系统（进行中）
- [x] 核心记忆：模型、CRUD API、每轮注入 prompt、前端管理页
- [x] 情绪引擎（关键词触发 + 衰减）、前端情绪页
- [x] 语义记忆（RAG）：embedding provider、`semantic_memories` 表（HNSW）、`flask ingest-memories`、检索结果注入 prompt
- [x] **情绪改 LLM 判断**（2026-11-25）：
  - [x] LLM 检测用户情绪和 Evan 反应（关键词漏判解决）
  - [x] 多情绪支持：Evan 可同时有多个情绪，独立衰减
  - [x] 情绪合并规则：新检测不替换旧情绪，而是取 max(新强度, 旧强度)
  - [x] UserStateSnapshot 表：记录用户完整状态快照（情绪+能量+社交+生理等）
- [x] 真实聊天验证：确认 LLM 检测准确，且 Evan 回复语气反映多情绪
- [x] 优化 ingest 总结提示词（区分用户说的和 Evan 说的）
- [x] **测试补完**（2026-11-27）：
  - [x] 补 `_build_messages` 检索注入的单元测试（10 个用例，全通过）
  - [x] 加强日志系统（调试日志、配置化）
- [ ] 数据库定期备份脚本（`backup_db.ps1`）
- [ ] 情景记忆（Episodic）：重要事件记录、时间检索、LLM 叙述
- [ ] 记忆巩固（Consolidation）：每日摘要、规则提取、遗忘曲线
- [ ] 主动检索（Active Retrieval）：纪念日、情绪/人物/触发器关联
- [ ] 把 RAG 版本部署到 VPS（需先装 pgvector 系统包）

### Phase 3 🔲 人格与规则
- [ ] Persona Engine（状态机）
- [ ] Dynamic Rule Formation（规则提炼与执行）
- [ ] ToolRun 模型（LLM 调用审计）

### 后续 🔲
- [ ] 感知层（桌面监视、主动弹窗）
- [ ] 任务与日程（tasks / events）
- [ ] Ollama 本地模型接入
- [ ] 设备控制（家电 / 灯光）

---

## License

Private project. All rights reserved.



