# dy-gorm-gen-tool

> 使用 `gorm.io/gen/tools/gentool` 从数据库表自动生成 GORM Gen 的 `model` 与 `query` 代码。

## 简介

`dy-gorm-gen-tool` 用于指导 AI 或开发者以可复现的方式执行代码生成，减少手写 DAO/Model 的重复劳动，并确保生成结果可编译、可追溯、可回归。

适用于：

- 新表接入时快速初始化 `model/query`。
- 表结构变更后按需增量更新。
- 团队统一生成参数（nullable/type tag/index tag 等）。

## 目录结构

```text
dy-gorm-gen-tool/
├── SKILL.md                # 技能定义与操作流程
└── README.md               # 当前说明文档
```

## 核心能力

- 支持多数据库：`mysql`、`postgres`、`sqlite`、`sqlserver`。
- 支持全量/按表生成（`--tables`）。
- 支持只生成模型（`--onlyModel`）。
- 支持统一字段策略：`fieldNullable`、`fieldWithIndexTag`、`fieldWithTypeTag`、`fieldSignable`。
- 支持命令行参数和配置文件两种模式。

## 依赖

- Go 环境（建议已开启 Go Modules）。
- `gentool`：

```bash
go install gorm.io/gen/tools/gentool@latest
```

## 使用方式

### 1. 查看参数

```bash
gentool -h
```

### 2. 命令行方式执行

```bash
gentool \
  -db "mysql" \
  -dsn "user:pwd@tcp(localhost:3306)/database?charset=utf8mb4&parseTime=True&loc=Local" \
  -tables "orders,users" \
  -outPath "./dao/query" \
  -outFile "gen.go" \
  -withUnitTest=false \
  -fieldNullable \
  -fieldWithIndexTag \
  -fieldWithTypeTag
```

### 3. 配置文件方式执行（推荐）

创建 `gen.tool`：

```yaml
version: "0.1"
database:
  dsn: "user:pwd@tcp(localhost:3306)/database?charset=utf8mb4&parseTime=True&loc=Local"
  db: "mysql"
  tables: "orders,users"
  outPath: "./dao/query"
  outFile: "gen.go"
  withUnitTest: false
  modelPkgName: "model"
  fieldNullable: true
  fieldWithIndexTag: true
  fieldWithTypeTag: true
  fieldSignable: true
```

执行：

```bash
gentool -c "./gen.tool"
```

## 建议流程

1. 先用最小参数试跑，验证 DSN 与权限。
2. 再补齐生成参数，执行正式生成。
3. 执行 `go build ./...` 做基础编译校验。
4. 检查差异仅包含目标表与预期文件。
5. 提交时附生成命令或配置文件路径，保证可复现。

## 常见问题

- 连接失败：检查账号权限、网络、库名、时区参数。
- 生成为空：核对 `tables` 拼写和连接库是否正确。
- 字段类型不符合预期：调整 `fieldNullable`、`fieldSignable`、`fieldWithTypeTag`。
- 输出路径错误：检查 `outPath` 是否符合项目约定。

## 参考

- GORM Gen Tool 文档：<https://gorm.io/zh_CN/gen/gen_tool.html>
- GORM 数据库连接文档：<https://gorm.io/docs/connecting_to_the_database.html>
