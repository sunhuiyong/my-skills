# minerva 源码速查

查阅 API 签名、配置结构或行为细节时，按模块读取对应文件。

## minerva 仓库（git.dz11.com/vega/minerva）

| 模块 | 关键文件（相对仓库根） | 说明 |
|---|---|---|
| **minerva 应用** | `minerva.go`、`jupiter.go`、`option.go` | App 结构体、NewAPP/Serve/Schedule/Run/Defer |
| **minerva fix** | `cmd/minerva/internal/cmd/cmd_fix.go` | 版本阈值判断 + sed 替换逻辑 |
| **gorm (MySQL)** | `store/gorm/instance.go` | `Invoker(name)` / `StdNew` / `Get` → `*gorm.DB` |
| **gorm config** | `store/gorm/option.go` | `StdConfig` → `minerva.mysql.<name>` |
| **gusty (gRPC)** | `client/gusty/init.go` | `Invoker(name)` → `*grpc.ClientConn` |
| **gusty config** | `client/gusty/option.go` | `StdConfig` → `minerva.grpc.<name>` |
| **resty (HTTP)** | `client/resty/init.go` | `Invoker(name)` → `*Client` |
| **resty config** | `client/resty/option.go` | `StdConfig` → `minerva.resty.<name>` |
| **redix (Redis)** | `cache/redix/init.go` | `InvokeStub` / `InvokeNode` / `InvokeShard` |
| **redix/redis** | `cache/redix/redis/` | 底层 Redis 驱动（Script/Conn/辅助函数） |
| **mongo** | `store/mongo/init.go` | `Invoker(name)` → `*mgo.Session` |
| **mongo config** | `store/mongo/option.go` | `StdConfig` → `minerva.mongo.<name>` |
| **rocketmq** | `client/rocketmq/init.go` | `InvokerProducer` / `InvokerConsumer` |
| **rocketmq v2** | `client/rocketmq/v2/rocketmq.go` | `StdProducerConfig` / `StdConsumerConfig` |
| **dyrpc** | `client/dyrpc/init.go` | `Invoker(name)` → dyrpc 客户端 |
| **log** | `log/` | `L(ctx)` → `*zap.Logger` |
| **cfg** | `cfg/` | 配置管理：`Get`/`GetString`/`UnmarshalKey` |
| **flag** | `flag/` | 命令行标志：`Register`/`BoolFlag`/`IntFlag` |
| **server** | `server/` | 服务器：`StdConfig`、子包 `yell`(echo)/`xgrpc`/`xfasthttp` |
| **worker** | `worker/` | 定时任务：`Worker`接口、`Base`/`Singleton`、`Func` 快捷方式 |

## minerva.App API

```go
app := minerva.NewAPP()                                    // 创建应用
app.Serve(srv, opts...)                                    // 注册 HTTP/gRPC 服务器
app.Schedule(wrk, opts...)                                 // 注册定时任务
app.Defer(fn)                                              // 注册停止前钩子
app.Run()                                                  // 启动应用
```

**⚠ 不存在的方法**：
- `app.SetMaxProcs()` — 不存在，用 `runtime.GOMAXPROCS()` 替代
- `app.AddFunc()` — 已废弃，用 `app.Schedule()` 替代

## cache/redix 包结构

minerva 的 Redis 支持分两个包：

### `cache/redix`（连接管理层）

```go
import "git.dz11.com/vega/minerva/cache/redix"
// 或 import mredix "git.dz11.com/vega/minerva/cache/redix"

redix.InvokeStub(name) *Stub      // 主从模式
redix.InvokeNode(name) *Node      // 单实例
redix.InvokeShard(name) *Shard    // CRC32 分片
```

Stub 关键方法：
- `stub.DoContext(ctx, cmd, args...)` — 自动路由读写（**内部自动获取连接并归还，无需手动管理**）
- `stub.DoOnMasterContext(ctx, cmd, args...)` — 强制主节点（同上，内部自管连接）
- `stub.ExecOnMasterContext(ctx, func(redis.Conn) error)` — 在主节点连接上执行回调
- `stub.ExecContext(ctx, func(redis.Conn) error, master bool)` — 指定主/从的回调模式
- `stub.MasterNode()` — 返回 `*Node`，可通过 `node.GetConn(ctx)` 获取底层连接
- `stub.NewPipeline()` — 创建管道

⚠️ **Stub 没有公开的 `GetConn` 方法**。需手动获取连接时使用：
- `stub.MasterNode().GetConn(ctx)` — 返回 `Conn`（无 error），用完必须 `defer conn.Close()`
- `stub.ExecOnMasterContext(ctx, func(conn) { ... })` — 推荐的回调模式，框架自动管理连接

### `cache/redix/redis`（底层驱动）

```go
import "git.dz11.com/vega/minerva/cache/redix/redis"
```

回复解析：`String`, `Int`, `Int64`, `Uint64`, `Float64`, `Bool`, `Bytes`, `Strings`, `Values`, `StringMap`, `IntMap`, `Int64Map`

脚本：`NewScript(keyCount, src) *Script`

连接：`Conn`（接口）, `Dial`, `DialURL`

错误：`ErrNil`, `ErrPoolExhausted`

### redis.Script API

```go
script := redis.NewScript(keyCount, src)
script.Load(ctx, conn) error                                // ⚠ 必须传 ctx
script.DoContext(ctx, conn, keysAndArgs...) (interface{}, error)  // ⚠ 没有 Do()
script.Send(conn, keysAndArgs...) error                     // 不变
script.SendHash(conn, keysAndArgs...) error                 // 不变
script.Hash() string                                        // 不变
```

**⚠ 不存在的方法**：
- `script.Do()` — 不存在，只有 `DoContext()`
- `script.Load(conn)` — 不存在，必须 `Load(ctx, conn)`

## invoker 旧包（git.dz11.com/vega/invoker）

| 文件 | 说明 |
|---|---|
| `common.go` | 所有公开函数：`Mysql`/`Grpc`/`Hrpc`/`Redix`/`Mongodb`/`Logger`/`MqProducer`/`MqConsumer`/`Crpc` 等 |
| `register.go` | `init()` 入口：读 toml → 逐个初始化各组件（import 即触发，无需手动调用） |
| `mysql.go` | MySQL 初始化（`gorm.Open`，使用 `github.com/jinzhu/gorm`） |
| `grpc.go` | gRPC 初始化（`grpc.DialContext` + etcd naming） |
| `hrpc.go` | HTTP 客户端（自定义 resty，`"svc.api"` 参数拆分逻辑在 `r()` 方法） |
| `redix.go` | Redis 初始化（`redix.NewStub` + master/slaves，使用 `git.dz11.com/vega/redix`） |
| `mongodb.go` | MongoDB 初始化（`mgo.Dial`，使用 `github.com/globalsign/mgo`） |
| `rocketmq.go` | 旧版 RocketMQ（`rocketmq.NewDefaultProducer`） |
| `newrocketmq.go` | 新版 RocketMQ（`rocketmq.InitRocketMQClientInstance`） |
| `logger.go` | Logger 初始化 + etcd 远端级别动态调整 |
| `crpc.go` | Crpc 初始化 → `*rpc.Pool`（无 minerva 等价物） |

**⚠ invoker 关键特性**：
- 使用 `init()` 自动初始化，没有显式 `Init()` 函数
- 传递依赖 `coreos/etcd` → `grpc/naming`（gRPC v1.58+ 已删除），导致 `go mod tidy` 必然失败
- 迁移时**不能使用**迁移工具的 `fix-invoker` 模式（因依赖类型分析需要 tidy 成功），必须用 sed

## minerva fix 内部行为

`minerva fix`（`cmd/minerva/internal/cmd/cmd_fix.go`）读取 go.mod 中 minerva 版本，按阈值执行 sed 替换：

| 版本阈值 | 替换内容 |
|---|---|
| >= v1.9.5 | `dyrpc/gosdk` → `minerva/client/dyrpc`、`cpp/goprotocol` → `wsd/proto/gen/go/cpp` |
| >= v1.9.6-rc3 | `vega/cfg` → `minerva/cfg`、`vega/log` → `minerva/log` |
| >= v1.11.0 | jupiter import 更新、`invokerx/*` → minerva 对应模块 |
| 最后 | `go get wsd/proto && go mod tidy -v`（只 tidy 不 vendor） |

**重要**：`minerva fix` 处理 `invokerx`（中间版子包模式），**不处理**原始 `invoker`（全局 init 模式）。

**vega/mq 守卫（新版行为，PR `fix/replaceInvokerx-split-mq-rules`）**：

`>= v1.11.0` 时执行的 mq 迁移规则（`msg.Body()` 去括号、`rocketmqm` import 替换等）现通过
`usesInvokerxRocketmqIn(dir)` 守卫保护——仅检测到项目存在 `invokerx/rocketmq` import 时才执行，
原生 `vega/mq` 项目（无 `invokerx/rocketmq`）完全不受影响。旧版 minerva 不含此守卫。

## log 包 API

```go
import "git.dz11.com/vega/minerva/log"

// 推荐用法
log.L(ctx).Error("msg", zap.String("k", "v"), zap.Int("n", 42))
log.L(ctx).Info("msg", zap.Any("data", obj))
log.L(ctx).Warn("msg", zap.Error(err))

// 上下文操作
log.NewContext(ctx, logger) context.Context
log.FromContext(ctx) *Logger
log.SetTraceID(ctx, traceID) context.Context
```

**log 包导出的 zap 别名**：`String`, `Int`, `Int32`, `Int64`, `Uint`, `Uint64`, `Float64`, `Float32`, `Bool`, `Any`, `Duration`, `Time`, `Binary`, `ByteString`, `Reflect`, `Namespace`, `Stringer`, `Stack`, `Object`, `Skip`

**必须用 `zap.` 前缀的**：`Error`, `NamedError`, `Strings`, `Ints`, `Int64s`, `Float64s`, `Bools`, `Times`, `Durations`, `Uints`, `Uint64s`（切片类型和 Error 类型未在 log 包中重导出）
