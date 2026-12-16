# Changelog

## 0.1.0

- Add / Search 两个接口，契约对齐 Agent Memory Leaderboard。
- L1-L5 记忆分层：证据、记忆（含画像）、片段摘要、主题状态、技能与经验。
- 双时态、去重合并、覆盖失效、画像渲染、艾宾浩斯衰减。
- 关键词 + 向量 + 画像 + 片段多路召回，排名融合与预算打包；跨层按 L1 来源与内容相似度去重，重复时优先保留 L1 证据。
- 第二阶段 JEV 前置证据判定 + LLM 多跳规划（单次最多 2 次决策请求，RRF Top 50 后重排取 Top 15、LLM 单条综合查询补查 1 次、二跳取 Top 5 合并（最多 20 条）、完整内容不截断）。
- Docker Compose 一键启动：API、worker、PostgreSQL/pgvector、Redis。
- 单元测试、Ruff、CI、Apache-2.0 License。
