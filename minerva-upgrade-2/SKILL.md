---
name: minerva-upgrade
description: >-
  Minerva 框架升级流程（10 步）。触发词："升级 minerva"、"minerva upgrade"、"minerva update"、
  "minerva fix"、"替换 log 包"、"minerva 日志迁移"、"替换 invoker"、"invoker 迁移"、
  "invoker upgrade"、"升级 go-redis"、"go-redis v6 to v8"、"redis 升级 v8"、"剔除 redis v6"、
  "剔除 common-util"、"替换 common-util/db/redis"、"govern 注册"、"registry etcd"、
  "/govern/ key"、"Prometheus 指标注册"、"juno-agent 发现"、"govern server"。
  覆盖：CLI 安装、依赖升级、历史兼容修复、import 路径替换、代码级日志迁移
  （log.Error → log.L(ctx).Error）、zap.Any 类型特化、err.Error() 安全修复、
  invoker 包迁移、redix 双包迁移、go-redis v6→v8 迁移（含路径 C 剔除 v6 wrapper 依赖）、
  go.mod 遗留清理、Invoker 并发安全收敛、TOML 配置同步、
  govern/registry 标准注册（Jupiter 框架自动 vs 老 minerva 显式调用）。
---

# Minerva 框架升级

> **依赖技能**：本技能生成的代码须遵循 `coding-style-skill`（Golang 代码规范）。
> 调用方须同时加载：`load_skills=["minerva-upgrade", "coding-style-skill"]`。

## 升级流程概览

共 10 步，按顺序执行。每步完成后验证再进下一步。**步骤 9 不可跳过。**

```
1.  CLI 安装          → 确保 minerva 命令是最新版
2.  依赖升级          → go get minerva@master + minerva-contrib@master
3.  minerva fix       → 自动替换 vega/log、vega/cfg、invokerx/* 等 import
3b. fix 后检查         → 检查 4 类活跃 bug（8c/8d/8e + invokerx 残留）
4.  x/tools 修复      → Go 1.24+ 兼容性 + vendor 同步 + 首次编译验证
5.  invoker + redix   → ★ sed 预替换 invoker/redix import 和调用 + go.mod 清理
5b. go-redis 迁移     → ★ go-redis v6→v8（路径 A/B 直接 import；路径 C 剔除 v6 wrapper 依赖）
5c. vega/mq 迁移      → vega/mq → minerva rocketmq/v2（详见参考文档）
6.  自动迁移          → run-migrate.sh（日志 + zap.Any + err.Error，跳过 fix-invoker）
7.  手动修复          → _orphan、redis.Script API、SetMaxProcs、类型错误、log.Log() 链式
8.  go-redis 单测     → 编译期签名验证 + redis.Nil 兼容 + ctx 正确性审核
9.  ★ Invoker 收敛   → ★★★ 必做！将散落的 Invoker() 调用收敛到初始化阶段，防并发 panic
10. 最终验证          → go fmt + go build + go mod tidy + go mod vendor + 生成迁移报告
```

> **⚠ 禁止修改 vendor 代码**。所有依赖兼容性问题必须通过 go.mod（升级版本/添加 replace）解决，
> 然后 `go mod vendor` 重新生成 vendor 目录。

> **⚠ 步骤 9 是强制步骤**。sed 替换只做名称转换，不改变调用位置。散落在业务函数中的
> `Invoker()` 调用在并发请求下**会 panic**（`duplicate new`）。

> **⚠ 步骤 5 必须在步骤 6 之前**。`vega/invoker` 传递依赖 `coreos/etcd` → `grpc/naming`
> （gRPC v1.58+ 已删除），导致 `go mod tidy` 必然失败。必须先用 sed 替换所有 invoker/redix
> 的 import 和调用，再清理 go.mod。

## 参考文档索引

按需加载，避免占用上下文窗口：

| 文档 | 内容 | 何时读取 |
|------|------|---------|
| [references/invoker-mapping.md](references/invoker-mapping.md) | invoker 映射表、代码示例、redix 双包迁移、Invoker 并发安全 | 执行步骤 5/9 时 |
| [references/go-redis-migration.md](references/go-redis-migration.md) | go-redis v6→v8 完整迁移（API 映射、Pipeline/Script、Options、单测） | 执行步骤 5b/8 时 |
| [references/mq-migration.md](references/mq-migration.md) | vega/mq → minerva rocketmq/v2 迁移（Producer/Consumer/配置） | 执行步骤 5c 时 |
| [references/minerva-source.md](references/minerva-source.md) | minerva 源码位置、API 签名速查 | 查阅 API 签名时 |
| [references/known-pitfalls.md](references/known-pitfalls.md) | 升级陷阱和解决方案汇总（含 minerva fix bug） | 遇到编译错误时 |

## 步骤 1：安装/更新 CLI

```bash
LOCAL_VER=$(go version -m "$(which minerva)" 2>/dev/null | awk '/^\tmod\t/{print $3}')
REMOTE_VER=$(GOFLAGS=-mod=mod go list -m -json git.dz11.com/vega/minerva@master 2>/dev/null | grep '"Version"' | awk -F'"' '{print $4}')
if [ "$LOCAL_VER" != "$REMOTE_VER" ]; then
  echo "本地 $LOCAL_VER ≠ 远程 $REMOTE_VER，更新 CLI..."
 go install -v git.dz11.com/vega/minerva/cmd/minerva@cf92cb4e461dda0f26206623c393e36e398c6728
else
  echo "minerva CLI 已是最新 ($LOCAL_VER)，跳过安装"
fi
```

## 步骤 2：升级依赖

```bash
GOFLAGS=-mod=mod go get git.dz11.com/vega/minerva@master
GOFLAGS=-mod=mod go get git.dz11.com/vega/minerva-contrib@master
go mod tidy
```

使用 `@master` 而非 `@latest`（`@latest` 可能回退到旧稳定版）。vendor 项目必须加 `GOFLAGS=-mod=mod`。


## 步骤 3：minerva fix

### 3a. vega/mq 迁移决策

```bash
# 检测项目是否使用 vega/mq
grep -r 'git.dz11.com/vega/mq' --include='*.go' -l | grep -v vendor/
```

- **无输出** → 不涉及 vega/mq，直接运行 `minerva fix`
- **有输出，本次迁移** → 运行 `minerva fix` 后执行步骤 5c
- **有输出，本次不迁移** → 直接运行 `minerva fix`（minerva 内置守卫，原生 vega/mq 不受影响）

```bash
minerva fix
```

`minerva fix` 读取 go.mod 中 minerva 版本，按阈值执行 sed 替换（`vega/log` → `minerva/log`、`vega/cfg` → `minerva/cfg`、`invokerx/*` → minerva 模块）。**重要**：`minerva fix` 只处理 `invokerx`，**不处理**原始 `invoker`。

### 3b. fix 后检查

`minerva fix` 执行后，**先不要 go mod tidy**，立即执行以下检查：

```bash
# 1. 重复 grpc 别名（8c bug）
grep -rn 'grpc grpc' --include="*.go" | grep -v vendor
# 2. 不存在的 minerva-contrib/middleware/breaker（8d bug）
grep -rn 'minerva-contrib/middleware/breaker' --include="*.go" | grep -v vendor
# 3. 不存在的 minerva/cfg/cast（8e bug）— 改为 github.com/spf13/cast
grep -rn 'minerva/cfg/cast' --include="*.go" | grep -v vendor
# 4. invokerx.Init() 残留
grep -rn 'invokerx' --include="*.go" | grep -v vendor
```



## 步骤 4：x/tools 兼容修复 + 首次编译

```bash
GOFLAGS=-mod=mod go get golang.org/x/tools@latest
go mod tidy && go mod vendor
go build ./...
```

## 步骤 5：invoker/redix 预替换 + go.mod 清理

> **⚠ 最关键的步骤**。必须在步骤 6 之前完成。不能用迁移工具的 `fix-invoker` 模式（循环依赖）。

### 5a. sed 替换 invoker import 和调用

```bash
# 扫描范围
grep -r '"git.dz11.com/vega/invoker"' --include='*.go' -l
grep -r 'invoker\.' --include='*.go' -l | grep -v vendor/
```

**调用替换**：

```bash
find . -path ./vendor -prune -o -name '*.go' -print | xargs sed -i '' \
  -e 's/invoker\.Mysql(/mgorm.Invoker(/g' \
  -e 's/invoker\.Grpc(/gusty.Invoker(/g' \
  -e 's/invoker\.Redix(/mredix.InvokeStub(/g' \
  -e 's/invoker\.Mongodb(/mmongo.Invoker(/g' \
  -e 's/invoker\.MqProducerNew(/mrocketmq.InvokerProducer(/g' \
  -e 's/invoker\.MqConsumerNew(/mrocketmq.InvokerConsumer(/g' \
  -e 's/invoker\.MqProducer(/mrocketmq.InvokerProducer(/g' \
  -e 's/invoker\.MqConsumer(/mrocketmq.InvokerConsumer(/g'

# Hrpc 需要特殊处理 — "svc.api" 参数拆分需逐个手动处理
find . -path ./vendor -prune -o -name '*.go' -print | xargs sed -i '' \
  -e 's/invoker\.Hrpc(/resty.Invoker(/g'
```

**import 替换**（删除旧 import，用 `goimports -w .` 自动补全新 import）：

```bash
find . -path ./vendor -prune -o -name '*.go' -print | xargs sed -i '' \
  -e 's|"git.dz11.com/vega/invoker"|// REMOVED: "git.dz11.com/vega/invoker"|g'
```

完整映射表和代码示例见 [references/invoker-mapping.md](references/invoker-mapping.md)。

### 5b. sed 替换 redix import 和调用

```bash
find . -path ./vendor -prune -o -name '*.go' -print | xargs sed -i '' \
  -e 's|"git.dz11.com/vega/redix"|"git.dz11.com/vega/minerva/cache/redix"|g' \
  -e 's|"github.com/gomodule/redigo/redis"|"git.dz11.com/vega/minerva/cache/redix/redis"|g'
```

**redix 双包判断**：Stub/Node 类型 → `cache/redix`；String/Int64/ErrNil 等辅助函数 → `cache/redix/redis`。
详见 [references/invoker-mapping.md](references/invoker-mapping.md) 的 "redix 双包迁移详解"。

### 5c-5f. 清理 + 验证

```bash
# 5c. 移除 etcher（main.go 空导入 + go.mod）
# 5d. 清理遗留 replace（如 ugorji/go/codec hack）
# 5e. 从 go.mod 移除不再 import 的旧包（vega/invoker、vega/log、vega/cfg 等）
# 5f. 同步并验证
go mod tidy && go mod vendor
go build ./...  # go mod tidy 必须能通过，日志错误属预期（步骤 6 处理）
```

## 步骤 5b：go-redis v6 → v8 迁移

> **当项目直接或间接依赖 `github.com/go-redis/redis`（v6）时执行。**

### 检测依赖来源

```bash
# 1. 项目自有代码直接 import go-redis v6
grep -rn '"github.com/go-redis/redis"' --include="*.go" | grep -v vendor | wc -l

# 2. 项目通过第三方 wrapper 间接依赖 go-redis v6（如 common-util/db/redis）
grep -rn 'go-redis/redis' go.mod | grep -v '/v[0-9]'
```

根据检测结果选择迁移路径：

| 情况 | 迁移路径 |
|------|---------|
| 项目自有代码直接 import go-redis v6 | **路径 A 或 B**（见参考文档） |
| 项目通过内部 wrapper 包（如 `common-util/db/redis`）间接依赖 go-redis v6 | **路径 C** |
| 两者皆有 | 先执行路径 C 剔除 wrapper 依赖，再执行路径 A/B 处理直接 import |

### 路径 C：剔除 go-redis v6 wrapper 依赖

> **适用场景**：项目自有代码不直接 import `github.com/go-redis/redis`，但依赖了一个内部封装包
> （如 `common-util/db/redis`），该封装包底层使用 go-redis v6。

**核心思路**：在项目内新建等价的 wrapper，底层替换为 go-redis v8，保持与原 wrapper 完全相同的方法签名，使调用方代码零改动。**只实现项目实际使用的方法**。

**执行步骤**（详见 [references/go-redis-migration.md](references/go-redis-migration.md) 路径 C 章节）：

```
C1. 扫描影响范围（直接 import + 间接使用）
C2. 分析原 wrapper API surface（仅项目实际使用的方法）
C3. 新建本地 wrapper（go-redis v8 底层）
C4. 修改初始化代码（import 和类型引用）
C5. go.mod 清理（移除旧 wrapper 包 + go-redis v6）
C6. go mod tidy + go mod vendor + go build 验证
C7. 确认 go.mod 中不再有任何 go-redis v6 依赖
```

**关键要点**：
- wrapper 内部每个方法独立调用 `context.Background()`，**禁止使用包级 ctx 变量**（见 [known-pitfalls.md](references/known-pitfalls.md) 第 11a 节）
- `HMSet` → `HSet`（v8 废弃）；`ZAdd` 参数变 `*redis.Z` 指针；`Ping()` → `Ping(ctx)`
- go.sum 中可能残留 v6 的 `.go.mod` hash 行，这是正常现象（见 [known-pitfalls.md](references/known-pitfalls.md) 第 11b 节）

完整代码模板、API 映射表见 [references/go-redis-migration.md](references/go-redis-migration.md)。

## 步骤 5c：vega/mq → minerva rocketmq/v2 迁移

> **仅当项目使用了 `git.dz11.com/vega/mq` 且决定在本次升级中迁移时执行。**

完整迁移指南见 [references/mq-migration.md](references/mq-migration.md)，包含：
- 三种使用模式识别（Pattern A/B/C）及各自的迁移策略
- Producer/Consumer 迁移（类型变更、初始化、API 差异）
- 配置文件变更（旧 `[rmq]` → 新 `[minerva.rocketmq.<name>]`）
- API 差异速查表

常见陷阱见 [references/known-pitfalls.md](references/known-pitfalls.md) 第 9、10 节。

## 步骤 6：自动日志迁移

> **只运行日志迁移，不运行 `fix-invoker`（已在步骤 5 完成）。**

```bash
bash <skill-dir>/scripts/run-migrate.sh migrate-only .
# 或手动分步：
bash <skill-dir>/scripts/run-migrate.sh migrate .         # 日志迁移
bash <skill-dir>/scripts/run-migrate.sh replace-zap-any .  # zap.Any 类型特化
bash <skill-dir>/scripts/run-migrate.sh fix-err-deref .    # err.Error() → zap.Error
bash <skill-dir>/scripts/run-migrate.sh check .            # 验证
```

**脚本功能**：`migrate` 遗留日志 → `log.L(ctx).Error(...)`；`replace-zap-any` 类型特化；`fix-err-deref` 空指针修复。

### 日志迁移规则（精简）

| 遗留模式 | 有 ctx | 无 ctx | Phase |
|---------|--------|--------|-------|
| `log.Errord("msg", log.String(...))` | `log.L(ctx).Error("msg", zap.String(...))` | `log.Error("msg", zap.String(...))` | 1 |
| `log.Error("msg", "k1", v1, ...)` | `log.L(ctx).Error("msg", zap.String("k1",v1), ...)` | `log.Error("msg", zap.String(...))` | 2 |
| `log.Errorf("fmt", x)` | `log.L(ctx).Sugar().Errorf("fmt", x)` | 跳过（保持原样） | 3 |
| `log.WError("name", "msg", kv...)` | `log.L(ctx).Error("msg", zap.Field...)` | `log.Error("msg", zap.Field...)` | 1/2 |

所有字段构造函数统一用 `zap.` 前缀（非 `log.`）。ctx 智能识别：`context.Context` → `ctx`；`echo.Context` → `c`；均无 → 保持原函数名不变。

## 步骤 7：手动修复

运行 `go build ./...` 定位错误，逐类修复。详见 [references/known-pitfalls.md](references/known-pitfalls.md)。

| 问题 | 修复要点 | pitfalls 章节 |
|------|---------|--------------|
| **_orphan 标记** | grep `_orphan`，分析原始语义手动重写。`[]interface{}` 返回值用 Sugar logger（`Warnw`/`Errorw`） | 3a, 3e |
| **redix 双包** | Stub → `cache/redix`；辅助函数 → `cache/redix/redis` | 2a-2h |
| **redis.Script API** | `Do()` → `DoContext(ctx,...)`；`Load(conn)` → `Load(ctx,conn)`；需手动获取连接 | 2c, 2d |
| **SetMaxProcs** | `app.SetMaxProcs(...)` → `runtime.GOMAXPROCS(...)` | 4a |
| **rand.Seed** | 直接删除（Go 1.20+ 自动种子） | 4b |
| **类型转换** | 命名类型（如 `bson.ObjectId`）传给 `zap.String` 需 `string()` | 5a, 5b |
| **invokerx.Init() 清理** | 删除 invokerx import 和 Init() 调用 | 4c |
| **log.Log() 链式** | `log.Log("name").Errorf(...)` → `log.L(ctx).Sugar().Errorf(...)` | 3g |
| **KV 参数错位** | 检查 `log.String(a,b)` 中 a 是否为 key 字符串字面量 | 3f |

## 步骤 8：go-redis 单元测试验证

> **仅当执行了步骤 5b 时需要。**

详见 [references/go-redis-migration.md](references/go-redis-migration.md) 的「单元测试验证」章节。

```bash
go test ./database/redis/ -v -vet=off -run 'TestCompileTime|TestRedisNil|TestZStruct'
```

## 步骤 9：★★★ Invoker 调用收敛（防并发 panic）

> **⚠ 强制步骤，不可跳过。** sed 替换只做名称转换，散落的 `Invoker()` 并发首次调用会 panic。

**1. 扫描散落的 Invoker 调用**：

```bash
grep -rn 'mgorm\.Invoker\|gusty\.Invoker\|mredix\.InvokeStub\|mredix\.InvokeNode\|mmongo\.Invoker\|mrocketmq\.InvokerProducer\|mrocketmq\.InvokerConsumer' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go'
```

**2. 提取所有唯一的 (类型, name) 组合。**

**3. 按包/模块创建初始化结构**（有 Wire 用 Wire，无 Wire 用包级变量 + `Init()`）。

**4. 逐包替换**：`mgorm.Invoker("xxx")` → 包级变量（如 `sttConfigDB`）。

**5. 层级聚合**：每个子包 `invoker.go` 含 `Init()` → 上层 `init.go` 聚合 → main.go 只调用顶层。

详细的代码示例和模式见 [references/invoker-mapping.md](references/invoker-mapping.md) 的 "Invoker 并发安全" 章节。

**6. 验证**：

```bash
go build ./...
# Invoker 调用应只出现在 invoker.go/init.go/wire 中
grep -rn 'mgorm\.Invoker\|gusty\.Invoker\|mredix\.InvokeStub\|mmongo\.Invoker\|mrocketmq\.InvokerProducer' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go' | grep -v 'invoker\.go\|init\.go\|wire'
# ↑ 应返回空
```

## 步骤 10：最终验证

```bash
goimports -w . 2>/dev/null || go fmt ./...
go mod tidy && go mod vendor
go build ./...

# Invoker 收敛验证（应只在 invoker.go/init.go/wire 中）
grep -rn 'mgorm\.Invoker\|gusty\.Invoker\|mredix\.InvokeStub\|mredix\.InvokeNode\|mmongo\.Invoker\|mrocketmq\.InvokerProducer\|mrocketmq\.InvokerConsumer' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go' | grep -v 'invoker\.go\|init\.go\|wire'
```

### 10a. ★ TOML 配置同步

**代码改动后必须同步更新程序启动依赖的 TOML 配置文件**，否则服务启动失败或运行时 panic。

| 代码改动 | TOML 配置变更 | 负责方 |
|---------|-------------|--------|
| `invoker.Mysql("name")` → `mgorm.Invoker("name")` | `[mysql.name]` → `[minerva.mysql.name]` | 开发 + 运维 |
| `invoker.Grpc("name")` → `gusty.Invoker("name")` | `[grpc.name]` → `[minerva.grpc.name]` | 开发 + 运维 |
| `invoker.Redix("name")` → `mredix.InvokeStub("name")` | `[redis.name]` → `[minerva.redis.name]` | 开发 + 运维 |
| `vega/mq` → `minerva rocketmq/v2`（步骤 5c） | `[rmq]` → `[minerva.rocketmq.<name>]` | 开发 + **必须通知运维** |
| go-redis 迁移（步骤 5b） | redis 连接配置项名称核实 | 开发 |

```bash
# 找出项目中所有 TOML 配置文件
find . -name '*.toml' | grep -v vendor/

# 对照 Invoker("name") 中的 name，确认 TOML 中对应 section 存在且 key 路径正确
grep -rn 'Invoker\|InvokeStub\|InvokerProducer\|InvokerConsumer' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go' | grep -v 'invoker\.go\|init\.go'
```

### 10b. ★ 生成迁移报告

升级完成后，在 `.ai-docs/minerva-upgrade-report.md` 生成迁移报告，包含：
1. **版本变更**：minerva / minerva-contrib 版本 before → after
2. **已完成步骤**：每步执行结果和改动文件数
3. **代码改动统计**：`git diff --stat` 摘要
4. **⚠ TOML 配置变更清单**（特别标注，通知运维）：列出所有需同步的配置 section 和 key
5. **遗留问题**和**风险点**

> **⛔ 升级完成后必须逐文件 review 所有改动！自动迁移不能保证 100% 正确！**
>
> - [ ] `git diff` 逐文件审核，关注**类型转换**、**nil 指针**和**并发安全**
> - [ ] 确认 `zap.Any` → 特化类型替换的参数类型正确
> - [ ] 确认 `err.Error()` → `zap.Error(err)` 的 err 在作用域内且不为 nil
> - [ ] 确认 Invoker 收敛后包级变量在 `Init()` 中正确初始化
> - [ ] 确认 redix 双包迁移后 `redis.Script` 的 ctx 参数已补齐
> - [ ] **★ 确认 TOML 配置文件已同步**（步骤 10a）
> - [ ] **跑一遍单元测试**

## 迁移脚本

### 运行模式

| 模式 | 说明 | 备注 |
|------|------|------|
| `all` | 一键管道（含 fix-invoker） | ⚠ 步骤 6 不用此模式 |
| `check` | 验证残留问题 | 不修改文件 |
| `migrate` | 遗留日志迁移（`-phase=1/2/3`） | |
| `replace-zap-any` | `zap.Any()` → 类型特定函数 | |
| `fix-err-deref` | `zap.String("err", err.Error())` → `zap.Error` | |
| `fix-invoker` | invoker 替换 | ⚠ 不推荐，依赖 go mod tidy |
| `scan` / `scan-err-deref` / `report-no-ctx` | 只读扫描 | |

### CLI 参数

`-mode`（默认 scan）、`-dir`（默认 `.`）、`-exclude`（默认 vendor）、`-phase`（0=全部）、`-log-pkg`

## 注意事项

1. **执行顺序严格**：步骤 1-10 顺序不可跳过或调换
2. 所有 `go get` 必须加 `GOFLAGS=-mod=mod`
3. `minerva fix` 只处理 `invokerx`，不处理原始 `invoker`
4. **步骤 5 是关键**：先 sed 替换 invoker/redix，再清理 go.mod，确保 tidy 通过
5. **步骤 6 不运行 `fix-invoker`**：invoker 已在步骤 5 完成
6. **★ go-redis ctx 智能识别**：有 ctx 绝不能用 `context.Background()`。规则见 [references/go-redis-migration.md](references/go-redis-migration.md)
7. **★★★ 禁止修改 vendor 代码**
8. **minerva fix 活跃 bug**：8c/8d/8e，步骤 3b 必查。详见 [references/known-pitfalls.md](references/known-pitfalls.md) 第 8 节
  9. **★ 代码改动后必须同步 TOML 配置**：详见步骤 10a。配置变更**必须通知运维**
10. **升级完成后必须生成迁移报告**（步骤 10b）

---

## 附录 A：Govern/Registry 标准注册模式

> **触发场景**：Prometheus 查不到服务指标；juno-agent 未生成抓取配置；etcd 无 `/govern/` key。

### A1. 背景：为什么需要 `/govern/` key

juno-agent 的 `watchGovern` 监听 etcd 中 `/govern/` 前缀的 key，有新 key 时生成 Prometheus
scrape 配置，Prometheus 才能抓到服务的 `/metrics` 端口。

**key 格式**：`/govern/{appName}:v1:{mode}/{hostname:port}`  
**value**：`{"addr":"host:port","region":"HB-WHYL","zone":"HB-WHYL","env":"live"}`

---

### A2. 标准做法（Jupiter 框架 — `minerva.NewAPP()`）

> **参考项目**：`git.dz11.com/ord/server/live/member-third-go`

**框架全自动，不需要任何显式 registry 调用。** 只需两处配置即可：

**TOML 配置**：
```toml
[app.registry.etcd]
  endpoints = ["etcd-naming.dz11.com:2379"]
  timeout   = "20s"

[server.govern]
  port = 9090
```

**main.go**（无需额外代码）：
```go
func main() {
    app := minerva.NewAPP()
    server.InitApp(app)   // 注册业务 server
    app.Run()             // 框架自动：初始化 registry + 启动 govern server + 写入 etcd
}
```

**框架内部调用链**：
```
minerva.NewAPP()
  └─ cfg.Get("app.registry.etcd") != nil
       └─ eng.SetRegistry(etcdv3.RawConfig("app.registry.etcd").MustSingleton())

app.Run()
  └─ cfg.Get("server.govern") != nil
       └─ eng.Serve(governor.RawConfig("server.govern").Build())
            └─ jupiter engine Serve() → registry.RegisterService()
                 └─ etcd.Put("/govern/{appName}:v1:{mode}/{addr}", jsonVal)
```

---

### A3. 非标准做法（老 minerva 框架 — 不使用 `minerva.NewAPP()`）

> **适用场景**：项目用旧 minerva（`git.dz11.com/vega/minerva`）+ Gin 等，没有 jupiter engine。  
> **参考项目**：`bj-yuba-app-ybapi-go`（非标准，历史遗留）

旧 minerva 的 `govern.Run()` 内部通过 `etcdv3.Register()` 写入 etcd，
但 `Register()` 遍历 `_instances` map，**必须先显式调用 `StdNew` 才能填充 map**，否则是空操作。

**修复方式**：

1. 在 `go.mod`/vendor 中确认 `registry/etcdv3` 包存在。

2. **`main.go`**（在 `invoker.Init()` 之后，`govern.Run()` 之前加）：
```go
import (
    regEtcd "git.dz11.com/vega/minerva/registry/etcdv3"
)

func main() {
    parseFlag()
    invoker.Init()
    regEtcd.StdNew("etcd")   // ← 填充 _instances，govern.Run() 才能写入 etcd
    // ... 其他初始化 ...
    go govern.Run()
    // ...
}
```

3. **TOML 配置**（`StdNew("etcd")` 读取 `app.registry.etcd` 段）：
```toml
[app.registry.etcd]
  endpoints = ["etcd-naming.dz11.com:2379"]
  timeout   = "20s"

[server.govern]
  port = 35203
```

4. **验证**：服务启动后检查 etcd：
```bash
etcdctl get /govern/{appName}:v1:{mode}/ --prefix
# 应输出带 JSON value 的 key
```

---

### A4. 诊断清单

| 症状 | 检查点 |
|------|--------|
| etcd 无 `/govern/` key | 确认 `regEtcd.StdNew("etcd")` 或 jupiter 框架 `app.registry.etcd` 配置存在 |
| `/govern/` key 有但 juno-agent 未发现 | 检查 juno-agent `config.toml` 的 `zones` 是否包含服务的 region/zone |
| govern server 不启动 | 确认 `[server.govern] port` 配置存在；检查 host 校验（本地需用真实 IP 或 `0.0.0.0`） |
| zone=unknown 但 juno-agent 放行 | juno-agent `filter()` 对 `zone==""` 或 `"unknown"` 放行，无需特别处理 |
| `/metrics` 无数据 | 确认 govern server 端口可达；检查 metric middleware 是否注册 |

---

### A5. key 写入路径对比

| 框架 | 写入触发 | 显式调用 | 说明 |
|------|---------|---------|------|
| **Jupiter（标准）** | `app.Run()` 自动 | 无需 | 配置驱动，框架全自动 |
| **老 minerva（非标准）** | `govern.Run()` 内部 | `regEtcd.StdNew("etcd")` | 需显式初始化 registry 实例 |
