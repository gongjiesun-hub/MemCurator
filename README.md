# MemCurator

> 一个专注分层存储、双时态、可治理的 AI Agent 长期记忆组件。

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-compose-2496ED?logo=docker&logoColor=white)
![License](https://img.shields.io/badge/License-Apache%202.0-green)

---

## 简介

MemCurator 定位为企业级 AI Agent 长期记忆组件。它将对话中的事实、偏好、事件与任务沉淀为 L1–L5 分层记忆，并在 L1 证据、L2 记忆（含用户画像）与 L3 片段摘要上进行混合检索；双时态机制分别保存事件发生时间与系统记录时间，用于历史状态查询、事实覆盖失效和过期校验。面向跨实体、属性与时间线的多跳关系任务，通过 JEV 前置判定与 LLM 定向补查完成两阶段召回。后台持续完成去重、冲突消解、主题归纳、技能经验沉淀与遗忘归档，并提供 Docker Compose 一键部署、可配置模型接入和场景化扩展机制，服务长期协作型 Agent、私有化部署与二次开发。

---

## 目录

- [简介](#简介)
- [项目特色](#项目特色)
- [核心特性](#核心特性)
- [架构](#架构)
- [写入与召回流程](#写入与召回流程)
- [快速开始](#快速开始)
- [配置](#配置)
- [API](#api)
- [集成](#集成)
- [项目结构](#项目结构)
- [开发与测试](#开发与测试)
- [路线图](#路线图)
- [文档](#文档)
- [安全](#安全)
- [贡献](#贡献)
- [许可证](#许可证)

---

## 项目特色

### 1. 时序记忆：还原“当时”，而不只是记住“现在”

传统记忆组件通常只用写入时间表示记忆，用户改主意后直接覆盖旧值，相对时间（如“昨天”“下周三”）过一段时间也会失真，过期计划还可能在召回时与当前状态冲突。

MemCurator 的处理：

- **双时态建模**：将事件发生/有效时间与系统记录/失效时间分开保存，支持历史状态查询、覆盖失效和过期校验；
- **时间归一化**：入库时将消息时间戳及相对时间表达解析为绝对区间，后续派生记忆沿用底层时间范围；
- **覆盖失效链**：更新事实时不直接删除旧记忆，而是标记失效并保留覆盖关系，保证历史可追溯；
- **过期与陈旧治理**：陈旧的计划、失效的事实不会继续作为当前有效记忆参与召回。

### 2. 多跳关系记忆：证据驱动，按需补查

传统方案处理关联关系通常需要预先抽取实体、设计关系 schema、构建并维护知识图谱，工程链路长、扩展慢；单轮召回又容易漏掉中间事实，盲目多轮检索则会增加延迟和跑偏风险。

MemCurator 的处理：

- **分层记忆 + 混合检索**：在证据、记忆（含用户画像）和片段摘要上做多路召回与重排，不需要强制预建完整知识图谱；
- **JEV 前置判定**：先快速判断已有证据是否足以回答问题，充分时直接收口，避免不必要的生成式调用；
- **单查询定向补查**：证据不足时，由 LLM 输出一条综合查询，将锚点实体与缺失的关系、属性、时间等信息合并检索，只补查一次；
- **校验与限量合并**：补查结果经过锚点校验、去重和限量后与第一阶段结果合并，单次召回决策模型请求不超过两次，超时或模型不可用时自动降级为单跳。

### 3. 证据化、可治理的长期记忆

- **分层组织**：L1 证据、L2 记忆（含用户画像）、L3 片段摘要、L4 主题状态、L5 技能与经验；
- **证据约束**：记忆条目关联原文证据，降低模型凭空摘要与记忆漂移；
- **跨层去重**：L2 / L3 通过 L1 来源引用与内容相似度识别同源重复，重复时优先保留 L1 原始证据，避免多层重复注入；
- **生命周期治理**：去重合并、覆盖失效、画像渲染、反馈应用、衰减与归档；
- **安全与隔离**：来源与信任分级、租户隔离、审计及删除级联。

---

## 核心特性

- **分层记忆**：L1 证据、L2 记忆（含用户画像）、L3 片段摘要、L4 主题状态、L5 技能与经验。
- **双时态**：事件时间、系统记录时间、有效区间分开；支持历史查询、覆盖失效与过期检查。
- **治理闭环**：去重、覆盖失效、画像渲染、反馈应用、艾宾浩斯衰减/归档，以及按开关启用的 L4/L5 周期归纳。
- **混合检索**：关键词（PostgreSQL FTS）+ 向量（pgvector）+ 画像 + 片段 + 关系图，排名融合后重排。
- **两阶段召回**：第一阶段多路混合召回并重排；第二阶段先由 JEV 模型判定证据是否充分，不足时由 LLM 生成单条综合查询定向补查，控制补查规模、决策请求次数与延迟。
- **本地优先**：`docker compose up -d` 一键起 API、worker、PostgreSQL、Redis；模型配置全部进 `.env`。
- **安全可控**：多租户 Key 映射、来源/信任分级、指令性文本隔离、审计日志、删除级联与日配额控制。

---

## 架构

![整体架构](docs/images/architecture.png)

服务由 API、Worker、PostgreSQL + pgvector、Redis 组成；LLM / Embedding 通过 OpenAI 兼容协议接入。

---

## 写入与召回流程

### 写入

![写入流程](docs/images/write-flow.png)

原始证据同步落库并建立索引，写入完成后即可检索；L2 / L3 抽取、去重与治理在后台异步完成。

### 召回

![召回流程](docs/images/recall-flow.png)

第一阶段以关键词与向量并行召回 L1 / L2 / L3（L1/L2 每路 40 条、L3 每路 15 条），RRF 融合取 Top 50，重排后取 Top 15；JEV 判定证据不足时，由 LLM 输出 1 条综合查询并只补查一次，取候选池 Top 10 再经 RRF 取 Top 5，与第一阶段 15 条合并（最多 20 条）。

### 夜间巩固（Dreaming）

![夜间巩固](docs/images/dreaming-flow.png)

Dreaming 读取 L2 / L3 与已有 L4，周期性归纳 L4 主题状态和 L5 技能与经验。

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
| `MEMCURATOR_API_KEY` | `change_me` | 默认对外 API Key |
| `MEMCURATOR_API_KEYS` | 空 | 多租户 Key 映射：`key1:tenant1,key2:tenant2` 或 JSON |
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
| `MULTI_HOP_RERANK_POOL` | `50` | RRF 后进入重排的候选数 |
| `MULTI_HOP_SEED_TOPK` | `15` | 重排后送入决策模型的候选数 |
| `MULTI_HOP_HOP2_SEARCH_LIMIT` | `10` | 第二阶段单次查询在 L1 / L2 各自的检索条数 |
| `MULTI_HOP_HOP2_POOL` | `10` | 第二阶段 RRF 后进入筛选的候选池大小 |
| `MULTI_HOP_RESULT_TOPK` | `5` | 第二阶段最终保留的补充候选数 |
| `JEV_PROVIDER` | `llm` | 第二阶段前置证据判定模型（当前支持 `llm`） |
| `JEV_BASE_URL` / `JEV_API_KEY` / `JEV_MODEL` | 空 | 独立 JEV 端点与模型；留空复用 LLM 配置 |
| `JEV_THRESHOLD` | `0.55` | JEV 判定充分的置信度阈值 |
| `JEV_TIMEOUT_MS` | `800` | JEV 单次判定超时 |
| `RECALL_DEFAULT_BUDGET` | `1200` | 单次返回 token 预算 |
| `RECALL_DEDUP_SIMILARITY` | `0.85` | 跨层同源去重的内容相似度阈值 |
| `QUOTA_USER_DAILY_TOKENS` | `50000` | 每用户日 token 配额 |
| `QUOTA_TENANT_DAILY_TOKENS` | `500000` | 每租户日 token 配额 |
| `QUEUE_MAX_DEPTH` | `1000` | 队列最大积压 |
| `DECAY_ARCHIVE_MIN_DAYS` | `90` | 未使用记忆归档天数 |

---

## API

对外提供两个稳定接口：

- `POST /v1/add`：写入清洗后的对话，原始证据立即可检索。
- `POST /v1/search`：按问题召回记忆，返回排序后的 `data`。

完整契约见 [`docs/API.md`](docs/API.md)。

---

## 集成

- **通用 Agent Skill**：[`skills/memcurator-memory/`](skills/memcurator-memory/SKILL.md)
  - 面向任意支持 `SKILL.md` 的 Agent 运行时，提供召回/写入约定、curl 示例和无依赖 Python 辅助脚本。
- **DSH 适配层**：[`adapters/dsh-memcurator/`](adapters/dsh-memcurator/README.md)
  - DSH / DeepSeek Harness 宿主插件，提供 `memcurator_search`、`memcurator_add`、`memcurator_status` 三个工具。
  - 安装：`dsh plugin --profile desktop add link:$(pwd)/adapters/dsh-memcurator`

更多说明见 [`adapters/README.md`](adapters/README.md)。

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
├── scripts/                 # 架构图生成脚本
├── docs/                    # 设计方案、API、架构图解
├── skills/                  # 通用 Agent Skill（多运行时复用）
├── adapters/                # 运行时适配层（DSH 等）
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
