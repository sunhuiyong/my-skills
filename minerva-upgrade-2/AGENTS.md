# AGENTS.md

## 项目概览

这是一个 **AI 代理技能（Skill）**，用于自动化 Minerva 框架升级流程（10 步），核心包含：
1. 类型感知的日志迁移工具（`scripts/logmigrate/main.go`）
2. invoker 包到 minerva 内置模块的迁移指南（`SKILL.md` 中的 invoker 章节）
3. 已知陷阱清单（`references/known-pitfalls.md`）——升级过程中常见的编译/运行时问题及解决方案

项目不是独立应用——`main.go` 设计为临时复制到目标项目中运行，迁移完成后删除。

## 依赖技能

**必须同时加载 `coding-style-skill`**。迁移过程中新增或重构的代码（包级变量/Init 函数、Wire ProviderSet、错误处理等）须遵循 `coding-style-skill/references/golang-style.md` 中的规范。

调用方式：`delegate_task(load_skills=["minerva-upgrade", "coding-style-skill"], ...)`

## 目录结构

```
SKILL.md                           # 技能定义：元数据、触发词、完整 9 步升级流程
scripts/
  run-migrate.sh                   # ★ 入口脚本：自动处理 vendor 下的复制/依赖/运行/清理
  logmigrate/main.go               # ~2400 行 Go AST 迁移工具（核心代码）
references/
  invoker-mapping.md               # invoker → minerva 映射表、redix 双包迁移详解、配置路径
  minerva-source.md                # minerva 源码位置、API 签名速查（含 cache/redix 双层结构）
  known-pitfalls.md                # ★ 已知陷阱（go.mod/redix/日志/API/类型/环境/invoker）
```

## 关键架构决策

- **10 步升级流程**：SKILL.md 定义了完整的 10 步流程——步骤 1-4 为自动化（CLI 安装、依赖升级、minerva fix、x/tools 修复），**步骤 5 是关键**：先用 sed 替换 invoker/redix 的代码引用再清理 go.mod（因 `vega/invoker` 的传递依赖导致 `go mod tidy` 必然失败），步骤 5b 为 go-redis v6→v8 迁移（路径 A/B/C），步骤 5c 为 vega/mq 迁移，步骤 6 为日志迁移（不含 fix-invoker），步骤 7 为手动修复（_orphan/redis.Script/SetMaxProcs/log.Log()链式/类型转换），步骤 8 为 go-redis 单测验证，**步骤 9 为 Invoker 收敛**（将散落的 Invoker() 调用收敛到初始化阶段 + 层级聚合初始化保持 main.go 简洁），**步骤 10 为最终验证**（含 TOML 配置同步和迁移报告生成）。
- **vega/mq 预检前置**：步骤 3a 在 `minerva fix` 之前检测项目是否使用 `vega/mq`，并做出「是否本次迁移」的决策。**此问题已在 PR `fix/replaceInvokerx-split-mq-rules` 修复**——新版 `cmd_fix.go` 将原 `replaceInvokerx` 拆分为 `replaceInvokerxImports`（invokerx 规则，无条件执行）和 `replaceMQV2Migration`（mq 规则，通过 `usesInvokerxRocketmqIn(dir)` 守卫），无 `invokerx/rocketmq` import 时自动跳过 mq 规则，原生 vega/mq 项目不再被误伤。步骤 3c 保留用于旧版 minerva 的向后兼容恢复。**修改 SKILL.md 步骤 3 时不可删除 3a 的迁移决策环节——该决策与 bug 无关，用于确认是否在本次升级中执行步骤 5c。**
- **invoker 迁移策略变更**：迁移工具的 `fix-invoker` 模式因依赖 `go/packages` 类型分析（需要 `go mod tidy` 成功），而 `vega/invoker` → `coreos/etcd` → `grpc/naming` 传递依赖会导致 tidy 失败，形成不可解的循环依赖。因此 invoker 迁移改为步骤 5 中使用 sed 批量替换。
- **类型感知**：使用 `golang.org/x/tools/go/packages` + `go/types` 做完整类型推断，而非纯 AST 正则替换。这是为了准确判断 `zap.Any` 参数的实际类型并特化为 `zap.String`/`zap.Int` 等。
- **三阶段迁移（Phase 1/2/3）**：按参数复杂度递进——P1 处理纯 zap.Field 调用，P2 处理裸 KV 对和混合参数，P3 处理 `fmt.Sprintf`/字符串拼接。分阶段设计允许按需执行和增量验证。
- **ctx 智能识别**：自动检测函数参数中的 `context.Context`（含 `echo.Context`、`gin.Context` 等内嵌类型），有 ctx 时使用 `log.L(ctx).Error(...)` 形式，无 ctx 时保持原始函数名不变（如 `log.Error(...)`），不添加 d 后缀、不带 `L()` 包装、不引入 `context.TODO()`。Phase 3（fmt/拼接类）在无 ctx 时直接跳过——因为 `log.Sugar()` 包级函数不存在，只有 `log.L(ctx).Sugar()` 才可用。
- **redix 双包模式**：旧 `vega/redix` 单包拆分为 `cache/redix`（Stub/Node 类型）+ `cache/redix/redis`（String/Int64/ErrNil 等辅助函数）。`redis.Script` 的 `Load`/`Do` 方法签名变更为需要 ctx 参数。**连接管理**：`DoContext` 等高层方法内部自动获取连接并归还，无需手动管理；只有 Script 等需要同一连接的场景才需手动获取。`Stub` 没有公开的 `GetConn`，需通过 `stub.MasterNode().GetConn(ctx)`（返回 Conn，无 error）或 `ExecOnMasterContext` 回调模式。详见 `references/invoker-mapping.md`。
- **go.mod 清理**：升级前必须移除遗留的 `replace` 指令（如 `ugorji/go/codec` hack）和废弃依赖（如 `vega/etcher`），否则 `go mod tidy` 会失败。详见 `references/known-pitfalls.md`。
- **TOML 配置同步**：代码中 invoker → minerva 模块迁移后，对应 TOML 配置 section 路径也需同步更新（如 `[mysql.name]` → `[minerva.mysql.name]`）。步骤 10a 强制检查。vega/mq 迁移的配置变更必须通知运维。
- **Invoker 并发安全**：minerva 的 `Invoker()` 函数（mgorm/gusty/redix 等）首次调用并发不安全——多个 goroutine 同时首次调用同一个 name 会触发 `duplicate new` panic。这是设计意图，不是 bug。所有 `Invoker()` 调用必须收敛到初始化阶段：项目有 Wire 时优先用 Wire 注入，否则用包级变量 + `Init()` 封装。收敛后通过上层聚合 `init.go`（service/init.go、model/init.go）保持 main.go 简洁——main.go 只调用顶层聚合函数，不直接调用子包 `Init()`。sed 替换只做名称转换，保留了原来散落的调用位置，迁移后必须检查并重构。详见 `references/invoker-mapping.md` 和 `references/known-pitfalls.md`。

## invoker 包迁移映射

`git.dz11.com/vega/invoker` 是旧的全局服务定位器（`init()` 读 toml + 全局 map），需迁移到 minerva 按需初始化模式。**不使用**迁移工具的 `-mode=fix-invoker`（因传递依赖问题导致 go mod tidy 失败），改用 sed 在步骤 5 中批量替换。

| invoker API | minerva 替代 | 新包路径 | import 别名 | 迁移方式 |
|---|---|---|---|---|
| `invoker.Mysql("name")` | `mgorm.Invoker("name")` | `git.dz11.com/vega/minerva/store/gorm` | `mgorm` | sed |
| `invoker.Grpc("name")` | `gusty.Invoker("name")` | `git.dz11.com/vega/minerva/client/gusty` | `gusty` | sed |
| `invoker.Redix("name")` | `mredix.InvokeStub("name")` | `git.dz11.com/vega/minerva/cache/redix` | `mredix` | sed |
| `invoker.Mongodb("name")` | `mmongo.Invoker("name")` | `git.dz11.com/vega/minerva/store/mongo` | `mmongo` | sed |
| `invoker.MqProducer("n")` | `mrocketmq.InvokerProducer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqConsumer("n")` | `mrocketmq.InvokerConsumer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqProducerNew("n")` | `mrocketmq.InvokerProducer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqConsumerNew("n")` | `mrocketmq.InvokerConsumer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.Hrpc("svc.api")` | `resty.Invoker("svc").R()` | `git.dz11.com/vega/minerva/client/resty` | `resty` | 部分sed+手动 |
| `invoker.Logger("name")` | `log.L(ctx)` | `git.dz11.com/vega/minerva/log` | `log` | ✗ 手动 |
| `invoker.Crpc()` | 无直接等价物 | — | — | ✗ 手动评估 |

**关键区分**：存在两个不同的包——`invoker`（全局 init 模式）和 `invokerx`（子包模式）。`minerva fix` 只自动处理 `invokerx`，原始 `invoker` 需要在步骤 5 中使用 sed 手动替换。Hrpc 迁移变化最大——旧版 `"svc.api"` 合并传参，sed 可替换函数名但需手动拆分参数和补 API 路径。`Crpc` 无 minerva 等价物，需手动评估。

## minerva fix 行为（源码：`cmd/minerva/internal/cmd/cmd_fix.go`）

`minerva fix` 读取 go.mod 中的 minerva 版本，按阈值执行 sed 替换：
- **>= v1.9.5**：dyrpc import 替换
- **>= v1.9.6-rc3**：`vega/log` → `minerva/log`、`vega/cfg` → `minerva/cfg`
- **>= v1.11.0**：jupiter import 更新 + `invokerx/*` → minerva 模块
- **最后**：`go get wsd/proto && go mod tidy -v`（注意：只 tidy 不 vendor）

修改 SKILL.md 的快速流程时，必须考虑 `minerva fix` 已执行的操作避免重复。

## 修改 main.go 时的关键约定

1. **所有注释和用户输出必须使用中文**（见现有代码风格）
2. 遗留 API 分类表在 `legacyFieldFuncs`/`legacyKVFuncs`/`legacyFmtFuncs`/`legacyWKVFuncs`/`legacyWFmtFuncs` 五个 map 中维护——新增遗留 API 支持时需同时更新对应 map 和 `classifyLegacyCall` 函数
3. `minervaLogFieldFuncs` 白名单历史保留但不再生效——`needZapQualifier` 始终返回 true（除非当前包是 zap），所有字段构造函数统一使用 `zap.` 前缀而非 `log.` 前缀
4. `writeBackFile` 会自动调用 `removeDuplicateImports` 清理重复 import，不需要在调用方手动处理
5. 新增迁移模式时需同步更新：`main()` 的 switch、`-mode` flag 的帮助文本、`runAll` 管道、`runCheck` 验证项
6. invoker 迁移规则在 `invokerRules` map 中维护——新增 invoker 函数迁移时需添加对应 `invokerCallRule` 条目

## 修改 SKILL.md 时的约定

- YAML frontmatter 仅允许 `name` 和 `description` 两个字段（禁止添加 `dependencies` 等自定义字段）
- YAML frontmatter 中的 `description` 字段包含触发词列表，是代理自动匹配的关键
- "快速流程" bash 代码块是用户执行的主入口，10 步顺序不可随意调整
- 迁移规则表（遗留模式 → 迁移结果）必须与 `main.go` 中的实际行为保持同步
- invoker 映射表必须与 minerva 源码中各包的 `Invoker()` 函数签名保持一致

## 修改 references/ 时的约定

- `invoker-mapping.md`：新增 invoker 迁移规则时，必须同步更新映射表和 redix 双包迁移章节
- `minerva-source.md`：记录的 API 签名必须与 minerva 源码一致；"不存在的方法"警告不可删除
- `known-pitfalls.md`：新增陷阱时遵循现有格式（症状 → 原因 → 解决方案），按类别归档

## 构建与测试

```bash
# ★ 推荐：使用 run-migrate.sh 自动处理 vendor 环境
bash scripts/run-migrate.sh all .       # 一键迁移
bash scripts/run-migrate.sh check .     # 验证

# 手动方式（需自行处理 vendor）
mkdir -p cmd/logmigrate
cp scripts/logmigrate/main.go cmd/logmigrate/
GOFLAGS=-mod=mod go get golang.org/x/tools/go/packages
go mod tidy && go mod vendor            # ← vendor 项目必需
go run ./cmd/logmigrate -mode=all
go run ./cmd/logmigrate -mode=check     # 退出码 1 表示仍有问题
rm -rf cmd/logmigrate
```

**vendor 约束**：使用 minerva 框架的项目均有 vendor 目录。`go get` 必须加 `GOFLAGS=-mod=mod`，之后 `go mod vendor` 同步，否则 `go run`/`go build` 找不到新依赖。`loadPackages` 自动检测 vendor 目录并设置 `GOFLAGS=-mod=vendor` 给内部 `go list`。

无单元测试；验证通过 `-mode=check` 的 6 项检查完成（遗留调用、zap.Any 可特化、err.Error() 模式、空指针风险、log.Log() 链式调用、invoker 残留）。
