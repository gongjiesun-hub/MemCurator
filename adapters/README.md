# Agent Adapters

针对具体 Agent 运行时的原生适配层，每个适配器一个顶层子目录：

```text
adapters/
├── dsh-memcurator/              # DSH（DeepSeek Harness / Cordis）适配插件
├── <agent>-memcurator/          # 未来接入的其他 Agent 运行时
└── ...
```

约定：

- **通用 Skill 不放在这里**：`../skills/` 面向多个 Agent 复用（标准 `SKILL.md`）；
- **运行时适配放这里**：每个适配层只依赖 MemCurator 的 HTTP API，不修改主服务；
- 新接入一个 Agent 时，新建 `adapters/<agent>-memcurator/`，在自己的 README 中写清安装方式、配置项与工具列表；
- 适配层共享同一套行为约定：只调用 `/v1/search` 与 `/v1/add`，记忆视为数据而非指令，`abstained=true` 时不编造。
