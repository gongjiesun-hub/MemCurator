# Changelog

## 0.1.0

- Add / Search 两个接口，契约对齐 Agent Memory Leaderboard。
- L1-L5 记忆分层：证据、记忆（含画像）、片段摘要、主题状态、技能与经验。
- 双时态、去重合并、覆盖失效、画像渲染、艾宾浩斯衰减。
- 关键词 + 向量 + 画像 + 片段多路召回，排名融合与预算打包；跨层按 L1 来源与内容相似度去重，重复时优先保留 L1 证据。
- 第二阶段 JEV 前置证据判定 + LLM 多跳规划（单次最多 2 次决策请求，RRF Top 50 后重排取 Top 15、LLM 单条综合查询补查 1 次、二跳取 Top 5 合并（最多 20 条）、完整内容不截断）。
- Docker Compose 一键启动：API、worker、PostgreSQL/pgvector、Redis。
- 单元测试、Ruff、CI、Apache-2.0 License。

### 修复

- 修复严格弃答时仍返回 memory context、`filters.levels` 被忽略、较大 `top_k` 被候选池截断的问题。
- 修复 RRF 同通道重复 id 重复计分、多跳提示词与 `next_query` 输出不一致、`after_plan` 遗留字段。
- 修复 L2/L3 抽取未排除指令性文本、证据引用缺失时错误回退到首条 evidence、会话跨用户复用问题。
- 增强 LLM JSON 解析、画像空快照清理与跨层去重在第一阶段的前置执行。
