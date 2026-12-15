# 本地缓存（xfreecache）

## 概述

`xfreecache` 是基于 [freecache](https://github.com/coocood/freecache) 的本地内存缓存库，由 Jupiter 框架封装，提供泛型类型安全的缓存 API，支持自动序列化/反序列化、miss 回源、批量操作和 Prometheus metric 上报。

**包路径：** `github.com/douyu/jupiter/pkg/cache/xfreecache/v2`

## 依赖配置

在 TOML 配置文件中添加缓存配置：

```toml
[jupiter.cache]
  size = "256MB"                    # 全局缓存容量（所有实例共享）

  [jupiter.cache.<name>]            # <name> 由用户自定义，需与代码中 StdNew("<name>") 一致
    expire = "10s"                 # 缓存过期时间
    disableMetric = false           # 是否关闭 metric 上报（默认 false = 开启）
```

> **`<name>` 由用户根据业务自行命名**，例如 `gameActConfig`、`userOpenId`、`roomList` 等，只需保证与代码中 `xfreecache.StdNew[K, V]("<name>")` 的参数一致即可。可定义多个实例，每个实例独立配置 `expire`。

### 配置说明

| 配置项 | 层级 | 类型 | 说明 | 默认值 |
|--------|------|------|------|--------|
| `jupiter.cache.size` | 全局 | string | 缓存总容量，所有实例共享同一块内存 | `256MB` |
| `jupiter.cache.<name>.expire` | 实例 | duration | 缓存过期时间 | `10s`（**必填**，为 0 会 panic） |
| `jupiter.cache.<name>.disableMetric` | 实例 | bool | 关闭 Prometheus metric 上报 | `false` |

**容量限制：** 最小 512KB，最大 8GB，超出范围自动降级为 256MB。

**size 支持的单位：** `KB`、`MB`、`GB`

---

## 安装依赖

`xfreecache` 来自 `github.com/douyu/jupiter` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `douyu/jupiter` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep douyu/jupiter go.mod
# 输出示例：github.com/douyu/jupiter v0.11.21

# 使用相同版本下载
go get github.com/douyu/jupiter/pkg/cache/xfreecache/v2@<上面查到的版本>
# 例如：
go get github.com/douyu/jupiter/pkg/cache/xfreecache/v2@v0.11.21
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 初始化

### 方式一：StdNew — 从配置文件读取（推荐）

```go
import (
    "github.com/douyu/jupiter/pkg/cache"
    "github.com/douyu/jupiter/pkg/cache/xfreecache/v2"
)

// name 对应配置文件中 [jupiter.cache.<name>]
localCache := xfreecache.StdNew[string, *UserInfo]("userInfo")
```

`StdNew` 流程：
1. 读取 `jupiter.cache.<name>` 配置段获取 `expire`、`disableMetric`
2. 读取 `jupiter.cache.size` 初始化全局 freecache 实例（仅首次，所有缓存共享）
3. 返回泛型 `*cache.Cache[K, V]`

### 方式二：New — 手动构建配置

```go
config := &xfreecache.Config{
    Expire:        5 * time.Minute,
    DisableMetric: false,
    Name:          "myCache",
}
localCache := xfreecache.New[string, int](config)
```

---

## 声明方式

缓存实例声明为 `*cache.Cache[K, V]` 字段，放在**实际使用缓存的结构体**中，在构造函数里通过 `StdNew` 初始化。具体放置位置根据业务场景决定：

- 缓存与 Redis 配合做二级缓存 → 放在 Redis `Instance` 结构体中
- 缓存 RPC/DB 调用结果 → 放在 Service 结构体中
- 其他场景 → 放在最贴近数据消费方的结构体中

```go
type YourStruct struct {
    // ... 其他字段
    xxxCache *cache.Cache[K, V]  // K、V 根据业务数据类型确定
}

func NewYourStruct(/* deps */) *YourStruct {
    return &YourStruct{
        // ... 其他初始化
        xxxCache: xfreecache.StdNew[K, V]("<name>"),  // <name> 与 TOML 配置一致
    }
}
```

> 本地缓存实例在构造函数中直接初始化，**无需 Wire 注册**。

---

## API

### 单值操作

#### `GetAndSetCacheData` — 读缓存，miss 时回源并写入（最常用）

```go
// key: 缓存 key 前缀
// id:  缓存 key 后缀（最终 key = "key:id"）
// fn:  缓存未命中时的回源函数
value, err := localCache.GetAndSetCacheData("cacheKey", actAlias, func() (*Config, error) {
    // 回源：从 Redis / DB / RPC 获取数据
    return fetchFromRedis(ctx, actAlias)
})
```

#### `GetCacheValue` — 仅读缓存（不回源）

```go
value := localCache.GetCacheValue("cacheKey", id)
```

#### `SetCacheValue` — 仅写缓存

```go
err := localCache.SetCacheValue("cacheKey", id, func() (*Config, error) {
    return fetchFromRedis(ctx, id)
})
```

### 批量操作（Map）

#### `GetAndSetCacheMap` — 批量读缓存，miss 的 id 回源并写入

```go
// ids:  要查询的 id 列表
// fn:   未命中 id 的回源函数，入参为 miss 的 id 列表
resultMap, err := localCache.GetAndSetCacheMap("cacheKey", ids, func(missIds []uint32) (map[uint32]*Info, error) {
    return batchFetchFromDB(ctx, missIds)
})
```

#### `GetCacheMap` — 批量仅读缓存

```go
resultMap := localCache.GetCacheMap("cacheKey", ids)
```

#### `SetCacheMap` — 批量仅写缓存

```go
err := localCache.SetCacheMap("cacheKey", ids, func(ids []uint32) (map[uint32]*Info, error) {
    return batchFetchFromDB(ctx, ids)
})
```

---

## 完整使用示例

### 示例 1：Redis + 本地缓存二级缓存

```go
// init.go
type Instance struct {
    redisClient    *redisgo.StubClient
    configCache    *cache.Cache[string, *TxGameActConfig]
}

func NewInstance() *Instance {
    return &Instance{
        redisClient: redisgo.InvokerStub("gameActConfig"),
        configCache: xfreecache.StdNew[string, *TxGameActConfig]("gameActConfig"),
    }
}

// 业务方法：优先读本地缓存 → miss 时从 Redis 回源
func (i *Instance) GetConfig(ctx context.Context, actAlias string) (*TxGameActConfig, error) {
    return i.configCache.GetAndSetCacheData("local:config", actAlias, func() (*TxGameActConfig, error) {
        // 回源：从 Redis 读取
        data, err := i.redisClient.CmdOnSlave().HGet(ctx, "config:key", actAlias).Bytes()
        if err != nil {
            return nil, err
        }
        var config TxGameActConfig
        if err := json.Unmarshal(data, &config); err != nil {
            return nil, err
        }
        return &config, nil
    })
}
```

### 示例 2：RPC 结果缓存

```go
type Service struct {
    opts        *Options
    openIdCache *cache.Cache[string, string]
}

func NewInstance(opts *Options) *Service {
    return &Service{
        opts:        opts,
        openIdCache: xfreecache.StdNew[string, string]("openIdCache"),
    }
}

func (s *Service) GetOpenId(ctx context.Context, uid uint32) (string, error) {
    return s.openIdCache.GetAndSetCacheData("openId", strconv.FormatUint(uint64(uid), 10), func() (string, error) {
        // 回源：调用 RPC
        return s.opts.Oauth2Dyrpc.GetOpenId(ctx, uid)
    })
}
```

---

## 泛型参数说明

```go
*cache.Cache[K, V]
```

| 参数 | 约束 | 说明 |
|------|------|------|
| K | `comparable` | 缓存 key 的后缀类型（与 key 前缀拼接为 `key:id`） |
| V | `any` | 缓存值类型，自动通过 JSON 序列化/反序列化 |

**常见类型组合：**

| K | V | 场景 |
|---|---|------|
| `string` | `string` | OpenId 缓存 |
| `string` | `*Config` | 配置结构体缓存 |
| `string` | `[]uint32` | 列表缓存 |
| `uint32` | `*UserInfo` | 用户信息缓存 |

---

## 注意事项

1. **expire 必填**：`expire` 为 0 会触发 panic，配置文件中必须显式设置
2. **全局共享内存**：所有 `StdNew` 创建的实例共享同一块 freecache 内存（由 `jupiter.cache.size` 控制），注意控制总容量
3. **单条数据大小限制**：单条缓存数据不能超过缓存总容量的 1/1024（如 256MB 总容量时单条最大约 256KB）
4. **序列化方式**：值通过 JSON 序列化存储，确保 V 类型支持 `json.Marshal` / `json.Unmarshal`
5. **零值过滤**：`GetCacheMapOrigin` 会过滤反序列化后等于零值的数据，避免缓存穿透
6. **无需 Wire 注册**：本地缓存实例在结构体内直接初始化，不走 Wire ProviderSet
