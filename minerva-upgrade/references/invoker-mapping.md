# invoker → minerva 迁移参考

## 组件映射总表

| invoker 调用 | 返回类型 | minerva 替代 | 新 import 路径 | import 别名 | 迁移方式 |
|---|---|---|---|---|---|
| `invoker.Mysql("name")` | `*gorm.DB` | `mgorm.Invoker("name")` | `git.dz11.com/vega/minerva/store/gorm` | `mgorm` | sed |
| `invoker.Grpc("name")` | `*grpc.ClientConn` | `gusty.Invoker("name")` | `git.dz11.com/vega/minerva/client/gusty` | `gusty` | sed |
| `invoker.Redix("name")` | `*redix.Stub` | `mredix.InvokeStub("name")` | `git.dz11.com/vega/minerva/cache/redix` | `mredix` | sed |
| `invoker.Mongodb("name")` | `*mgo.Session` | `mmongo.Invoker("name")` | `git.dz11.com/vega/minerva/store/mongo` | `mmongo` | sed |
| `invoker.Hrpc("svc.api")` | `*resty.Request` | `resty.Invoker("svc").R()...` | `git.dz11.com/vega/minerva/client/resty` | `resty` | 部分sed+手动 |
| `invoker.MqProducer("n")` | `*invokerProducer` | `mrocketmq.InvokerProducer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqConsumer("n")` | `*invokerConsumer` | `mrocketmq.InvokerConsumer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqProducerNew("n")` | `*invokerProducerNew` | `mrocketmq.InvokerProducer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.MqConsumerNew("n")` | `*invokerConsumerNew` | `mrocketmq.InvokerConsumer("n")` | `git.dz11.com/vega/minerva/client/rocketmq` | `mrocketmq` | sed |
| `invoker.Logger("name")` | `*log.Logger` | `log.L(ctx)` | `git.dz11.com/vega/minerva/log` | - | ✗ 手动 |
| `invoker.Crpc()` | `*rpc.Pool` | 无直接等价物 | — | — | ✗ 手动评估 |

> **迁移方式说明**：
> - `sed`：在 SKILL.md 步骤 5 中使用 sed 批量替换（不使用迁移工具的 fix-invoker 模式，因其依赖 go mod tidy 成功，而 vega/invoker 的传递依赖会导致 tidy 失败）
> - `部分sed+手动`：sed 可替换函数名，但 Hrpc 的 `"svc.api"` 参数拆分需要逐个手动处理
> - `✗ 手动`：无法自动化，需要根据业务逻辑手动重写

> **关键区分**：存在两个不同的包——`invoker`（全局 init 模式）和 `invokerx`（子包模式）。
> `minerva fix` 只自动处理 `invokerx`，原始 `invoker` 需要在步骤 5 中使用 sed 手动替换。

## Invoker 函数签名速查

```go
// MySQL — import mgorm "git.dz11.com/vega/minerva/store/gorm"
mgorm.Invoker(name string) *gorm.DB

// gRPC — import "git.dz11.com/vega/minerva/client/gusty"
gusty.Invoker(name string) *grpc.ClientConn

// HTTP — import "git.dz11.com/vega/minerva/client/resty"
resty.Invoker(name string) *resty.Client

// Redis — import mredix "git.dz11.com/vega/minerva/cache/redix"
mredix.InvokeStub(name string) *redix.Stub
mredix.InvokeNode(name string) *redix.Node
mredix.InvokeShard(name string) *redix.Shard

// MongoDB — import mmongo "git.dz11.com/vega/minerva/store/mongo"
mmongo.Invoker(name string) *mgo.Session

// RocketMQ — import mrocketmq "git.dz11.com/vega/minerva/client/rocketmq"
mrocketmq.InvokerProducer(name string) *rocketmq.Producer
mrocketmq.InvokerConsumer(name string) *rocketmq.PushConsumer

// Log — import "git.dz11.com/vega/minerva/log"
log.L(ctx context.Context) *zap.Logger
```

## 配置路径映射

toml 配置从 invoker 风格迁移到 minerva 风格时的路径对照：

| invoker toml 路径 | minerva toml 路径 | 说明 |
|---|---|---|
| `[minerva.mysql.<name>]` | `[minerva.mysql.<name>]` | 字段名 `Dsn` → `dsn`（小写） |
| `[minerva.grpc.<name>]` | `[minerva.grpc.<name>]` | 新增 `registryAddrs` |
| `[minerva.hrpc.<name>]` | `[minerva.resty.<name>]` | section 名变化 |
| `[minerva.redix.<name>]` | `[minerva.redix.<name>]` | 格式基本不变 |
| `[minerva.mongodb.<name>]` | `[minerva.mongo.<name>]` | section 名变化 |
| `[minerva.rocketmq.<name>]` | `[minerva.rocketmq.<name>]` | v2 配置字段变化大 |

## redix 双包迁移详解

### 背景

旧版 `vega/redix` 包把所有 Redis 功能放在一个包中。minerva 拆成两层：
- `cache/redix` — 连接管理层（Stub/Node/Shard/Command/Pipeline）
- `cache/redix/redis` — 底层 Redis 驱动（完全兼容 gomodule/redigo/redis）

### 需要替换的三个 import

| 旧 import | 新 import | 用途 |
|-----------|-----------|------|
| `git.dz11.com/vega/redix` | `git.dz11.com/vega/minerva/cache/redix` | Stub、Node、Shard、InvokeStub 等 |
| `git.dz11.com/vega/redix` | `git.dz11.com/vega/minerva/cache/redix/redis` | String、Int64、Bytes、ErrNil 等辅助函数 |
| `github.com/gomodule/redigo/redis` | `git.dz11.com/vega/minerva/cache/redix/redis` | Script、NewScript、Conn 等 |

### redis 包导出清单

`cache/redix/redis` 包导出以下常用符号（与旧 redigo/redis 完全兼容）：

**回复解析函数**：`String`, `Int`, `Int64`, `Uint64`, `Float64`, `Bool`, `Bytes`, `Strings`, `Values`, `StringMap`, `IntMap`, `Int64Map`

**扫描函数**：`Scan`, `ScanSlice`, `ScanStruct`

**脚本相关**：`Script`, `NewScript`

**连接相关**：`Conn`, `Dial`, `DialURL`, `Args`

**错误/类型**：`ErrNil`, `ErrPoolExhausted`, `Error`, `Message`, `PubSubConn`

### redis.Script API 变化

minerva 的 `redis.Script` 类型移除了无 ctx 版本的方法：

| 旧 API | 新 API | 说明 |
|--------|--------|------|
| `script.Load(conn)` | `script.Load(ctx, conn)` | 预加载脚本 |
| `script.Do(conn, args...)` | `script.DoContext(ctx, conn, args...)` | 执行脚本 |
| `script.Send(conn, args...)` | `script.Send(conn, args...)` | 不变 |
| `script.SendHash(conn, args...)` | `script.SendHash(conn, args...)` | 不变 |
| `script.Hash()` | `script.Hash()` | 不变 |

### 连接管理规则

> **核心原则**：`DoContext`/`DoOnMasterContext` 等高层方法**内部自动获取连接并归还**，调用者**不需要**手动 `GetConn` / `defer conn.Close()`。
> 只有需要在**同一个连接上执行多次操作**（如 `Script.Load` + `Script.DoContext`）时，才需要手动获取连接。

⚠️ `Stub` 没有公开的 `GetConn` 方法。获取底层连接的方式：
- `stub.MasterNode().GetConn(ctx)` — 返回 `Conn`（无 error 返回值）
- `stub.ExecOnMasterContext(ctx, func(conn redis.Conn) error { ... })` — 回调模式，框架自动管理连接生命周期

### 迁移示例 — 场景 1：普通命令（无需手动管连接）

```go
// ❌ 旧代码
import "git.dz11.com/vega/redix"

stub := getStub()
val, err := redix.String(stub.Do("GET", "mykey"))
if err == redix.ErrNil { ... }

// ✅ 新代码 — DoContext 内部自动获取连接并归还
import (
    "git.dz11.com/vega/minerva/cache/redix"
    "git.dz11.com/vega/minerva/cache/redix/redis"
)

stub := redix.InvokeStub("name")
val, err := redis.String(stub.DoContext(ctx, "GET", "mykey"))
if err == redis.ErrNil { ... }
```

### 迁移示例 — 场景 2：Script（需手动管连接）

Script 的 `Load` 和 `DoContext` 需要在同一个连接上执行，因此必须手动获取连接：

```go
// ❌ 旧代码 — 使用 vega/redix + gomodule/redigo
import (
    "git.dz11.com/vega/redix"
    "github.com/gomodule/redigo/redis"
)

script := redis.NewScript(1, luaScript)
stub := getStub()
conn := stub.Pool().Get()
defer conn.Close()

script.Load(conn)
result, err := redis.String(script.Do(conn, key, value))

// ✅ 新代码 — 通过 MasterNode() 获取连接
import (
    "git.dz11.com/vega/minerva/cache/redix"
    "git.dz11.com/vega/minerva/cache/redix/redis"
)

script := redis.NewScript(1, luaScript)
stub := redix.InvokeStub("name")
conn := stub.MasterNode().GetConn(ctx)  // 返回 Conn，无 error
defer conn.Close()

script.Load(ctx, conn)
result, err := redis.String(script.DoContext(ctx, conn, key, value))
```

也可以使用回调模式（框架管理连接生命周期）：

```go
stub := redix.InvokeStub("name")
err := stub.ExecOnMasterContext(ctx, func(conn redis.Conn) error {
    script := redis.NewScript(1, luaScript)
    if err := script.Load(ctx, conn); err != nil {
        return err
    }
    result, err = redis.String(script.DoContext(ctx, conn, key, value))
    return err
})
```

## 迁移代码示例

### MySQL

```go
// ❌ 旧代码
import "git.dz11.com/vega/invoker"
db := invoker.Mysql("order")
db.Where("id = ?", id).First(&order)

// ✅ 新代码（sed 替换结果）
import mgorm "git.dz11.com/vega/minerva/store/gorm"
db := mgorm.Invoker("order")
db.Where("id = ?", id).First(&order)
```

返回类型均为 `*gorm.DB`，业务代码不需改动。推荐别名 `mgorm` 避免与 `github.com/jinzhu/gorm` 冲突。

> ⚠️ **并发安全**：`mgorm.Invoker("order")` 必须在初始化阶段调用（如 `NewOption()`），不能在请求处理函数中直接调用。详见上方 [Invoker 并发安全](#️-invoker-并发安全必须收敛到初始化阶段)。

### gRPC

```go
// ❌ 旧代码
cc := invoker.Grpc("user")
client := pb.NewUserServiceClient(cc)

// ✅ 新代码（sed 替换结果）
cc := gusty.Invoker("user")
client := pb.NewUserServiceClient(cc)
```

返回类型均为 `*grpc.ClientConn`。gusty 内置服务发现、超时、限流、链路追踪。

> ⚠️ **并发安全**：`gusty.Invoker("user")` 必须在初始化阶段调用（如 `NewInstance()`），不能在请求处理函数中直接调用。

### HTTP（Hrpc）

```go
// ❌ 旧代码
resp, err := invoker.Hrpc("room.getBatchRooms").
    SetBody(req).SetResult(&result).Post()

// ✅ 新代码
resp, err := resty.Invoker("room").R().
    SetBody(req).SetResult(&result).Post("/getBatchRooms")
```

**关键差异**：invoker 的 `Hrpc("svc.api")` 合并传参 → minerva 服务名和 API 路径分开。`[minerva.hrpc.svc]` → `[minerva.resty.svc]`。

### Logger

```go
// ❌ invoker.Logger("mylogger").Error("failed", "key", "value")
// ✅ log.L(ctx).Error("failed", zap.String("key", "value"))
```

不再按名称区分 logger，统一通过 `log.L(ctx)` 获取带链路追踪的 logger。

### RocketMQ

```go
// ❌ 旧代码
producer := invoker.MqProducerNew("slide")
err := producer.Send(msgBytes)

// ✅ 新代码（Producer）
import rocketmq "git.dz11.com/vega/minerva/client/rocketmq/v2"
producer, _ := rocketmq.StdProducerConfig("slide").Build()

// ✅ 新代码（Consumer）
consumer, _ := rocketmq.StdConsumerConfig("slide").Build()
```

rocketmq v2 基于 `github.com/apache/rocketmq-client-go/v2`，消息模型变化大。

### Crpc（无直接等价物）

```go
// ❌ 旧代码 — 使用 vega/rpc
import "git.dz11.com/vega/invoker"
pool := invoker.Crpc()
// pool 是 *rpc.Pool，来自 git.dz11.com/vega/rpc

// ✅ minerva 没有直接等价物。选项：
// 1. 保留 vega/rpc 依赖（如果 rpc.Pool 功能无法替代）
// 2. 评估是否可以用 gusty（gRPC）替代
// 3. 如果项目使用 dyrpc，可以用 minerva/client/dyrpc
```

> **注意**：`invoker.Crpc()` 是唯一没有 minerva 等价物的 invoker 函数。
> 如果项目使用了 `vega/rpc`，保留该依赖不迁移即可——`vega/rpc` 不在 minerva 升级范围内。

## invoker 包的初始化机制

旧 `invoker` 包通过 `register.go` 中的 Go `init()` 函数自动初始化：

```go
// register.go 中的 init() — import 即触发，无需手动调用
func init() {
    // 读取 toml 配置，初始化 mysql/grpc/redis 等组件
}
```

**迁移注意**：
1. 旧 invoker 没有显式的 `Init()` 函数——导入即初始化
2. minerva 模块使用懒加载模式——首次调用 `Invoker()` 时按需初始化
3. 迁移后无需任何初始化代码，删除 `import "git.dz11.com/vega/invoker"` 即可

## ⚠️ Invoker 并发安全：必须收敛到初始化阶段

> **核心规则**：`mgorm.Invoker()`/`gusty.Invoker()`/`redix.InvokeStub()` 等**首次调用并发不安全**。
> 多个 goroutine 同时首次调用同一个 name 会触发 `duplicate new` **panic**。
> 所有 `Invoker()` 调用必须在服务启动时单次执行，不能散落在请求处理函数中。

### 推荐模式（项目有 Wire 时优先用 Wire）

**Wire 依赖注入**（优先）：

```go
// pkg/store/option.go — 集中管理 DB 连接
type Option struct {
    Master *gorm.DB
    Slave  *gorm.DB
}

func NewOption() *Option {
    return &Option{
        Master: mgorm.Invoker("stt_config"),
        Slave:  mgorm.Invoker("stt_config_slave"),
    }
}

// pkg/grpc/roombase/instance.go — 集中管理 gRPC Client
type Instance struct {
    cc pb.RoomBaseAPIClient
}

func NewInstance() *Instance {
    return &Instance{
        cc: pb.NewRoomBaseAPIClient(gusty.Invoker("roombase")),
    }
}

// wire.go — 通过 Wire 在启动阶段统一注入
var ProviderSet = wire.NewSet(
    NewOption,
    NewInstance,
)
```

项目无 Wire 时，在 `main()` 或启动函数中手动调用 `NewOption()`/`NewInstance()` 并传递给业务层。

请求处理中通过结构体字段访问，**不要**再次调用 `Invoker()`：

```go
// ✅ 正确：通过注入的结构体访问
func (s *Service) GetByID(ctx context.Context, id uint32) (*Record, error) {
    var r Record
    err := s.option.Master.Where("id = ?", id).First(&r).Error
    return &r, err
}

// ❌ 错误：在请求处理中调用 Invoker — 并发首次调用会 panic
func (s *Service) GetByID(ctx context.Context, id uint32) (*Record, error) {
    db := mgorm.Invoker("stt_config")  // 💥 并发 panic 风险！
    ...
}
```

### sed 替换后必须重构

sed 替换只做名称转换（`invoker.Mysql` → `mgorm.Invoker`），**保留了原来散落的调用位置**。
迁移完成后必须检查并收敛到初始化阶段（项目有 Wire 时优先用 Wire，否则手动封装）：

```bash
# 查找所有散落的 Invoker 调用
grep -rn 'mgorm\.Invoker\|gusty\.Invoker\|redix\.InvokeStub\|redix\.InvokeNode\|mrocketmq\.Invoker' \
    --include='*.go' | grep -v vendor/ | grep -v '_test.go'
```
