# 升级陷阱和解决方案

实际升级项目中遇到的问题汇总。遇到编译错误时按此文档排查。

## 目录

1. [go.mod 相关](#1-gomod-相关)
2. [redix 迁移相关](#2-redix-迁移相关)
3. [日志迁移相关](#3-日志迁移相关)
4. [API 变化相关](#4-api-变化相关)
5. [类型转换相关](#5-类型转换相关)
6. [编译环境相关](#6-编译环境相关)
7. [invoker 迁移相关](#7-invoker-迁移相关)
8. [minerva fix 已知 bug](#8-minerva-fix-已知-bug实战发现源码级根因分析)
9. [vega/mq → minerva rocketmq/v2 迁移相关](#9-vegamq--minerva-rocketmqv2-迁移相关)
10. [vega/mq → libs/rocketmq 迁移相关](#10-vegamq--libsrocketmq-迁移相关)
11. [go-redis 迁移相关](#11-go-redis-迁移相关)
12. [编译环境相关（补充）](#12-编译环境相关补充)

---

## 1. go.mod 相关

### 1a. 遗留 replace 指令导致 go mod tidy 失败

**现象**：`go mod tidy` 报错，无法解析依赖。

**原因**：旧项目可能有类似 `replace github.com/ugorji/go/codec => github.com/ugorji/go v1.1.1` 的 hack，这是旧版本依赖冲突的临时修复，新版不再需要。

**解决**：检查 go.mod 中所有 `replace` 指令，移除不再需要的。

### 1b. vega/invoker 传递依赖导致 go mod tidy 必然失败

**现象**：`go mod tidy` 报错 `cannot find module providing package google.golang.org/grpc/naming` 或类似的 etcd/grpc 依赖冲突。

**原因**：`vega/invoker` → `coreos/etcd` → `google.golang.org/grpc/naming`，而 gRPC v1.58+ 删除了 `naming` 包。只要 go.mod 中仍有 `vega/invoker`（且代码中仍 import），`go mod tidy` 就会尝试解析整个传递依赖链而失败。

**关键影响**：迁移工具的 `fix-invoker` 模式依赖 `go/packages` 类型分析，而类型分析需要 `go mod tidy` 成功。这形成了**不可解的循环依赖**——需要工具替换 invoker 才能 tidy，需要 tidy 才能运行工具。

**解决**：
1. **不要使用迁移工具的 `fix-invoker` 模式**
2. 在步骤 5 中使用 sed 批量替换 invoker 的 import 和函数调用
3. 替换完成后从 go.mod 移除 `vega/invoker`
4. 然后 `go mod tidy` 就能通过

**实战验证**：operate-go 项目升级中，ALL invoker 调用都是通过 sed 而非迁移工具完成的。

### 1c. etcher 包导致编译错误

**现象**：编译报找不到 etcher 包，或 import 冲突。

**原因**：旧项目 main.go 中可能有 `_ "git.dz11.com/vega/etcher"` 的空导入。新版 minerva 不再使用 etcher。

**解决**：
1. 从 main.go 中删除 etcher import
2. 从 go.mod 中移除 etcher 依赖
3. `go mod tidy && go mod vendor`

### 1d. vendor 项目 go get 报错

**现象**：`go get` 报 `cannot determine module path` 或拒绝修改。

**原因**：vendor 模式下 `go get` 默认拒绝修改依赖。

**解决**：所有 `go get` 命令前加 `GOFLAGS=-mod=mod`。

### 1e. go.mod 中遗留的不需要的直接依赖

**现象**：go.mod 中仍有旧包的 require，即使代码中已不再 import。

**检查清单**：
```
git.dz11.com/vega/invoker       → 已被 minerva 模块替代
git.dz11.com/vega/invokerx      → 已被 minerva fix 替代
git.dz11.com/vega/log            → 已被 minerva/log 替代
git.dz11.com/vega/cfg            → 已被 minerva/cfg 替代
git.dz11.com/vega/redix          → 已被 minerva/cache/redix 替代
git.dz11.com/dyrpc/gosdk         → 已被 minerva/client/dyrpc 替代
git.dz11.com/cpp/goprotocol      → 已被 wsd/proto/gen/go/cpp 替代
github.com/gomodule/redigo       → 已被 minerva/cache/redix/redis 替代
git.dz11.com/vega/etcher         → 新版不需要
```

**解决**：先确保代码中已不再 import 这些包，然后 `go mod tidy` 会自动清理。如果 tidy 不清理，手动从 go.mod 移除。

---

## 2. redix 迁移相关

### 2a. redix 辅助函数找不到

**现象**：`redix.String undefined`、`redix.ErrNil undefined` 等。

**原因**：旧版 `vega/redix` 把连接类型和辅助函数放在同一个包。新版 minerva 拆成两个包：
- `cache/redix` — 连接管理（Stub/Node）
- `cache/redix/redis` — 辅助函数（String/Int64/ErrNil 等）

**解决**：需要同时 import 两个包，辅助函数从 `redix.XXX` 改为 `redis.XXX`。

### 2b. gomodule/redigo/redis 需要替换

**现象**：编译报 `github.com/gomodule/redigo/redis` 包找不到。

**原因**：go.mod 中已移除 gomodule/redigo 依赖，但代码中仍在 import。

**解决**：将所有 `import "github.com/gomodule/redigo/redis"` 替换为 `import "git.dz11.com/vega/minerva/cache/redix/redis"`。API 完全兼容。

### 2c. redis.Script.Do() 不存在

**现象**：`script.Do undefined` 编译错误。

**原因**：minerva 的 `redis.Script` 移除了无 ctx 版本的 `Do()` 方法。

**解决**：`script.Do(conn, args...)` → `script.DoContext(ctx, conn, args...)`

### 2d. redis.Script.Load() 签名变化

**现象**：`too few arguments in call to script.Load`。

**原因**：`Load()` 新增了 ctx 参数。

**解决**：`script.Load(conn)` → `script.Load(ctx, conn)`

### 2e. redix 包重导出了 redis 辅助函数

**注意**：`cache/redix` 包实际上重导出了 `cache/redix/redis` 的大部分函数（String/Int64/ErrNil 等）。所以在某些场景下 `redix.String()` 也能工作。但**推荐**统一使用 `redis.String()` 以保持清晰。

### 2f. Stub 没有公开的 GetConn 方法

**现象**：`stub.GetConn undefined` 编译错误。

**原因**：`redix.Stub` 没有公开的 `GetConn` 方法。`GetConn` 是 `Node` 和 `Pool` 的方法。

**解决**：
- 需手动获取连接时：`stub.MasterNode().GetConn(ctx)` — 返回 `Conn`（无 error），用完必须 `defer conn.Close()`
- 推荐回调模式：`stub.ExecOnMasterContext(ctx, func(conn redis.Conn) error { ... })`

### 2g. DoContext 无需手动管理连接

**现象**：对所有 redix 调用都写了 `GetConn` + `defer conn.Close()`，代码冗余且容易出错。

**原因**：误以为所有操作都需要手动获取连接。实际上 `DoContext`/`DoOnMasterContext` 等高层方法**内部自动获取连接并归还**。

**解决**：只有需要在同一个连接上执行多次操作（如 `script.Load` + `script.DoContext`）时才需手动获取连接。普通命令直接 `stub.DoContext(ctx, "GET", key)` 即可。

### 2h. Node.GetConn 返回值无 error

**现象**：`conn, err := node.GetConn(ctx)` 编译错误——赋值数量不匹配。

**原因**：`Node.GetConn(ctx)` 只返回 `Conn`，没有 error 返回值。连接不可用时返回 `nil`。

**解决**：`conn := stub.MasterNode().GetConn(ctx)`，然后判空：`if conn == nil { return ... }`

---

## 3. 日志迁移相关

### 3a. _orphan 标记导致编译错误

**现象**：`zap.Any("_orphan", val)...` 编译失败，或 `_orphan` 相关的类型不匹配。

**原因**：日志迁移脚本处理奇数个 KV 对时，无法确定最后一个值的 key，用 `_orphan` 占位。

**解决**：
1. `grep -r "_orphan" app/` 找到所有位置
2. 查看 git diff 或原始代码，理解原始语义
3. 手动替换为正确的 `zap.Field` 构造

**常见模式**：
```go
// 错误1：spread 展开 — zap.Any 返回的是 zap.Field 不是 []zap.Field
zap.Any("_orphan", val)...    // ❌ 删除 ...，改为正确的 Field

// 错误2：参数错位 — key 和 value 位置互换
log.String(err, "key")         // ❌ 改为 zap.Error(err), log.String("key", val)
```

### 3b. zap.Error vs log.String("err", ...)

**现象**：`cannot use err (variable of type error) as string` 或类似类型错误。

**原因**：迁移脚本可能将 `"err", err` KV 对转为 `log.String("err", err)`，但 `err` 是 `error` 类型不是 `string`。

**解决**：使用 `zap.Error(err)` 而非 `log.String("err", err.Error())`。

### 3c. zap.Error 和 log.Error 命名冲突

**注意**：`zap.Error(err)` 是字段构造函数（key 固定为 "error"），`log.L(ctx).Error("msg")` 是日志方法。不要混淆。minerva/log 包**没有**重导出 `zap.Error`，所以必须 `import "go.uber.org/zap"` 才能用 `zap.Error(err)`。

### 3d. uint32/int32 等类型传给 log.String

**现象**：`cannot use val (variable of type uint32) as string`。

**原因**：迁移脚本将裸 KV 对的值默认当作 string 处理，但实际可能是 uint32 等数值类型。

**解决**：根据实际类型使用正确的构造函数：
```go
// ❌ log.String("port", port)    // port 是 uint32
// ✅ zap.Uint32("port", port)
```

### 3e. _orphan + []interface{} 返回值需要 Sugar logger

**现象**：`zap.Any("_orphan", someFunc()...)` 编译失败——尝试展开 `zap.Field` 为 `[]zap.Field`。

**原因**：当原始日志调用的末尾参数是一个返回 `[]interface{}` 的函数（如 `logdata.Data()`），
迁移脚本将其当作奇数 KV 对中的孤儿值，生成 `zap.Any("_orphan", logdata.Data())...`。
但 `zap.Any()` 返回的是单个 `zap.Field`，不是 `[]zap.Field`，所以 `...` 展开非法。

**原始代码模式**：
```go
// 旧代码：logdata.Data() 返回 []interface{}{"key1", val1, "key2", val2}
log.Warn("msg", logdata.Data()...)
```

**解决**：使用 Sugar logger，将 KV 对展开传给 Sugared 方法：
```go
// ✅ 正确：Sugar logger 的 Warnw 接受 []interface{} 参数
log.L(ctx).Sugar().Warnw("msg", logdata.Data()...)
```

**识别方法**：`grep -rn '_orphan' --include='*.go'`，如果 `_orphan` 的值是函数调用且该函数返回 `[]interface{}`，就是这个模式。

### 3f. KV 参数顺序被交换导致类型不匹配

**现象**：多种类型错误，如 `cannot use err (type error) as type string`、`cannot use port (type uint32) as type string` 等，出现在迁移脚本生成的 `log.String(...)` / `zap.String(...)` 调用中。

**原因**：迁移脚本在处理裸 KV 对时，有时将 `"key", value` 对的参数顺序搞反，生成
`log.String(value, "key")` 而非 `log.String("key", value)`。当 value 不是 string 类型时会报类型错误。

**常见触发条件**：
- 原始调用参数中混合了 zap.Field 和裸 KV 对
- 参数列表中有 error 类型变量
- 参数列表中有数值类型（uint32、int64 等）

**解决**：
1. 看编译错误定位到具体行
2. 检查 `log.String(a, b)` 中 a 是否真的是 key（字符串字面量），b 是否是 value
3. 如果顺序反了，交换参数
4. 如果 value 类型不对，换用正确的构造函数（如 `zap.Error(err)`、`zap.Uint32("key", val)`）

### 3g. log.Log("name").Errorf(...) 链式调用不被自动迁移

**现象**：`go build` 报 `log.Log not found` 或类似错误（因为新 minerva/log 没有 `Log()` 函数）。

**原因**：迁移脚本的 `check` 模式（check 5/6）能**检测** `log.Log("name").Errorf(...)` 等链式调用，
但 `migrate` / `all` 模式**不会自动迁移**这些调用。旧 `vega/log.Log("name")` 返回一个命名 logger，
新 API 中没有等价概念。

**解决**：
```go
// ❌ 旧代码
log.Log("rpc").Errorf("connect failed: %v", err)

// ✅ 新代码（使用 Sugar logger）
log.L(context.TODO()).Sugar().Errorf("connect failed: %v", err)
```

**查找方法**：
```bash
grep -rn 'log\.Log(' --include='*.go' | grep -v vendor/
```

通常项目中只有少量 `log.Log()` 调用（1-5 处），手动修复工作量很小。

### 3h. log.Sugar() 包级函数不存在

**现象**：迁移脚本将无 ctx 的 Phase 3 调用（如 `log.Errorf("msg: %v", err)`）转为 `log.Sugar().Errorf("msg: %v", err)`，编译报 `log.Sugar undefined`。

**原因**：minerva/log 包**没有**包级 `Sugar()` 函数。只有 `log.L(ctx).Sugar()` 这个实例方法可用。无 ctx 时没有合法的方式获取 SugaredLogger。

**解决**：Phase 3 无 ctx 的调用直接跳过，保持原始 `log.Errorf(...)` 不变（minerva/log 仍然提供包级 `Errorf` 函数）。迁移脚本已在 `migratePhase3` 中对无 ctx 场景设置了 panic guard。

### 3i. 无 ctx 时不需要 d 后缀（log.Errord 是多余的）

**现象**：无 ctx 函数中，迁移脚本将 `log.Error("msg", zap.String("k", "v"))` 转为 `log.Errord("msg", zap.String("k", "v"))`，引入了不必要的 API 变更。

**原因**：minerva/log 的 `log.Error(msg string, args ...interface{})` 使用 SugaredLogger，参数类型为 `...interface{}`。`zap.Field` 实现了 `interface{}`，因此 `log.Error` 本身就能正确接受 `zap.Field` 参数——SugaredLogger 内部会识别 `zap.Field` 类型并正确处理。`log.Errord` 虽然签名更精确（`...zap.Field`），但在无 ctx 场景下切换函数名是不必要的 API 变更。

**解决**：无 ctx 的 Phase 1/2 调用保持原始函数名（`log.Error`/`log.Warn`/`log.Info`/`log.Fatal`），不添加 d 后缀。迁移脚本的 `migratePhase1`/`migratePhase2` 无 ctx 分支已使用 `info.TargetName`（原始名）而非 `info.TargetName + "d"`。

### 3j. 字段构造函数应使用 zap. 前缀而非 log. 前缀

**现象**：迁移后代码中混用 `log.String("k", "v")` 和 `zap.String("k", "v")`，风格不统一。

**原因**：minerva/log 重导出了 zap 的字段构造函数（`log.String` = `zap.String`、`log.Any` = `zap.Any` 等）。虽然功能完全等价，但使用 `log.` 前缀容易与日志方法（`log.Error`/`log.Info`）混淆，且不符合 Go 社区惯例。

**解决**：统一使用 `zap.String`/`zap.Int`/`zap.Any`/`zap.Error` 等 `zap.` 前缀的字段构造函数。迁移脚本的 `needZapQualifier` 始终返回 true（除非当前包是 zap），确保所有字段构造函数使用 `zap.` 前缀。需要在文件头部添加 `import "go.uber.org/zap"`。

---

## 4. API 变化相关

### 4a. app.SetMaxProcs() 不存在

**现象**：`app.SetMaxProcs undefined`。

**解决**：
```go
// ❌ app.SetMaxProcs(runtime.NumCPU())
// ✅ runtime.GOMAXPROCS(runtime.NumCPU())
```

### 4b. rand.Seed() 弃用警告

**现象**：`SA1019: rand.Seed has been deprecated since Go 1.20`。

**解决**：直接删除 `rand.Seed(time.Now().UnixNano())` 及未使用的 `math/rand`、`time` import。Go 1.20+ 全局 PRNG 自动种子。

### 4c. invokerx.Init() 清理

**现象**：编译报找不到 invokerx 包。

**解决**：从 main.go 中删除 `invokerx.Init()` 调用或 `_ "git.dz11.com/vega/invokerx"` 空导入。minerva 使用懒加载模式，不需要显式初始化。

### 4d. vega/rpc 不需要迁移

**注意**：`git.dz11.com/vega/rpc` 是业务层 RPC 框架（包含 `serverpb`、`sttcode` 等），不在 minerva 升级范围内。如果项目使用了 `vega/rpc`，保持原样即可。

---

## 5. 类型转换相关

### 5a. bson.ObjectId 传给 log.String

**现象**：`cannot use record.ID (variable of type bson.ObjectId) as string`。

**原因**：`bson.ObjectId` 是 `type ObjectId string`（命名类型），不能隐式转为 `string`。

**解决**：`log.String("id", string(record.ID))`

### 5b. 其他命名类型

同理适用于所有 `type MyType string` 形式的自定义类型。凡是传给 `log.String`/`zap.String` 的地方都需要显式 `string()` 转换。

---

## 6. 编译环境相关

### 6a. golang.org/x/tools 版本不兼容

**现象**：`minerva fix` 后编译报各种 x/tools 相关错误。

**原因**：`minerva fix` 的 `go mod tidy -v` 可能引入低版本 x/tools（如 v0.12.0），与 Go 1.24+ 不兼容。

**解决**：`minerva fix` 之后立即执行：
```bash
GOFLAGS=-mod=mod go get golang.org/x/tools@latest
go mod tidy && go mod vendor
```

### 6b. goimports 未安装

**现象**：`command not found: goimports`。

**解决**：回退到 `go fmt ./...`。goimports 不是必需的，只是优化 import 排序。

### 6c. ast_grep_replace 结果被 go mod vendor 覆盖

**注意**：如果使用 `ast_grep_replace` 修改了代码后又执行 `go mod vendor`，vendor 目录下的文件会被重置。但 `app/` 目录下的业务代码不会受影响。只需注意不要在 vendor 目录中做修改。

---

## 7. invoker 迁移相关

### 7a. fix-invoker 模式因 go mod tidy 失败而不可用

**现象**：运行 `run-migrate.sh fix-invoker .` 或 `run-migrate.sh all .` 时，在 `go mod tidy` 步骤失败。

**原因**：`fix-invoker` 使用 `go/packages` 做类型分析，需要 `go mod tidy` 成功。但 `vega/invoker` 的传递依赖 `coreos/etcd` → `grpc/naming`（gRPC v1.58+ 已删除）导致 tidy 必然失败。

**解决**：不使用 `fix-invoker`，改用 sed 批量替换（见 SKILL.md 步骤 5a）。

### 7b. minerva fix 不处理根 invoker 包

**现象**：执行 `minerva fix` 后，代码中仍有 `import "git.dz11.com/vega/invoker"` 和 `invoker.Xxx()` 调用。

**原因**：`minerva fix` 只处理 `invokerx/*`（子包模式，如 `invokerx/grpc`、`invokerx/mysql`），**不处理**原始 `invoker`（全局 init 模式）。这是两个完全不同的包。

**解决**：原始 `invoker` 需要在步骤 5 中使用 sed 手动替换。

### 7c. invoker.Hrpc 参数拆分需要手动处理

**现象**：sed 替换 `invoker.Hrpc(` → `resty.Invoker(` 后，参数格式不对。

**原因**：旧 `invoker.Hrpc("room.getBatchRooms")` 将服务名和 API 路径合并在一个字符串参数中（用 `.` 分隔）。新版 `resty.Invoker("room")` 只接受服务名，API 路径需要在后续的 `.Post("/getBatchRooms")` 中传入。

**解决**：
```go
// ❌ sed 替换后：resty.Invoker("room.getBatchRooms")
// ✅ 手动拆分：resty.Invoker("room").R().Post("/getBatchRooms")
```

每个 Hrpc 调用都需要逐个手动拆分参数。

### 7d. invoker.Crpc() 无 minerva 等价物

**现象**：sed 无法替换 `invoker.Crpc()` 调用。

**原因**：`invoker.Crpc()` 返回 `*rpc.Pool`，这是 `git.dz11.com/vega/rpc` 的业务层 RPC 框架，minerva 没有直接等价物。

**解决**：
- 如果项目使用 `vega/rpc`，保留该依赖不迁移
- 或者评估是否可以用 `gusty`（gRPC）替代
- `invoker.Crpc()` 的初始化逻辑需要手动重写

### 7e. invoker 包通过 init() 自动初始化，无显式 Init() 调用

**注意**：旧 `invoker` 包通过 `register.go` 中的 `init()` 函数自动初始化（import 即触发）。没有 `invoker.Init()` 这样的显式调用。迁移时只需要：
1. 删除 `import "git.dz11.com/vega/invoker"` 行
2. 替换所有 `invoker.Xxx()` 调用
3. minerva 模块使用懒加载，不需要任何初始化代码

### 7f. Invoker 并发首次调用导致 duplicate new panic

**现象**：线上服务启动后，并发请求到来时 panic：`duplicate new`（mgorm/gusty/redix 均可能触发）。

**原因**：`mgorm.Invoker()`/`gusty.Invoker()`/`redix.InvokeStub()` 内部流程为 `Get(name)` 检查 `sync.Map` → 未命中则 `StdNew(name)` → `New(name)` 创建连接。`New()` 内部会再次 `Get(name)` 检查是否已存在，存在则 **panic("duplicate new")**。多个 goroutine 同时首次调用同一个 name 时，都通过了第一次 nil 检查，并发进入 `New()`，第二个进入者触发 panic。

**关键**：这不是 bug——minerva 的设计意图就是 `Invoker()` 只在初始化阶段被调用一次。

**解决**：将所有 `Invoker()` 调用收敛到初始化阶段（服务启动时单次调用），不能散落在请求处理函数中。推荐模式（按优先级）：

1. **Wire 依赖注入**（项目有 Wire 时优先）：通过 `wire.NewSet(NewOption, NewInstance)` 在启动阶段注入
2. **Option 结构体**：`NewOption()` 中调用 `mgorm.Invoker()`，请求处理通过 `option.Master` 访问
3. **NewInstance 封装**：`NewInstance()` 中调用 `gusty.Invoker()`，请求处理通过 `instance.cc` 访问

**查找方法**：
```bash
grep -rn 'mgorm\.Invoker\|gusty\.Invoker\|redix\.InvokeStub\|redix\.InvokeNode\|mrocketmq\.Invoker' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go'
```

**注意**：sed 替换 `invoker.Mysql` → `mgorm.Invoker` 只做了名称替换，保留了原来散落的调用位置。迁移完成后**必须**检查并重构。

---

## 8. minerva fix 已知 bug（实战发现，源码级根因分析）

> 源码位置：`minerva/cmd/minerva/internal/cmd/cmd_fix.go`
>
> **修复状态**：
> - ✅ **已修复**（PR `fix/replaceInvokerx-split-mq-rules`）：**8a、8b、9a**（vega/mq 误伤类）
> - ⚠️ **仍活跃**：**8c、8d、8e**
>
> 修复方案：将原 `replaceInvokerx` 拆分为 `replaceInvokerxImports`（invokerx 规则，无条件执行）和
> `replaceMQV2Migration`（mq 规则，通过 `usesInvokerxRocketmqIn()` 检测后才执行）。
> 详见 `cmd_fix.go` 中的 `usesInvokerxRocketmqIn(dir string)` 函数。
>
> `minerva fix` 在版本 `>= v1.11.0` 时执行 sed 替换（`vega/log`、`vega/cfg`、`invokerx/*` → minerva 模块）。
> 旧版中 `replaceInvokerx` 代码块同时包含了 **vega/mq → minerva rocketmq/v2 的迁移规则**，
> 这些规则 sed 匹配范围过宽，会误伤使用原生 `vega/mq`（非 invokerx 模式）的项目。

### 8a. ✅ 已修复 — minerva fix 误删 vega/mq import 路径

**现象（旧版）**：`minerva fix` 后，使用 `git.dz11.com/vega/mq/api/model` 的文件中，import 路径被清空：

```go
// 原始代码
vegamq "git.dz11.com/vega/mq/api/model"

// 旧版 minerva fix 后（错误）
vegamq
```

**源码根因**（旧版 cmd_fix.go 第 88-89 行，已修复）：

```bash
# 第 88 行：替换有别名的 import（rocketmqm 别名 → rocketmq 别名）
sed -i 's|rocketmqm "git.dz11.com/vega/mq/api/model"|rocketmq "git.dz11.com/vega/minerva/client/rocketmq/v2"|g'

# 第 89 行：替换无别名的 import（直接删空路径）
sed -i 's|"git.dz11.com/vega/mq/api/model"||g'
```

**第 88 行**只匹配别名为 `rocketmqm` 的 import，所以 `vegamq "git.dz11.com/vega/mq/api/model"` 不会被匹配。
**第 89 行**匹配所有 `"git.dz11.com/vega/mq/api/model"` 字符串并替换为空。这就是问题所在——它不区分别名，把 `vegamq "git.dz11.com/vega/mq/api/model"` 中的路径部分删空了，只剩下 `vegamq `。

**影响判断**：只有项目中用了**非标准别名**（如 `vegamq` 而非 `rocketmqm`）import `vega/mq/api/model` 时才会触发。

**解决**：`minerva fix` 后立即检查：

```bash
# 检查被破坏的 import（别名后面跟空格到行尾）
grep -rn '^\t[a-zA-Z]* $' --include="*.go" | grep -v vendor
```

### 8b. ✅ 已修复 — minerva fix 误删方法调用括号

**现象（旧版）**：`msg.Body()` 变成 `msg.Body`，`msg.MsgId()` 变成 `msg.MsgId`。

**源码根因**（旧版 cmd_fix.go，已修复）：

```bash
# 第 92 行：
sed -i 's|msg.Body()|msg.Body|g'
# 第 93 行：
sed -i 's|msg.MsgId()|msg.MsgId|g'
```

这两行的**设计意图**是配合 vega/mq → minerva rocketmq/v2 的迁移：
- vega/mq 的 `MessageExt` 是**接口**，`Body()` 和 `MsgId()` 是**方法**
- minerva rocketmq/v2 使用 `*primitive.MessageExt`（结构体），`Body` 和 `MsgId` 是**字段**

所以需要去掉括号。但这个 sed 规则**没有限定文件范围**——它会匹配项目中所有文件的 `msg.Body()` 和 `msg.MsgId()`，包括：
- NSQ 消息的 `msg.Body`（本来就是字段，原始代码没有括号）
- 自定义结构体的 `msg.Body`（本来就是字段）
- 邮件服务中的 `msg.Body`（string 类型字段）

**但实际上**：如果原始文件中 `msg.Body` 就是字段（没有括号），sed 规则 `s|msg.Body()|msg.Body|g` 不会匹配（因为没有 `()`），所以不会误改。**问题只发生在：文件中确实有 `msg.Body()` 方法调用，但该文件并未使用 `vega/mq`，而是使用了其他包的同名方法的情况**。

实际上更大的问题是**迁移不完整**：第 92-93 行去掉了括号，但第 88-89 行的 import 替换可能失败（见 8a），导致代码引用的仍然是 `vega/mq` 的 `MessageExt` 接口（需要括号），但括号已被删除。

**解决**：参考 git diff 逐文件判断：

```bash
# 找出所有被改动的 Body/MsgId 位置
git diff -- '*.go' | grep '^\-.*\.Body()\|^\-.*\.MsgId()' | head -30

# 判断规则：
# - 文件 import 了 vega/mq/api/model 且还没迁移到 minerva rocketmq/v2 → 恢复括号
# - 文件已迁移到 minerva rocketmq/v2（使用 primitive.MessageExt） → 保持无括号
```

### 8c. minerva fix 产生重复 grpc 别名

**源码根因**（cmd_fix.go 第 71 行）：

```bash
sed -i 's|"git.dz11.com/vega/invokerx/grpc"|grpc grpc "git.dz11.com/vega/minerva/client/gusty"|g'
```

**设计意图**：将 `invokerx/grpc` 替换为 `minerva/client/gusty`，并添加 `grpc` 别名。
**问题**：如果原始 import 已经有 `grpc` 别名（`grpc "git.dz11.com/vega/invokerx/grpc"`），sed 只替换了路径部分但保留了原始别名，结果变成 `grpc grpc "..."` 双别名。

**解决**：`grep -rn 'grpc grpc' --include="*.go" | grep -v vendor`，手动去掉重复。

### 8d. minerva fix 对 minerva-contrib 路径变更不完整

**现象**：`minerva-contrib/middleware/breaker` 在新版 contrib 中已不存在。

**解决**：编译后根据错误信息逐个检查，找替代包或移除功能。

### 8e. minerva fix 对 cfg/cast 路径变更不完整

**现象**：`minerva/cfg/cast` 子包不存在。

**解决**：改用 `github.com/spf13/cast`（API 完全兼容）。

### 8f. ✅ 已修复 — replaceInvokerx 块同时执行了 rocketmq 迁移（根因分析）

**这是理解所有 8a/8b/9a 问题的根因，已通过 PR `fix/replaceInvokerx-split-mq-rules` 修复**。

旧版 `replaceInvokerx`（cmd_fix.go）包含两类完全不同的替换规则：

| 规则 | 目标 | 修复后状态 |
|------|------|-----------|
| `invokerx/grpc`、`invokerx/mysql` 等 → minerva 模块 | invokerx 迁移 | `replaceInvokerxImports`（无条件执行） |
| `invokerx/rocketmq` → `minerva/client/rocketmq/v2` | invokerx mq 迁移 | `replaceInvokerxImports`（无条件执行） |
| `rocketmqm.MessageExt`、`msg.Body()`、`msg.MsgId()` 等 | **vega/mq 迁移（误伤源）** | `replaceMQV2Migration`（守卫保护） |

**修复方式**：将 mq 迁移规则提取到独立的 `replaceMQV2Migration` bash 字符串，通过 `usesInvokerxRocketmqIn(dir)` 函数检测到项目确实使用 `invokerx/rocketmq` 时才执行。原生 vega/mq 项目无 `invokerx/rocketmq` import，守卫返回 false，完全跳过 mq 规则。

### 8g. 推荐修复方案

**✅ 已完成（minerva PR `fix/replaceInvokerx-split-mq-rules`）**：将原 `replaceInvokerx` 拆分为两段，mq 迁移规则通过 `usesInvokerxRocketmqIn(dir string)` 守卫，仅检测到 `invokerx/rocketmq` import 时才执行。

```go
// cmd_fix.go 实际实现（已合入 fix/replaceInvokerx-split-mq-rules）
if usesInvokerxRocketmqIn(".") {
    // 执行 replaceMQV2Migration（msg.Body()、rocketmqm import 等规则）
}

func usesInvokerxRocketmqIn(dir string) bool {
    // grep -rl 'git.dz11.com/vega/invokerx/rocketmq' --include='*.go' <dir> | grep -v vendor/
}
```

单元测试：`cmd/minerva/internal/cmd/cmd_fix_test.go`，覆盖 8 个场景（含 vendor 排除、共存场景、健壮性）。

---

## 9. vega/mq → minerva rocketmq/v2 迁移相关

### 9a. ✅ 已修复 — minerva fix 为 vega/mq 文件添加了不正确的 minerva rocketmq/v2 import

**现象（旧版）**：`minerva fix` 后，一些文件同时有两个 `rocketmq` 别名 import：

```go
rocketmq "git.dz11.com/vega/mq/api"                        // 原始的（被保留或被清空）
rocketmq "git.dz11.com/vega/minerva/client/rocketmq/v2"    // minerva fix 新增的
```

导致编译报 `imported and not used` 或 `undefined: rocketmqm`。

**原因（旧版）**：`minerva fix` 识别到 `rocketmq` 相关 import，但替换逻辑不完整——新增了 minerva 版本的 import，却未正确删除旧版本，也未更新代码中的 API 调用。

**影响**：vega/mq 和 minerva rocketmq/v2 的 API 完全不同，不能简单替换 import。

**解决**：这需要完整的 rocketmq 迁移，见 [9b](#9b-vegamq-和-minerva-rocketmqv2-的-api-差异)。

### 9b. vega/mq 和 minerva rocketmq/v2 的 API 差异

vega/mq 是旧版封装（基于 rocketmq-client-go），minerva rocketmq/v2 是新版封装。两者 API 差异大：

**Consumer 迁移**：

```go
// ❌ 旧代码 (vega/mq)
import (
    rocketmq "git.dz11.com/vega/mq/api"
    rocketmqm "git.dz11.com/vega/mq/api/model"
)

rocketMQClientInstance := rocketmq.InitRocketMQClientInstance(nameServerAddress)
consumer := rocketmq.NewDefaultMQPushConsumer(consumerGroup)
consumer.Subscribe(topic, "*")
consumer.RegisterMessageListener(func(msgs []rocketmqm.MessageExt) rocketmqm.ConsumeConcurrentlyResult {
    for _, msg := range msgs {
        data := msg.Body()
        id := msg.MsgId()
        // ...
    }
    return rocketmqm.ConsumeConcurrentlyResult{
        ConsumeConcurrentlyStatus: rocketmqm.CONSUME_SUCCESS,
        AckIndex: successIndex,
    }
})
rocketMQClientInstance.RegisterConsumer(consumer)
rocketMQClientInstance.Start()

// ✅ 新代码 (minerva rocketmq/v2)
import (
    mrocketmq "git.dz11.com/vega/minerva/client/rocketmq/v2"
    "github.com/apache/rocketmq-client-go/v2/primitive"
)

// 方式一：使用 minerva Invoker（推荐，读取配置文件）
pushConsumer := mrocketmq.StdPushConsumer("consumerName")
pushConsumer.Subscribe(topic, consumer.MessageSelector{})
pushConsumer.RegisterConsumeMessageOrderly(func(ctx context.Context, msgs ...*primitive.MessageExt) (consumer.ConsumeResult, error) {
    for _, msg := range msgs {
        data := msg.Body      // 注意：primitive.MessageExt.Body 是字段不是方法
        id := msg.MsgId       // 注意：primitive.MessageExt.MsgId 是字段不是方法
        // ...
    }
    return consumer.ConsumeSuccess, nil
})
pushConsumer.Start()
```

**Producer 迁移**：

```go
// ❌ 旧代码 (vega/mq)
rocketmq.Send(nameServer, topic, tag, body, delay)

// ✅ 新代码 (minerva rocketmq/v2)
p := mrocketmq.StdProducer("producerName")
msg := &primitive.Message{
    Topic: topic,
    Body:  body,
}
msg.WithTag(tag)
result, err := p.SendSync(context.Background(), msg)
```

**关键差异**：

| 维度 | vega/mq | minerva rocketmq/v2 |
|------|---------|---------------------|
| 消息类型 | `rocketmqm.MessageExt`（接口，`Body()`/`MsgId()` 是方法） | `*primitive.MessageExt`（结构体，`Body`/`MsgId` 是字段） |
| 消费结果 | `rocketmqm.ConsumeConcurrentlyResult{Status, AckIndex}` | `consumer.ConsumeResult`（枚举值 `ConsumeSuccess`/`ConsumeRetryLater`） |
| 初始化 | `rocketmq.InitRocketMQClientInstance(addr)` + 手动注册 | `mrocketmq.StdPushConsumer("name")` 读取配置文件 |
| NameServer | 代码中硬编码地址 | 配置文件 `minerva.rocketmq.xxx.addr` |

### 9c. 配置文件变更

从 vega/mq 迁移到 minerva rocketmq/v2 后，需要**同步修改配置文件**：

```toml
# 旧配置（代码中硬编码，通常在 cfg 中读取 rmq.cluster1/cluster2 等）
[rmq]
  cluster1 = "nameserver1:9876"
  cluster2 = "nameserver2:9876"

# 新配置（minerva rocketmq/v2 标准格式）
[minerva.rocketmq.producerName]
  addr = ["nameserver1:9876"]
  topic = "topicName"

[minerva.rocketmq.consumerName]
  addr = ["nameserver1:9876"]
  topic = "topicName"
  group = "consumerGroupName"
  # subExpression = "*"   # 可选，默认 "*"
```

> ⚠️ **必须通知运维同步修改部署配置文件**，否则新代码无法连接到 RocketMQ。

### 9d. jupiter/rocketmq-client-go 版本不兼容

**现象**：`go mod vendor` 后编译报 `primitive.PanicHandler (type) is not an expression`，错误在 `vendor/github.com/douyu/jupiter/pkg/client/rocketmq/init.go`。

**原因**：`github.com/douyu/jupiter` 的 rocketmq init.go 中 `primitive.PanicHandler = func(...)` 试图给一个类型赋值。这是 jupiter 和 `rocketmq-client-go/v2` 版本不兼容导致——旧版 `rocketmq-client-go` 中 `PanicHandler` 是包级变量，新版变成了类型。

**⚠️ 禁止修改 vendor 代码**。

**解决**：通过 go.mod 调整依赖版本解决兼容性：

```bash
# 方案 1：升级 jupiter 到与 rocketmq-client-go 兼容的版本
GOFLAGS=-mod=mod go get github.com/douyu/jupiter@latest
go mod tidy && go mod vendor

# 方案 2：如果方案 1 不行，在 go.mod 中添加 replace 强制指定兼容版本
# replace github.com/apache/rocketmq-client-go/v2 => github.com/apache/rocketmq-client-go/v2 v2.1.2

# 方案 3：如果 jupiter 仅作为间接依赖且不需要其 rocketmq 模块，
# 检查是否可以通过排除或替换避免编译该包
```

> **注意**：`go mod vendor` 会重新拉取 vendor 目录内容，之前对 vendor 的任何手动修改都会丢失。

### 9e. vega/mq 迁移的渐进式策略

由于 vega/mq 和 minerva rocketmq/v2 的 API 差异大，且涉及配置文件变更，建议**渐进式迁移**：

1. **第一阶段**：修复 `minerva fix` 产生的错误（恢复被清空的 import 路径、恢复被删除的方法调用括号）
2. **第二阶段**：删除 `minerva fix` 新增的不正确的 `minerva/client/rocketmq/v2` import
3. **第三阶段**：保持 `vega/mq` 不变，先确保项目编译通过
4. **第四阶段**：逐个 consumer/producer 迁移到 minerva rocketmq/v2，同步修改配置文件
5. **第五阶段**：所有 consumer/producer 迁移完成后，从 go.mod 移除 `vega/mq`

---

## 10. vega/mq → libs/rocketmq 迁移相关

> 以下问题在实际 ybapi-go 项目迁移中发现。适用于项目中有自建 `libs/rocketmq` wrapper 层的场景。

### 10a. 三种共存的 MQ 使用模式需分别处理

**现象**：项目中 vega/mq 的使用不是统一模式，存在三种共存的使用模式。

**原因**：历史代码演进导致。

**解决**：
- **Pattern A**（旧 vega/mq 直接 API）：producer 类型 `rocketmq.MQProducer` → `*mrocketmq.Producer`，consumer 回调签名完全不同
- **Pattern B**（仅消息构造）：`rocketmqm.NewMessage()` + `SetTopic/SetBody` + `producer.Send(msg)` → `producer.Send([]byte)` / `SendWithTag([]byte, tag)`
- **Pattern C**（已有 libs/rocketmq wrapper）：无需修改

### 10b. Producer API 差异大

**现象**：旧 `producer.Send(rocketmqm.Message)` 返回 `(SendResult, error)`，新 `producer.Send([]byte)` 只返回 `error`。

**解决**：如果原代码使用了 SendResult（如 MsgId），需要改用 `producer.SendMsg(*primitive.Message)` 获取完整结果。

### 10c. Consumer 回调签名完全不同

**现象**：编译错误，回调类型不匹配。

**原因**：
- 旧：`func(messageList []rocketmqm.MessageExt) rocketmqm.ConsumeConcurrentlyResult`
- 新：`func(ctx context.Context, ext *primitive.MessageExt) error`

**解决**：完全重写回调函数。`msg.Body()` → `ext.Body`，`msg.MsgId()` → `ext.MsgId`，返回 `nil` 表示消费成功，返回 `error` 表示消费失败重试。

### 10d. Consumer 工具函数需要适配

**现象**：项目中有封装的 `mq_utils.StartConsumer()` 等工具函数，也需要一并迁移。

**解决**：重写工具函数内部实现，使用 `mrocketmq.StdNewPushConsumer(name)` + `Subscribe(topic, handler)` + `Start()`。

### 10e. LSP/gopls 缓存导致假错误

**现象**：LSP diagnostics 报告文件存在 vega/mq 相关错误，但 grep 确认文件中已无任何 vega/mq 引用。

**原因**：gopls 缓存了已删除的符号信息，在大批量文件修改后未能及时刷新。

**解决**：运行 `go build ./...` 是真实编译验证，LSP 错误可以忽略。如需清除缓存可重启 gopls。

### 10f. 配置名称映射

**现象**：每个 consumer/producer 需要在 TOML 配置文件中有对应的 `[minerva.rocketmq.<name>]` section。

**解决**：迁移时需要为每个 consumer/producer 分配一个 camelCase 配置名，并通知运维在配置文件中添加。

### 10g. jupiter/rocketmq-client-go 版本兼容

**现象**：`go mod vendor` 后编译报 `primitive.PanicHandler (type) is not an expression`。

**原因**：jupiter 的 rocketmq init.go 中使用了旧版 rocketmq-client-go 的包级变量 `PanicHandler`，新版中已变为类型。

**解决**：通过 go.mod 升级 jupiter 或添加 replace 指定兼容版本，**禁止修改 vendor 代码**。

---

## 11. go-redis 迁移相关

### 11a. 路径 C wrapper 禁止使用包级 ctx 变量

**现象**：在路径 C wrapper 中使用 `var ctx = context.Background()` 作为包级变量，所有方法共享同一个 ctx。

**原因**：虽然 `context.Background()` 返回的是全局单例（不携带数据），但使用包级变量是**反模式**——如果未来有人改为 `context.WithValue` 或添加超时/取消等，所有方法会共享同一个上下文，导致数据串联或意外取消。

**解决**：每个方法内部独立调用 `context.Background()`：

```go
// ❌ 反模式：包级变量
var ctx = context.Background()
func (rc *RedisCluster) Get(key string) string {
    return rc.Client.Get(ctx, key).Val()
}

// ✅ 正确：每个方法独立调用
func (rc *RedisCluster) Get(key string) string {
    return rc.Client.Get(context.Background(), key).Val()
}
```

### 11b. go.sum 中残留 go-redis v6 hash 行是正常现象

**现象**：完成路径 C 迁移后，go.mod 中已无 go-redis v6 依赖，但 go.sum 中仍有一行：
`github.com/go-redis/redis v6.15.6+incompatible/go.mod h1:...`

**原因**：go.sum 记录的是**曾解析过的模块校验和**，包括传递依赖的 `.go.mod` 文件 hash。某些间接依赖（如 `vega/minerva` 自身的 go.mod）引用了 go-redis v6 的模块信息，go.sum 会保留该 hash。这不代表项目实际依赖 go-redis v6。

**判断方法**：
```bash
# 检查 go.mod 是否干净（关键）
grep 'go-redis/redis ' go.mod   # 应无输出

# go.sum 中只有 /go.mod 后缀的 hash 行是安全的
grep 'go-redis/redis ' go.sum   # 如果只有 xxx/go.mod h1:... 行，属正常
```

**解决**：无需处理。这是 Go module 的正常行为，不影响编译结果。

---

## 12. 编译环境相关（补充）

### 12a. macOS 上 zbar/barcode CGO 编译失败

**现象**：使用 `jyelee/barcode` 包的项目在 macOS 上编译报 `too many arguments in call to zbar_version`。

**原因**：macOS Homebrew 默认安装的 zbar 版本（0.23.93+）增加了 `zbar_version()` 函数的第三个参数（patch），而 `jyelee/barcode` 的 Go 代码只传了 2 个参数（major, minor），C 签名不匹配。

**关键**：这不是 Go 包版本问题（`jyelee/barcode` v0.1 和 v1.0.0 代码完全一致），而是系统 zbar 版本太新。

**解决**：安装旧版 zbar（0.10）并指定编译路径：

```bash
# 安装旧版 zbar
brew tap hokix/legacy
brew install hokix/legacy/zbar@0.10

# 编译时指定旧版路径
PKG_CONFIG_PATH="/opt/homebrew/Cellar/zbar@0.10/0.10_10/lib/pkgconfig" \
CGO_CFLAGS="-I/opt/homebrew/Cellar/zbar@0.10/0.10_10/include" \
CGO_LDFLAGS="-L/opt/homebrew/Cellar/zbar@0.10/0.10_10/lib" \
go build ./...
```

> **注意**：此问题仅影响 macOS 本地开发环境，CI/CD 环境通常使用 Linux + 旧版 zbar，不受影响。

