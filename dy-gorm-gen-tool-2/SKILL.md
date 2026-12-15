---
name: dy-gorm-gen-tool
description: '使用 gorm.io/gen/tools/gentool 从数据库表生成 GORM Gen 模型与查询代码。适用于初始化 DAO、按表增量生成、调整生成参数（nullable/index/type tag/signable）、排查生成失败与回归校验。关键词: gentool, gorm gen, dao, model, query, dsn, tables, outPath.'
argument-hint: '[目标库与表范围，例如: orders,users]'
user-invocable: true
---

# GORM Gen Tool 代码生成

## 技能目标

将数据库结构稳定地生成为可编译、可提交的 GORM Gen 代码，并在生成后完成最小回归检查。

## 何时使用

- 新接入一个数据库表，需要快速得到 model/query 代码。
- 表结构变更后，需要同步更新生成代码。
- 需要统一生成参数（如 `fieldNullable`、`fieldWithTypeTag`）。
- 需要仅生成 model（不生成 query）用于过渡改造。

## 输入信息

- 数据库类型：`mysql` / `postgres` / `sqlite` / `sqlserver`。
- DSN：可连接目标库的完整 DSN。
- 表范围：全量或指定表（`--tables="a,b"`）。
- 输出目录：默认 `./dao/query`，可改为项目约定目录。
- 代码策略：是否生成单测、是否只生成模型、是否开启 unsigned 识别等。

## 标准流程

1. 安装工具。
2. 明确生成方式：命令行参数或配置文件（推荐配置文件，便于复现）。
3. 先用最小参数试跑一轮，确认数据库连接和权限。
4. 按需补齐参数并执行正式生成。
5. 对生成结果做编译和差异检查。
6. 记录本次参数与命令，确保团队可复现。

## 详细步骤

### 1. 安装 gentool

```bash
go install gorm.io/gen/tools/gentool@latest
```

### 2. 查看可用参数

```bash
gentool -h
```

常用参数：

- `-c`：配置文件路径。
- `-db`：数据库类型，默认 `mysql`。
- `-dsn`：数据库连接串。
- `-tables`：指定表，空表示全部表。
- `-outPath`：输出目录，默认 `./dao/query`。
- `-outFile`：查询文件名，默认 `gen.go`。
- `-modelPkgName`：模型包名。
- `-withUnitTest`：是否生成单元测试。
- `-onlyModel`：仅生成模型。
- `-fieldNullable`：可空字段生成指针。
- `-fieldWithIndexTag`：生成 gorm index tag。
- `-fieldWithTypeTag`：生成 gorm type tag。
- `-fieldSignable`：识别整型 unsigned 并调整类型。

### 3. 选择执行模式

- 一次性生成：直接命令行传参。
- 团队协作/CI：使用 `-c` 配置文件，命令行仅覆盖少量变更。

注意：命令行参数优先级高于配置文件。

### 4. 执行生成

#### 方式 A：命令行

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

#### 方式 B：配置文件

先创建配置文件（示例 `./gen.tool`）：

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

### 5. 分支决策

- 只需要结构体：加 `-onlyModel`。
- 只更新部分表：用 `-tables="a,b"`，避免无关变更。
- 需要更精准类型：开启 `-fieldSignable`。
- 想减少指针字段：关闭 `-fieldNullable`。
- 需要保留 schema 信息：开启 `-fieldWithTypeTag`。

### 6. 完成检查

- 生成目录存在且包含预期文件。
- 代码可通过编译（例如 `go build ./...`）。
- 仅包含预期表的变更（检查 git diff）。
- 如启用 `withUnitTest`，测试文件生成且可执行。

## 常见问题排查

- DSN 连接失败：检查账号权限、网络、库名与时区参数。
- 生成为空：核对 `tables` 是否拼写错误或连接到错误库。
- 类型不符合预期：调整 `fieldNullable`、`fieldSignable`、`fieldWithTypeTag`。
- 输出位置不对：确认 `outPath` 与项目目录约定。

## 输出约定

- 优先小步提交：按表或按模块分批生成。
- 提交说明中附上生成命令或配置文件路径。
- 若团队使用固定参数，将配置文件纳入仓库版本管理。

## 参考

- 官方文档：<https://gorm.io/zh_CN/gen/gen_tool.html>
- 数据库连接说明：<https://gorm.io/docs/connecting_to_the_database.html>
