# go-redis v6 迁移到 go-redis v8

## 目录

1. [概述](#概述)
2. [架构选择](#架构选择)
3. [路径 C：剔除 go-redis v6 wrapper 依赖](#路径-c剔除-go-redis-v6-wrapper-依赖)
4. [ctx 智能识别规则](#ctx-智能识别规则)
5. [迁移步骤（路径 A/B）](#迁移步骤)
6. [wrapper 层改造](#wrapper-层改造)
7. [业务直接调用改造](#业务直接调用改造)
8. [API 映射表](#api-映射表)
9. [Pipeline 迁移](#pipeline-迁移)
10. [Script 迁移](#script-迁移)
11. [ClusterOptions/Options 迁移](#options-迁移)
12. [类型变更](#类型变更)
13. [单元测试验证](#单元测试验证)

## 概述

项目当前使用 `github.com/go-redis/redis`（v6），需迁移到 `github.com/go-redis/redis/v8`。

迁移有三种路径：
- **路径 A**：使用 minerva 的 `cache/redisgo.StubClient` 替代（主从读写分离模型）
- **路径 B**：直接升级 go-redis v6 → v8（保留 ClusterClient）
- **路径 C**：剔除间接依赖 go-redis v6 的内部 wrapper 包，在项目内新建 go-redis v8 等价 wrapper

`cache/redisgo.StubClient` 提供主从读写分离，内部 node 暴露 `*redis.Client`（go-redis v8），通过 `CmdOnMaster()` / `CmdOnSlave()` 获取。

## 架构选择

三种迁移路径，按项目情况选择：

### 路径 A：使用 redisgo.StubClient 替代 ClusterClient

将 `redis.ClusterClient` 替换为 `redisgo.StubClient`，通过 `CmdOnMaster()`/`CmdOnSlave()` 获取 `*redis.Client`（go-redis v8）：

```go
// 旧代码
import "github.com/go-redis/redis"
client := redis.NewClusterClient(opts)
client.Get(key)

// 新代码
import "git.dz11.com/vega/minerva/cache/redisgo"
stub := redisgo.StdNewStub("name")
stub.CmdOnMaster().Get(ctx, key)
// 或读操作
stub.CmdOnSlave().Get(ctx, key)
```

### 路径 B：仅升级 go-redis v6→v8（保留 ClusterClient）

如果项目需要保留 `redis.ClusterClient`（如使用了集群特性），则直接升级 go-redis 版本：

```go
// 旧 import
import "github.com/go-redis/redis"

// 新 import
import "github.com/go-redis/redis/v8"
```

**后续内容同时覆盖三种路径（路径 C 的 wrapper 内部实现也需参考下方 API 映射表）。**

## 路径 C：剔除 go-redis v6 wrapper 依赖

### 适用场景

项目自有代码**不直接** import `github.com/go-redis/redis`，但依赖了一个内部封装包
（如 `git.dz11.com/yuba/common-util/db/redis`），该封装包底层使用 go-redis v6。
项目代码通过封装包暴露的类型（如 `*redis.RedisCluster`）间接使用 go-redis v6。

### 核心思路

在项目内新建等价的 wrapper 包/文件，底层替换为 go-redis v8 的 `*redis.ClusterClient`（或 `*redis.Client`），
保持与原 wrapper **完全相同的方法签名**，使所有调用方代码零改动。

### 详细步骤

#### C1. 扫描影响范围

```bash
# 找到直接 import wrapper 包的文件
grep -rn '"<wrapper-pkg-path>"' --include='*.go' -l | grep -v vendor/

# 找到通过包级变量间接使用的文件
grep -rn '<cache-var>\.' --include='*.go' -l | grep -v vendor/ | grep -v '_test.go'
```

#### C2. 分析原 wrapper API surface

读取 vendor 中 wrapper 包的源码，列出：
1. 所有导出类型（`RedisCluster`、`RedisClusterCfg` 等）
2. 所有导出方法签名
3. **项目实际使用的方法**（通过 C1 扫描结果确定）

> **只需实现项目实际调用的方法**，不需要 1:1 复制全部方法。

#### C3. 新建本地 wrapper

在项目的 cache 包（或其他合适位置）新建文件，使用 go-redis v8 实现等价 wrapper：

```go
package cache

import (
	"context"
	"errors"
	"time"

	"github.com/go-redis/redis/v8"
)

// RedisCluster go-redis v8 集群连接封装
// 方法签名与原 common-util/db/redis.RedisCluster 完全兼容
type RedisCluster struct {
	Client *redis.ClusterClient
}

// RedisClusterCfg 集群连接配置（与原 wrapper 保持一致）
type RedisClusterCfg struct {
	Addrs        []string
	Password     string
	PoolSize     int
	MaxRedirects int
	ReadTimeout  time.Duration
	WriteTimeout time.Duration
	IdleTimeout  time.Duration
	ReadOnly     bool
}

// ConnRedisCluster 创建 Redis 集群连接（签名与原 wrapper 一致）
func ConnRedisCluster(cfg RedisClusterCfg) (*RedisCluster, error) {
	if len(cfg.Addrs) == 0 {
		return nil, errors.New("miss redis addr config")
	}
	opt := &redis.ClusterOptions{
		Addrs:        cfg.Addrs,
		Password:     cfg.Password,
		PoolSize:     cfg.PoolSize,
		MaxRedirects: cfg.MaxRedirects,
		ReadOnly:     cfg.ReadOnly,
		ReadTimeout:  cfg.ReadTimeout,
		WriteTimeout: cfg.WriteTimeout,
		IdleTimeout:  cfg.IdleTimeout,
	}
	client := redis.NewClusterClient(opt)
	if err := client.Ping(context.Background()).Err(); err != nil {
		return nil, errors.New("failed to ping redis cluster: " + err.Error())
	}
	return &RedisCluster{Client: client}, nil
}
```

#### C3b. 实现方法（参考 API 映射表）

wrapper 内部需要处理 go-redis v6 → v8 的 API 差异：

| v6 wrapper 内部调用 | v8 wrapper 内部调用 | 备注 |
|---------------------|---------------------|------|
| `rc.Client.Get(key)` | `rc.Client.Get(ctx, key)` | 所有命令加 ctx |
| `rc.Client.HMSet(key, hash)` | `rc.Client.HSet(ctx, key, hash)` | HMSet 废弃，用 HSet |
| `rc.Client.Exists(key)` | `rc.Client.Exists(ctx, key)` | 返回值不变（int64） |
| `rc.Client.Ping()` | `rc.Client.Ping(ctx)` | |
| `rc.Client.ZAdd(key, members...)` | `rc.Client.ZAdd(ctx, key, ptrMembers...)` | Z 变 `*Z` 指针 |

> **wrapper 的方法对外签名不变**，ctx 在 wrapper 内部每个方法中独立调用 `context.Background()`（不使用包级变量，避免上下文串联）。
> 这是刻意的设计——保持调用方零改动。如果未来需要传递 ctx，可以额外新增 `XxxCtx` 方法。

#### C4. 修改初始化代码

```go
// 旧代码
import "git.dz11.com/yuba/common-util/db/redis"
var Yuba *redis.RedisCluster

func InitCache() (err error) {
    Yuba, err = redis.ConnRedisCluster(redis.RedisClusterCfg{...})
}

// 新代码（RedisCluster 和 RedisClusterCfg 现在定义在本包内）
var Yuba *RedisCluster

func InitCache() (err error) {
    Yuba, err = ConnRedisCluster(RedisClusterCfg{...})
}
```

#### C5. go.mod 清理

```bash
# 添加 go-redis v8
GOFLAGS=-mod=mod go get github.com/go-redis/redis/v8

# go mod tidy 会自动移除不再被引用的 common-util 和 go-redis v6
go mod tidy && go mod vendor
```

#### C6. 验证

```bash
go build ./...

# ★ 关键验证：确认 go-redis v6 已完全消除
# go-redis v6 的 module path 是 "github.com/go-redis/redis"（无 /v8 后缀）
grep 'go-redis/redis ' go.mod    # 应无输出
grep 'go-redis/redis ' go.sum    # 应无输出

# 确认旧 wrapper 包也已消除
grep '<old-wrapper-pkg>' go.mod  # 应无输出
```

### 路径 C 常见陷阱

| 陷阱 | 说明 | 解决方案 |
|------|------|---------|
| `HMSet` 在 v8 中废弃 | `rc.Client.HMSet()` 编译报错 | wrapper 内部改用 `rc.Client.HSet(ctx, key, hash)`，对外签名保持 `HMSet` |
| `ZAdd` 参数变指针 | v6 传 `redis.Z`，v8 需要 `*redis.Z` | wrapper 内部做 `&` 取址转换 |
| `ZRangeBy` 参数变指针 | v6 传值 `redis.ZRangeBy`，v8 需要 `*redis.ZRangeBy` | wrapper 内部做 `&` 取址转换 |
| `Exists` 返回 `*IntCmd` | v6/v8 一致，但 v8 需加 ctx | 仅加 ctx 即可 |
| `redis.Nil` 判断 | v6 和 v8 的 `redis.Nil` 值相同 | 如果 wrapper 对外暴露了 `redis.Nil`，需改为暴露 v8 的 |
| 间接依赖残留 | 旧 wrapper 包可能被项目中其他地方引用 | 全局搜索确认没有其他文件 import 旧包 |

## ctx 智能识别规则

> **核心规则：绝不能一刀切全用 `context.Background()`。逐函数检查签名。**

| 优先级 | 函数签名中有 | 使用的 ctx |
|--------|-------------|-----------|
| 1 | `ctx context.Context` | `ctx` |
| 2 | `c echo.Context` | `c.Request().Context()` |
| 3 | `c *gin.Context` | `c.Request.Context()` |
| 4 | 均无 | `context.Background()` |

```go
// ✅ 有 ctx — 直接用
func GetUser(ctx context.Context, uid int64) string {
    return redis.Weibo.RedisCluster.Get(ctx, key).Val()
}

// ✅ 有 echo.Context — 提取
func GetFeed(c echo.Context) error {
    ctx := c.Request().Context()
    return redis.Weibo.RedisCluster.Get(ctx, key).Err()
}

// ✅ 无 ctx — 用 Background
func CronJob() {
    redis.Weibo.RedisCluster.Get(context.Background(), key)
}
```

> **⚠ 红线**：函数参数有 ctx 却用了 `context.Background()`，就是 bug。

## 迁移步骤

### 步骤 1：扫描影响范围

```bash
# 统计涉及文件数
grep -rn '"github.com/go-redis/redis"' --include="*.go" | grep -v vendor | awk -F: '{print $1}' | sort -u | wc -l

# 统计直接调用 RedisCluster 的方法
grep -rn '\.RedisCluster\.' --include="*.go" | grep -v vendor | grep -v '_test.go' | sed 's/.*\.RedisCluster\.\([A-Za-z]*\).*/\1/' | sort | uniq -c | sort -rn
```

### 步骤 2：替换 import

```bash
find . -name "*.go" -not -path "./vendor/*" -exec sed -i '' \
  's|"github.com/go-redis/redis"|"github.com/go-redis/redis/v8"|g' {} +
```

### 步骤 3：改造 wrapper 层（双轨制）

见下方 [wrapper 层改造](#wrapper-层改造)。

### 步骤 4：改造业务直接调用

见下方 [业务直接调用改造](#业务直接调用改造)。

### 步骤 5：编译验证

```bash
go build ./...
go vet ./...

# 检查 ctx 使用合理性：找出所有 context.Background() 并验证其所在函数是否无 ctx 参数
grep -rn 'context.Background()' --include="*.go" | grep -v vendor | grep -v '_test.go'
```

## wrapper 层改造

### 双轨制：旧方法保持签名 + 新增 XxxCtx 方法

```go
// 旧方法保持签名不变（向后兼容，无 ctx 的调用方不受影响）
func (rc *Redis) Get(key string) string {
    strObj := rc.RedisCluster.Get(context.Background(), key)
    if err := strObj.Err(); err != nil { return "" }
    return strObj.Val()
}

// 新增带 ctx 版本（有 ctx 的调用方改用此方法）
func (rc *Redis) GetCtx(ctx context.Context, key string) string {
    strObj := rc.RedisCluster.Get(ctx, key)
    if err := strObj.Err(); err != nil { return "" }
    return strObj.Val()
}
```

### 调用方改造规则

```go
// 情况 A：函数有 ctx → 改用 XxxCtx
func GetUserInfo(ctx context.Context, uid int64) (*User, error) {
    data := redis.Weibo.GetCtx(ctx, key)
}

// 情况 B：函数有 echo.Context → 提取 ctx
func HandleGetUser(c echo.Context) error {
    ctx := c.Request().Context()
    data := redis.Weibo.GetCtx(ctx, key)
}

// 情况 C：函数无 ctx → 保持用旧方法
func CronJob() {
    data := redis.Weibo.Get(key)
}
```

## 业务直接调用改造

业务代码直接使用 `redis.XXX.RedisCluster.YYY()` 的地方：

```go
// ❌ 函数有 ctx 却用 Background
func ProcessFeed(ctx context.Context, feedID int64) {
    pipe := redis.Weibo.RedisCluster.Pipeline()
    pipe.HSet(context.Background(), key, fields)  // BUG!
    pipe.Exec(context.Background())
}

// ✅ 用函数参数中的 ctx
func ProcessFeed(ctx context.Context, feedID int64) {
    pipe := redis.Weibo.RedisCluster.Pipeline()
    pipe.HSet(ctx, key, fields)
    pipe.Expire(ctx, key, 72*time.Hour)
    pipe.Exec(ctx)
}
```

### WithContext 迁移

```go
// v6
redis.Feed.RedisCluster.WithContext(ctx).Get(key)

// v8 — WithContext 移除，ctx 直接传命令
redis.Feed.RedisCluster.Get(ctx, key)
```

## API 映射表

### 通用规则

所有命令方法第一个参数变为 `ctx context.Context`：`方法(参数...)` → `方法(ctx, 参数...)`

### String 命令

| v6 | v8 |
|----|-----|
| `Get(key)` | `Get(ctx, key)` |
| `Set(key, value, expire)` | `Set(ctx, key, value, expire)` |
| `SetNX(key, value, expire)` | `SetNX(ctx, key, value, expire)` |
| `MGet(keys...)` | `MGet(ctx, keys...)` |
| `Incr(key)` | `Incr(ctx, key)` |
| `Decr(key)` | `Decr(ctx, key)` |

### Hash 命令

| v6 | v8 | 备注 |
|----|-----|------|
| `HGet(key, field)` | `HGet(ctx, key, field)` | |
| `HGetAll(key)` | `HGetAll(ctx, key)` | |
| `HMSet(key, fields)` | `HSet(ctx, key, fields)` | **HMSet 废弃，用 HSet** |
| `HMGet(key, fields...)` | `HMGet(ctx, key, fields...)` | |
| `HSet(key, field, value)` | `HSet(ctx, key, field, value)` | v8 支持多字段 |
| `HDel(key, fields...)` | `HDel(ctx, key, fields...)` | |
| `HIncrBy(key, field, incr)` | `HIncrBy(ctx, key, field, incr)` | |

### SortedSet 命令

| v6 | v8 | 备注 |
|----|-----|------|
| `ZAdd(key, members...)` | `ZAdd(ctx, key, members...)` | ⚠️ members 变 `*Z` 指针 |
| `ZRangeByScore(key, opt)` | `ZRangeByScore(ctx, key, &opt)` | ⚠️ opt 变指针 |
| `ZRevRangeByScore(key, opt)` | `ZRevRangeByScore(ctx, key, &opt)` | ⚠️ opt 变指针 |
| 其他 ZSet 命令 | 加 ctx 即可 | |

### ZAdd 指针转换

```go
// v6: ZAdd(key, redis.Z{Score: 1, Member: "a"})
// v8: ZAdd(ctx, key, &redis.Z{Score: 1, Member: "a"})

// 批量转换辅助
func toZPtrSlice(members []redis.Z) []*redis.Z {
    ptrs := make([]*redis.Z, len(members))
    for i := range members { ptrs[i] = &members[i] }
    return ptrs
}
```

### Key / List / Set / Geo 命令

通用规则：所有方法第一个参数加 `ctx`，其他参数不变。

## Pipeline 迁移

```go
// v6
pipe := client.Pipeline()
pipe.Get(key1)
pipe.Set(key2, val, exp)
cmds, err := pipe.Exec()

// v8 — 所有命令和 Exec 都加 ctx
pipe := client.Pipeline()
pipe.Get(ctx, key1)
pipe.Set(ctx, key2, val, exp)
cmds, err := pipe.Exec(ctx)
```

结果读取方式不变：`cmd.Val()`、`cmd.Result()`、`cmd.Err()`。

## Script 迁移

```go
// 创建不变
script := redis.NewScript("lua code")

// v6
script.Run(store, []string{key}, args)
script.Eval(store, []string{key}, args)
script.EvalSha(pipe, []string{key}, args)

// v8 — 第一个参数加 ctx
script.Run(ctx, store, []string{key}, args)
script.Eval(ctx, store, []string{key}, args)
script.EvalSha(ctx, pipe, []string{key}, args)
```

## Options 迁移

### ClusterOptions 变更

| v6 字段 | v8 状态 |
|---------|---------|
| `OnNewNode` | **已移除**，用 `NewClient` 替代 |
| `OnConnect` | 签名加了 `ctx` |
| `Dialer` | v8 新增全局 Dialer，签名 `func(ctx, network, addr string) (net.Conn, error)` |
| 其他字段 | 不变 |

### DNS 刷新方案

v8 的 Dialer 每次建连传入 addr，天然支持 DNS 刷新：

```go
&redis.ClusterOptions{
    Addrs:      cfg.Addrs,
    MaxConnAge: 3 * time.Minute,
    Dialer: func(ctx context.Context, network, addr string) (net.Conn, error) {
        return net.DialTimeout(network, addr, 5*time.Second)
    },
}
```

### 使用 redisgo.StubClient 时

redisgo 内部已处理连接管理和 DNS，不需要自行配置 Dialer。直接用配置文件：

```toml
[minerva.redisgo.weibo.stub]
  [minerva.redisgo.weibo.stub.master]
    addr = "redis-master:6379"
  [minerva.redisgo.weibo.stub.slaves]
    addr = ["redis-slave1:6379", "redis-slave2:6379"]
```

## 类型变更

| 类型 | v6 vs v8 |
|------|---------|
| `redis.Z` | 字段一致，ZAdd 参数变指针 |
| `redis.ZRangeBy` | 字段一致，参数变指针 |
| `redis.GeoLocation` | 字段一致 |
| `redis.Nil` | 完全一致，`err == redis.Nil` 不变 |
| `redis.Cmd` | 一致 |

## 单元测试验证

### 编译期签名验证

通过编译期类型断言验证 wrapper 方法签名不变：

```go
func TestCompileTimeSignatureCheck(t *testing.T) {
    var rc *myredis.Redis
    if rc == nil { t.Skip("仅做编译期签名验证") }

    var _ string = rc.Get("key")                    // 旧签名不变
    var _ string = rc.GetCtx(context.Background(), "key") // 新增 ctx 版本
    var _ bool = rc.Set("key", "val", time.Minute)
    _, _ = rc.ZAdd("key", goredis.Z{Score: 1, Member: "a"})
}
```

### redis.Nil 兼容验证

```go
func TestRedisNil(t *testing.T) {
    if myredis.Nil != goredis.Nil { t.Error("Nil mismatch") }
    if string(myredis.Nil) != "redis: nil" { t.Error("Nil value wrong") }
}
```

### ctx 正确性验证（人工审核）

```bash
# 找出所有 context.Background() 位置
grep -rn 'context.Background()' --include="*.go" | grep -v vendor | grep -v '_test.go'

# 对每个位置检查：所在函数是否有 ctx 参数？
# 如果有 ctx 却用 Background() → 必须修复
```

