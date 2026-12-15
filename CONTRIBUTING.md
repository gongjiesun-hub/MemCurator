# Contributing

感谢参与 MemCurator。提交前请阅读下面几条。

## 开发流程

1. Fork 仓库，从 `main` 建分支：`feat/xxx`、`fix/xxx`、`docs/xxx`。
2. 本地启动：

```bash
cp .env.example .env
docker compose up -d --build
```

3. 修改代码并补测试。
4. 提交前运行：

```bash
make lint
make test
```

5. 发起 PR，描述改动、影响范围、测试结果。

## 代码约定

- Python 3.11+，类型标注尽量完整。
- 使用 `ruff`，行宽 100。
- 新增接口字段必须保持 Add/Search 必填字段兼容。
- 写入路径必须考虑幂等、并发、失败重试。
- 不在日志中输出完整用户对话、密钥或评测数据。

## 数据与安全

- 不要提交 `.env`、真实 API Key、用户隐私数据、评测集原始数据。
- 记忆内容写入前必须经过清洗；不要把 system/tool/thinking 内容写入记忆。
- 涉及删除的改动必须考虑 L1 → L2/L3/L5/画像的血缘级联。

## Issue

请说明：复现步骤、期望结果、实际结果、相关日志（脱敏）、运行环境。
