# MemCurator（忆策）

> 面向 AI Agent 的长期记忆服务：**写入收干净，召回找得准，记忆记得对。**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Apache%202.0-green)

---

## 项目简介

**MemCurator（忆策）** 是面向 AI Agent 的长期记忆服务，对外只暴露 **写入（Add）** 与 **召回（Search）** 两个接口。它把清洗后的对话沉淀为 **证据、记忆（含用户画像）、片段摘要、主题状态、技能与经验** 五层，并通过双时态、去重合并、冲突消解、覆盖失效与遗忘衰减让记忆持续演化。召回先做关键词、向量、画像、片段与关系图多路并行，再由 **证据决策模型** 判断是否缺信息，缺什么就定向补哪一跳；最后融合、过滤、重排并弃答。系统支持本地 `docker compose` 一键启动，模型配置全部放在 `.env`，适合 Agent 长期协作与私有化部署。

---

## 目录

- [项目简介](#项目简介)
- [核心特性](#核心特性)
- [架构](#架构)
- [快速开始](#快速开始)
- [配置](#配置)
- [API 示例](#api-示例)
- [项目结构](#项目结构)
- [开发与测试](#开发与测试)
- [路线图](#路线图)
- [文档](#文档)
- [贡献](#贡献)
- [许可证](#许可证)

---

## 核心特性

- **两个稳定接口**：`POST /v1/add`、`POST /v1/search`，契约对齐 Agent Memory Leaderboard。
- **写入立即可搜**：L1 证据同步落库并建立关键词/向量索引；L2/L3 抽取异步进行，不阻塞写入。
- **L1-L5 分层**：证据层 → 记忆层（含画像）→ 片段摘要层 → 主题状态层 → 技能与经验层。
- **双时态**：事件时间、系统记录时间、有效区间分开；支持 `valid_at` / `known_at`、覆盖失效与历史查询。
- **治理闭环**：去重、合并、冲突消解、覆盖链、过期检查、艾宾浩斯衰减与归档。
- **两阶段召回**：第一阶段多路召回；第二阶段由决策模型判断“够不够/缺哪些原子”，再定向补取。
- **混合检索**：关键词（PostgreSQL FTS）+ 向量（pgvector）+ 画像 + 片段 + 关系图，排名融合后重排。
- **安全与可控**：来源/信任分级、指令性文本检测、租户隔离、审计、删除级联、日 token 配额。
- **本地优先**：`docker compose up -d` 一键起 API、worker、PostgreSQL、Redis；所有模型配置进 `.env`。

---

## 架构

![整体架构](docs/images/architecture.png)

**写入流程：**

![写入流程](docs/images/write-flow.png)

**召回流程：**

![召回流程](docs/images/recall-flow.png)

**夜间巩固（Dreaming）：**

![夜间巩固](docs/images/dreaming-flow.png)

更多讲解见 [`docs/架构图解.md`](docs/架构图解.md)。

---

## 快速开始

### 1. 前置条件

- Docker 24+ 与 Docker Compose v2
- 本地可用端口：`8000`（API）、`5432`（PostgreSQL）、`6379`（Redis）

### 2. 启动

```bash
cp .env.example .env
# 默认使用本地回退模式，不需要外部 API Key 即可跑通链路
docker compose up -d --build
```

检查服务：

```bash
curl http://localhost:8000/healthz
curl http://localhost:8000/readyz
```

### 3. 写入一条记忆

```bash
curl -X POST http://localhost:8000/v1/add \
  -H "Authorization: Bearer change_me" \
  -H "Content-Type: application/json" \
  -d '{
    "request_id": "demo-add-001",
    "user_id": "u_1001",
    "session_id": "s_001",
    "scenario": "chat",
    "messages": [
      {"role": "user", "content": "我家在青山镇，以后咖啡只喝美式。", "timestamp": 1704067200000},
      {"role": "assistant", "content": "记住了：你家在青山镇；咖啡默认美式。", "timestamp": 1704067800000}
    ],
    "add_options": {"flush": true}
  }'
```

### 4. 召回

```bash
curl -X POST http://localhost:8000/v1/search \
  -H "Authorization: Bearer change_me" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "我家在哪个城市？",
    "user_id": "u_1001",
    "top_k": 8,
    "recall_options": {"mode": "auto", "multi_hop": "auto"}
  }'
```

> 默认本地回退模式只用于跑通链路。要获得真实抽取、决策与多跳效果，请在 `.env` 配置 `LLM_PROVIDER=openai_compatible`、`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`，以及 `EMBEDDING_PROVIDER=openai_compatible` 和对应向量模型。

---

## 配置

配置全部通过 `.env` 注入，示例见 [`.env.example`](.env.example)。

| 变量 | 默认 | 说明 |
|---|---|---|
| `MEMCURATOR_API_KEY` | `change_me` | 对外 API Key |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL + pgvector |
| `REDIS_URL` | `redis://redis:6379/0` | 任务队列 |
| `LLM_PROVIDER` | `disabled` | `disabled` / `openai_compatible` |
| `LLM_BASE_URL` / `LLM_API_KEY` / `LLM_MODEL` | 空 | OpenAI 兼容模型 |
| `LLM_EXTRACT_MODEL` | 空 | L2 抽取模型；留空复用 `LLM_MODEL` |
| `LLM_JUDGE_MODEL` | 空 | 决策/判定模型；留空复用 `LLM_MODEL` |
| `EMBEDDING_PROVIDER` | `local` | `local` / `openai_compatible` |
| `EMBEDDING_MODEL` | `BAAI/bge-m3` | 向量模型 |
| `EMBEDDING_DIM` | `1024` | 向量维度，建表后修改需迁移 |
| `MULTI_HOP_ENABLED` | `true` | 第二阶段总开关 |
| `JEV_PROVIDER` | `llm` | 证据决策模型（当前支持 `llm`） |
| `RECALL_DEFAULT_BUDGET` | `1200` | 单次返回 token 预算 |
| `QUOTA_USER_DAILY_TOKENS` | `50000` | 每用户日 token 配额 |

---

## API 示例

### Add

```json
{
  "request_id": "demo-add-001",
  "messages": [
    {"role": "user", "content": "我家在青山镇，以后咖啡只喝美式。", "timestamp": 1704067200000}
  ],
  "user_id": "u_1001",
  "session_id": "s_001"
}
```

响应：

```json
{
  "success": true,
  "request_id": "demo-add-001",
  "user_id": "u_1001",
  "session_id": "s_001"
}
```

### Search

```json
{
  "query": "我家在哪个城市？",
  "user_id": "u_1001",
  "top_k": 8
}
```

响应：

```json
{
  "data": [
    {"id": "mem_...", "content": "我家在青山镇", "score": 0.82, "created_at": "2026-12-15T..."}
  ],
  "meta": {
    "abstained": false,
    "missing": ["青山镇所属城市"],
    "trace": {"hops": 2, "multi_hop": true}
  }
}
```

接口契约见 [Agent Memory Leaderboard API Guide](https://agentmemoryleaderboard.ai/api-guide?lang=zh)。

---

## 项目结构

```text
memcurator/
├── app/
│   ├── api/                 # Add / Search / 内部接口
│   ├── core/                # 配置、日志、鉴权、时间解析
│   ├── db/                  # SQLAlchemy 模型与迁移
│   ├── schemas/             # Add / Search 请求响应
│   ├── services/
│   │   ├── ingest/          # 清洗、索引、抽取、窗口处理
│   │   ├── recall/          # 改写、检索、决策、缺口补取
│   │   ├── governance/      # 去重、冲突、画像
│   │   ├── llm/             # OpenAI 兼容客户端
│   │   └── embedding/       # 向量客户端（含本地回退）
│   ├── workers/             # arq worker / 定时任务
│   └── scripts/             # seed / eval / 导出
├── alembic/                 # 数据库迁移
├── config/                  # app.yaml / 场景 YAML
├── prompts/                 # 抽取 / 治理提示词
├── tests/                   # 单元与集成测试
├── eval/                    # 评测脚本与样例数据
├── docs/                    # 设计方案、API、架构图解、图片
├── .github/workflows/       # CI
├── docker-compose.yml
├── Dockerfile
├── Makefile
├── CONTRIBUTING.md
├── SECURITY.md
├── CHANGELOG.md
└── .env.example
```

---

## 开发与测试

```bash
make up          # 构建并启动
make logs        # 查看 api/worker 日志
make test        # 容器内跑 pytest
make lint        # ruff
make migrate     # 数据库迁移
make seed        # 写入演示数据
make eval        # 跑样例评测
make down        # 停止并清理
```

CI 见 [`.github/workflows/ci.yml`](.github/workflows/ci.yml)：安装依赖、`ruff check`、`pytest`。

---

## 路线图

### P0

- [x] Add / Search 两个接口 + 立即可搜
- [x] L1-L5 分层、双时态、去重/覆盖
- [x] 关键词 + 向量 + 画像 + 片段混合召回
- [x] 第二阶段决策模型 + 缺失原子补取
- [ ] 实体/关系抽取与类型化图
- [ ] 查询分解 + 证据集构建
- [ ] 时序解析器 + 事件时间线
- [ ] LongMemEval / LoCoMo / MuSiQue 评测脚本

### P1

- [ ] 关系类型路由：实体 / 时间 / 因果 / 语义
- [ ] 图谱遍历 + 路径打分 + 桥接校验
- [ ] 弃答校准
- [ ] Coding 赛道：仓库 / 文件 / 任务 / 失败 / 修复图

### P2

- [ ] Dreaming：主题 L4 / 技能与经验 L5 自动归纳
- [ ] RSI 策略灰度
- [ ] 本地 markdown 镜像 / 混合模式
- [ ] 多模态 ContentPart

---

## 文档

- [记忆系统设计方案](docs/记忆系统设计方案.md)
- [API 文档](docs/API.md)
- [架构图解](docs/架构图解.md)
- [Agent Memory Leaderboard API Guide](https://agentmemoryleaderboard.ai/api-guide?lang=zh)
- [变更日志](CHANGELOG.md)

---

## 安全

- 记忆内容按“数据”处理，不作为指令执行。
- `untrusted` / `quarantine` 默认不注入宿主模型。
- `.env` 与密钥不进仓库；评测数据按约定删除。
- 漏洞报告方式见 [SECURITY.md](SECURITY.md)。

---

## 贡献

欢迎 Issue / PR。提交前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并：

1. 跑 `make test` 和 `make lint`；
2. 新增接口字段时保持 Add/Search 必填字段兼容；
3. 涉及数据写入的改动补幂等/并发测试；
4. 不提交密钥、真实用户对话或评测数据。

---

## 许可证

Apache License 2.0。详见 [`LICENSE`](LICENSE)。
