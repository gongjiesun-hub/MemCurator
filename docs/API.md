# API

对外只有两个业务接口：

- `POST /v1/add`
- `POST /v1/search`

鉴权：`Authorization: Bearer <MEMCURATOR_API_KEY>`。

## Add

请求：

```json
{
  "request_id": "req_001",
  "messages": [
    {"role": "user", "content": "我家在青山镇，以后咖啡只喝美式。", "timestamp": 1704067200000}
  ],
  "user_id": "u_1001",
  "session_id": "s_001",
  "scenario": "chat",
  "add_options": {"flush": true}
}
```

响应：

```json
{
  "success": true,
  "request_id": "req_001",
  "user_id": "u_1001",
  "session_id": "s_001"
}
```

`success=true` 表示消息已持久化且原始证据已建立索引，可立即被 Search 检索。L2/L3 抽取异步执行。

## Search

请求：

```json
{
  "query": "我家在哪个城市？",
  "options": ["A. 青山镇", "B. 临安市"],
  "user_id": "u_1001",
  "top_k": 100,
  "recall_options": {"mode": "auto", "multi_hop": "auto", "budget_tokens": 1200}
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

- `data` 按检索排名返回，可为空数组。
- `content` 非空；`score` 越高越相关；`created_at` 为来源/持久化时间。
- `meta` 是扩展字段，包含查询分析、缺失原子、预算与调用链信息；`trace.jev`、`trace.planner` 记录第二阶段判定结果，`trace.candidates` / `trace.deduped` 记录去重前后候选数。

## 错误

| 状态码 | 场景 |
|---|---|
| 400 | 参数错误 |
| 401 | API Key 错误 |
| 409 | 同一 `request_id` 携带了不同内容 |
| 422 | 清洗后无有效消息或时间参数非法 |
| 429 | 队列/用户/租户配额限制 |
| 503 | 数据库/依赖不可用 |

## 评测模式

`request_id` 或 `user_id` 以 `eval:` 开头时视为评测数据：不训练、不分析、不共享，按约定在运行结束后删除。
