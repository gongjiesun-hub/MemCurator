# MemCurator

> 为 AI Agent 提供长期、可治理、可检索的记忆能力。

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Apache%202.0-green)

---

## 简介

MemCurator 是一个面向 AI Agent 的长期记忆服务。它把对话中的事实、偏好、事件与任务沉淀为分层记忆，支持按时间、关系与用户画像检索，并在后台完成去重、冲突消解、主题归纳、技能经验沉淀与遗忘归档。项目提供 Docker Compose 一键启动、可配置的模型接入和场景化扩展机制，适合长期协作型 Agent、私有化部署与二次开发。

---

## 目录

- [简介](#简介)
- [核心特性](#核心特性)
- [架构](#架构)
- [写入与召回流程](#写入与召回流程)
- [快速开始](#快速开始)
- [配置](#配置)
- [API](#api)
- [项目结构](#项目结构)
- [开发与测试](#开发与测试)
- [路线图](#路线图)
- [文档](#文档)
- [安全](#安全)
- [贡献](#贡献)
- [许可证](#许可证)

---

## 核心特性

- **分层记忆**：L1 证据、L2 记忆（含用户画像）、L3 片段摘要、L4 主题状态、L5 技能与经验。
- **双时态**：事件时间、系统记录时间、有效区间分开；支持历史查询、覆盖失效与过期检查。
- **治理闭环**：去重、合并、冲突消解、覆盖链、画像渲染、艾宾浩斯衰减与归档。
- **混合检索**：关键词（PostgreSQL FTS）+ 向量（pgvector）+ 画像 + 片段 + 关系图，排名融合后重排。
- **两阶段召回**：第一阶段多路召回；第二阶段由证据决策模型判断是否缺信息，缺什么就定向补哪一跳。
- **本地优先**：`docker compose up -d` 一键起 API、worker、PostgreSQL、Redis；模型配置全部进 `.env`。
- **安全可控**：来源/信任分级、指令性文本检测、租户隔离、审计、删除级联与配额控制。

---

## 架构

```mermaid
flowchart TB
  U["用户 / 智能体"]

  subgraph API["接入层"]
    A["鉴权 · 幂等 · 清洗 · 限流"]
  end

  subgraph SVC["服务层"]
    W["写入服务<br/>证据落库 · 同步索引"]
    R["召回服务<br/>改写 · 多路召回 · 决策补取 · 重排"]
  end

  subgraph MEM["记忆库"]
    L1["L1 证据"]
    L2["L2 记忆（含画像）"]
    L3["L3 片段摘要"]
    L4["L4 主题状态"]
    L5["L5 技能与经验"]
  end

  subgraph ASYNC["后台处理"]
    Q["任务队列"]
    WK["Worker<br/>抽取 · 去重 · 冲突 · 归纳 · 衰减"]
    M["大模型 / 向量模型"]
  end

  U --> A
  A --> W
  A --> R
  W --> L1
  W --> Q
  R --> L1
  R --> L2
  R --> L3
  R --> L4
  R --> L5
  Q --> WK
  WK --> L2
  WK --> L3
  WK --> L4
  WK --> L5
  WK --> M
  R --> M

  classDef core fill:#EFF6FF,stroke:#2563EB,color:#0F172A
  classDef mem fill:#F5F3FF,stroke:#7C3AED,color:#0F172A
  classDef async fill:#FFF7ED,stroke:#EA580C,color:#0F172A
  class A,W,R core
  class L1,L2,L3,L4,L5 mem
  class Q,WK,M async
```

---

## 写入与召回流程

### 写入

```mermaid
flowchart TB
  A["写入请求"] --> B["鉴权 · 幂等 · 清洗"]
  B --> C["L1 证据落库"]
  C --> D["同步索引<br/>关键词 + 向量"]
  C --> E["创建抽取批次"]
  E --> F["后台 Worker"]
  F --> G["L2 记忆（含画像）"]
  F --> H["L3 片段摘要"]
  G --> I["去重 · 冲突 · 覆盖失效"]
  H --> I
  I --> J["记忆库"]

  classDef core fill:#EFF6FF,stroke:#2563EB,color:#0F172A
  classDef async fill:#FFF7ED,stroke:#EA580C,color:#0F172A
  class A,B,C,D,I,J core
  class E,F,G,H async
```

### 召回

```mermaid
flowchart TB
  Q["用户问题"] --> R["改写 · 时间归一化"]
  R --> S["第一阶段：多路召回<br/>关键词 · 向量 · 画像 · 片段 · 关系图"]
  S --> P["候选原子 / 片段"]
  P --> D{"证据是否足够？"}
  D -->|"足够"| F["融合 · 过滤 · 重排"]
  D -->|"不足"| M["决策模型<br/>缺哪些原子 · 下一跳查询"]
  M --> H["第二阶段：定向补取"]
  H --> V["关联校验"]
  V --> F
  F --> O["返回 Top-K 或弃答"]

  classDef core fill:#EFF6FF,stroke:#2563EB,color:#0F172A
  classDef decide fill:#FFF7ED,stroke:#EA580C,color:#0F172A
  classDef ok fill:#ECFDF5,stroke:#059669,color:#0F172A
  class Q,R,S,P core
  class D,M,H,V decide
  class F,O ok
```

### 夜间巩固（Dreaming）

```mermaid
flowchart TB
  T["定时 / 材料足够"] --> I["读取 L2 / L3 / L4"]
  I --> C["跨会话聚类"]
  C --> T4["主题归纳 → L4"]
  T4 --> E["技能与经验归纳 → L5"]
  E --> B["信念演化 · 跨域关联"]
  B --> V["复核"]
  V --> W["写回 L4 / L5"]

  classDef core fill:#EFF6FF,stroke:#2563EB,color:#0F172A
  classDef out fill:#ECFDF5,stroke:#059669,color:#0F172A
  class T,I,C,B,V core
  class T4,E,W out
```

---

## 快速开始

### 前置条件

- Docker 24+ 与 Docker Compose v2
- 本地可用端口：`8000`（API）、`5432`（PostgreSQL）、`6379`（Redis）

### 启动

```bash
cp .env.example .env
docker compose up -d --build
```

检查服务：

```bash
curl http://localhost:8000/healthz
curl http://localhost:8000/readyz
```

默认使用本地回退模式，不需要外部 API Key 即可跑通链路。要获得真实抽取、决策与多跳效果，请在 `.env` 配置 `LLM_PROVIDER=openai_compatible`、`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`，以及 `EMBEDDING_PROVIDER=openai_compatible` 和对应向量模型。

### 添加一条记忆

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

### 检索记忆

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

## API

对外提供两个稳定接口：

- `POST /v1/add`：写入清洗后的对话，原始证据立即可检索。
- `POST /v1/search`：按问题召回记忆，返回排序后的 `data`。

完整契约见 [`docs/API.md`](docs/API.md)。

---

## 项目结构

```text
memcurator/
├── app/
│   ├── api/                 # Add / Search
│   ├── core/                # 配置、日志、鉴权、时间解析
│   ├── db/                  # SQLAlchemy 模型
│   ├── schemas/             # 请求响应
│   ├── services/
│   │   ├── ingest/          # 清洗、索引、抽取、窗口处理
│   │   ├── recall/          # 改写、检索、决策、缺口补取
│   │   ├── governance/      # 去重、冲突、画像
│   │   ├── llm/             # OpenAI 兼容客户端
│   │   └── embedding/       # 向量客户端（含本地回退）
│   ├── workers/             # arq worker / 定时任务
│   └── scripts/             # seed / eval
├── alembic/                 # 数据库迁移
├── config/                  # app.yaml / 场景 YAML
├── prompts/                 # 抽取 / 治理提示词
├── tests/                   # 单元测试
├── eval/                    # 评测脚本与样例
├── docs/                    # 设计方案、API、架构图解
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

### P0（核心可用）

- [x] Add / Search 两个接口
- [x] L1-L5 分层、双时态、去重/覆盖
- [x] 关键词 + 向量 + 画像 + 片段混合召回
- [x] 第二阶段决策模型 + 缺失原子补取
- [ ] 实体/关系抽取与类型化图
- [ ] 查询分解 + 证据集构建
- [ ] 时序解析器 + 事件时间线
- [ ] LongMemEval / LoCoMo / MuSiQue 评测

### P1（增强）

- [ ] 关系类型路由：实体 / 时间 / 因果 / 语义
- [ ] 图谱遍历 + 路径打分 + 桥接校验
- [ ] 弃答校准
- [ ] Coding 场景：仓库 / 文件 / 任务 / 修复图

### P2（扩展）

- [ ] Dreaming：主题 L4 / 技能与经验 L5 自动归纳
- [ ] 策略灰度
- [ ] 本地 markdown 镜像 / 混合模式
- [ ] 多模态内容

---

## 文档

- [记忆系统设计方案](docs/记忆系统设计方案.md)
- [API 文档](docs/API.md)
- [架构图解](docs/架构图解.md)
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
