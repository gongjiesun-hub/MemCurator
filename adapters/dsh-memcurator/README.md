# dsh-memcurator

MemCurator 的 [DSH / DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 适配层（Cordis 宿主插件，无额外 npm 依赖）。

插件把 MemCurator 的两个业务接口封装为 DSH Agent 工具，并通过系统提示段向 Agent 说明使用时机：

| 工具 | MemCurator 接口 | 说明 |
|---|---|---|
| `memcurator_search` | `POST /v1/search` | 召回长期记忆，支持 `multi_hop`、预算与弃答策略 |
| `memcurator_add` | `POST /v1/add` | 写入 user/assistant 有效对话，支持幂等 `request_id` 与抽取 `flush` |
| `memcurator_status` | `GET /readyz`、`GET /healthz` | 检查服务可达性与就绪状态 |

## 安装

确认 DSH 实际使用的 profile（桌面 GUI 使用 `desktop`）：

```bash
dsh plugin --profile desktop add link:$(pwd)
# 或从仓库任意位置：
dsh plugin --profile desktop add link:/path/to/MemCurator/adapters/dsh-memcurator
```

安装后重启 DSH。插件行由 `cordis.patch.yml` 注入，id 为 `dsh-memcurator`。

## 配置

插件不需要额外 npm 依赖；配置通过 DSH 插件配置段或环境变量提供，每次请求实时解析：

| 配置键 | 环境变量 | 默认值 | 说明 |
|---|---|---|---|
| `baseUrl` | `MEMCURATOR_BASE_URL` | `http://127.0.0.1:8000` | MemCurator 服务地址（无尾斜杠） |
| `apiKey` | `MEMCURATOR_API_KEY` | `change_me` | `Authorization: Bearer` 密钥，不要输出给用户 |
| `defaultUserId` | `MEMCURATOR_USER_ID` | `dsh-user` | 工具未传 `user_id` 时的默认归属 |
| `defaultSessionId` | `MEMCURATOR_SESSION_ID` | `dsh-session` | 追加记忆时默认会话 id |
| `scenario` | `MEMCURATOR_SCENARIO` | `chat` | 默认场景：`chat` / `work` / `coding` |
| `timeoutMs` | — | `15000` | HTTP 超时（毫秒） |
| `announceToAgent` | — | `true` | 是否向 Agent 写入系统提示段 |
| `enabled` | — | `true` | 总开关 |

也可以在 DSH 的 `cordis.patch.yml` 插件行里写 `config`，例如：

```yaml
- insert:
    - id: dsh-memcurator
      name: 'dsh-memcurator'
      config:
        baseUrl: http://127.0.0.1:8000
        defaultUserId: u_1001
        scenario: chat
```

## 测试

```bash
node --test test/*.test.mjs
```

## 与通用 Skill 的关系

`skills/memcurator-memory/` 是不依赖 DSH 的通用参考 Skill（直接 HTTP/curl/Python 脚本）；
本插件是其 DSH 原生工具化版本，两者调用同一套 MemCurator 接口与使用约定。
