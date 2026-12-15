# gRPC 房间信息服务（roombase）

## 概述

`roombase` 是房间基础信息查询服务，通过 gRPC（gusty）协议访问 `wsd-live-srv-roombase-go` 服务。
提供按房间号（rid）或用户 UID 批量查询房间信息的能力。

> **⚠️ 强制要求：本服务必须包含 xfreecache 本地缓存。** 生成代码时，`Instance` 结构体必须包含 `roomCache` 和 `roomCacheByUid` 字段，`NewInstance()` 必须初始化这两个缓存，配置文件必须包含 `[jupiter.cache]` 段。不得省略缓存相关代码，不得跟随项目中已有的无缓存 gRPC 客户端模式。

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.grpc` 关键字，定位现有配置文件

在配置文件中添加（**所有配置项均为必选**）：

```toml
# 【必选】gRPC 连接配置
[minerva.grpc.roombase]
    addr = "grpc:wsd-live-srv-roombase-go:v1:live"
    timeout = "3s"

# 【必选】本地缓存配置 — 不得省略
[jupiter.cache]
  size = "256MB"

  [jupiter.cache.roomInfo]
    expire = "10s"              # 按 rid 查询的房间信息缓存 60 秒

  [jupiter.cache.roomInfoByUid]
    expire = "10s"              # 按 uid 查询的房间信息缓存 60 秒
```

| 配置项 | 必选 | 说明 |
|--------|------|------|
| `minerva.grpc.roombase.addr` | ✅ | gRPC 服务地址，格式为 `grpc:<服务名>:<版本>:<环境>` |
| `minerva.grpc.roombase.timeout` | ✅ | 请求超时时间 |
| `jupiter.cache.size` | ✅ | 本地缓存全局容量（所有实例共享） |
| `jupiter.cache.roomInfo.expire` | ✅ | 按 rid 查询的缓存过期时间 |
| `jupiter.cache.roomInfoByUid.expire` | ✅ | 按 uid 查询的缓存过期时间 |

## 安装依赖

roombase 服务的 proto 包来自 `wsd/proto` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `wsd/proto` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep wsd/proto go.mod
# 输出示例：git.dz11.com/wsd/proto v0.0.0-20260525030528-38e099bd0297

# 使用相同版本下载
go get git.dz11.com/wsd/proto@<上面查到的版本>
# 例如：
go get git.dz11.com/wsd/proto@v0.0.0-20260525030528-38e099bd0297
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 初始化

> **路径自动识别：** 在当前项目中搜索包含 `gusty.Invoker` 调用的 Go 包，即为 gRPC 客户端所在目录。

> **⚠️ 生成规则：** 以下代码块为完整模板，生成时**必须完整复制**，不得省略 xfreecache 相关的 import、字段和初始化。即使项目中已有的 gRPC 客户端没有使用 xfreecache，roombase 也必须包含。如果项目 `go.mod` 中没有 `github.com/douyu/jupiter`，需先执行 `go get github.com/douyu/jupiter/pkg/cache/xfreecache/v2` 引入依赖。

```go
package roombase

import (
    "context"
    "errors"
    "fmt"
    "sync"

    "github.com/douyu/jupiter/pkg/cache"
    "github.com/douyu/jupiter/pkg/cache/xfreecache/v2"
    "github.com/samber/lo"

    "git.dz11.com/vega/minerva/client/gusty/v2"
    proombase "git.dz11.com/wsd/proto/gen/go/live/srv/roombase"
)

type Instance struct {
    ccBase         proombase.RoomBaseClient
    roomCache      *cache.Cache[uint32, *proombase.CommonInfo] // rid -> CommonInfo 本地缓存
    roomCacheByUid *cache.Cache[uint32, *proombase.CommonInfo] // uid -> CommonInfo 本地缓存
}

func NewInstance() *Instance {
    return &Instance{
        // 通过 gusty.Invoker 创建 gRPC 连接，key 对应配置中 [minerva.grpc.roombase]
        ccBase:         proombase.NewRoomBaseClient(gusty.Invoker("roombase")),
        roomCache:      xfreecache.StdNew[uint32, *proombase.CommonInfo]("roomInfo"),
        roomCacheByUid: xfreecache.StdNew[uint32, *proombase.CommonInfo]("roomInfoByUid"),
    }
}

// GetCommonInfoByRidWithCache 查询单个房间 CommonInfo，优先读本地缓存
func (i *Instance) GetCommonInfoByRidWithCache(ctx context.Context, rid uint32) (*proombase.CommonInfo, error) {
    return i.roomCache.GetAndSetCacheData(
        "roomInfo",
        rid,
        func() (*proombase.CommonInfo, error) {
            // 缓存 miss 时回源 gRPC
            roomMap, err := i.BatchCommonInfoByRids(ctx, []uint32{rid})
            if err != nil {
                return nil, err
            }
            if info, ok := roomMap[rid]; ok {
                return info, nil
            }
            return nil, errors.New("房间不存在")
        },
    )
}

// BatchCommonInfoByRidsWithCache 批量查询，先查缓存再回源
func (i *Instance) BatchCommonInfoByRidsWithCache(ctx context.Context, rids []uint32) (map[uint32]*proombase.CommonInfo, error) {
    return i.roomCache.GetAndSetCacheMap(
        "roomInfo",
        rids,
        func(missRids []uint32) (map[uint32]*proombase.CommonInfo, error) {
            // 仅对 miss 的 rid 回源
            return i.BatchCommonInfoByRids(ctx, missRids)
        },
    )
}

// GetCommonInfoByUidWithCache 按 UID 查询单个房间 CommonInfo，优先读本地缓存
func (i *Instance) GetCommonInfoByUidWithCache(ctx context.Context, uid uint32) (*proombase.CommonInfo, error) {
    return i.roomCacheByUid.GetAndSetCacheData(
        "roomInfoByUid",
        uid,
        func() (*proombase.CommonInfo, error) {
            // 缓存 miss 时回源 gRPC
            roomMap, err := i.BatchCommonInfoByUids(ctx, []uint32{uid})
            if err != nil {
                return nil, err
            }
            if info, ok := roomMap[uid]; ok {
                return info, nil
            }
            return nil, errors.New("房间不存在")
        },
    )
}

// BatchCommonInfoByUidsWithCache 按 UID 批量查询，先查缓存再回源
func (i *Instance) BatchCommonInfoByUidsWithCache(ctx context.Context, uids []uint32) (map[uint32]*proombase.CommonInfo, error) {
    return i.roomCacheByUid.GetAndSetCacheMap(
        "roomInfoByUid",
        uids,
        func(missUids []uint32) (map[uint32]*proombase.CommonInfo, error) {
            // 仅对 miss 的 uid 回源
            return i.BatchCommonInfoByUids(ctx, missUids)
        },
    )
}

// BatchCommonInfoByRids 按房间号批量查询 CommonInfo（无缓存，直接 gRPC）
func (i *Instance) BatchCommonInfoByRids(ctx context.Context, rids []uint32) (ret map[uint32]*proombase.CommonInfo, err error) {
    rids = lo.Uniq(rids)
    ret = make(map[uint32]*proombase.CommonInfo)
    if len(rids) <= 0 || len(rids) > 100 {
        err = errors.New("rids param")
        return
    }
    res, err := i.ccBase.BatchCommonInfoV1(ctx, &proombase.BatchInfoReq{
        Rids:   rids,
        Uids:   []uint32{},
        Fields: 1<<28 - 1,
    })
    if err != nil {
        return
    }
    ret = res.GetList()
    return
}

// BatchCommonInfoByUids 按 UID 批量查询 CommonInfo（无缓存，直接 gRPC）
func (i *Instance) BatchCommonInfoByUids(ctx context.Context, uids []uint32) (ret map[uint32]*proombase.CommonInfo, err error) {
    uids = lo.Uniq(uids)
    ret = make(map[uint32]*proombase.CommonInfo)
    if len(uids) <= 0 || len(uids) > 100 {
        err = errors.New("uids param")
        return
    }
    res, err := i.ccBase.BatchCommonInfoV1(ctx, &proombase.BatchInfoReq{
        Rids:   []uint32{},
        Uids:   uids,
        Fields: 1<<28 - 1,
    })
    if err != nil {
        return
    }
    ret = res.GetList()
    return
}

// BatchCommonInfoByRidsWithNum 大批量按房间号并发查询（支持超过 100 个），自动分片
func (i *Instance) BatchCommonInfoByRidsWithNum(ctx context.Context,
    rids []uint32, num int,
    source func(ctx context.Context, rids []uint32) (map[uint32]*proombase.CommonInfo, error),
) (ret map[uint32]*proombase.CommonInfo, err error) {
    rids = lo.Uniq(rids)
    ret = make(map[uint32]*proombase.CommonInfo, len(rids))
    if len(rids) == 0 {
        err = errors.New("not rids")
        return
    }
    mu := sync.Mutex{}
    wg := sync.WaitGroup{}
    ridsGroup := lo.Chunk(rids, num)
    for _, tmpRids := range ridsGroup {
        wg.Add(1)
        go func(tmpRids []uint32) {
            defer wg.Done()
            res, err := source(ctx, tmpRids)
            if err != nil {
                return
            }
            mu.Lock()
            for k, v := range res {
                ret[k] = v
            }
            mu.Unlock()
        }(tmpRids)
    }
    wg.Wait()
    return
}


// GetAllInfoByRid 按需获取单个房间的 AllInfo（字段掩码控制）
func (i *Instance) GetAllInfoByRid(ctx context.Context, rid uint32) (*proombase.AllInfo, error) {
    res, err := i.ccBase.GetAllInfoV1(ctx, &proombase.GetInfoReq{
        Rid:    rid,
        Fields: 1<<28 - 1,
    })
    if err != nil {
        return nil, err
    }
    if res.GetInfo() == nil {
        return nil, fmt.Errorf("roombase GetAllInfoV1 returned empty info for rid=%d", rid)
    }
    return res.GetInfo(), nil
}

// GetCommonInfoByRid 获取单个房间的 CommonInfo（无缓存）
func (i *Instance) GetCommonInfoByRid(ctx context.Context, rid uint32) (*proombase.CommonInfo, error) {
    result, err := i.BatchCommonInfoByRids(ctx, []uint32{rid})
    if err != nil {
        return nil, err
    }
    info, ok := result[rid]
    if !ok || info == nil {
        return nil, fmt.Errorf("roombase CommonInfo not found for rid=%d", rid)
    }
    return info, nil
}

// GetCommonInfoByUid 获取单个房间的 CommonInfo（无缓存，按 UID）
func (i *Instance) GetCommonInfoByUid(ctx context.Context, uid uint32) (*proombase.CommonInfo, error) {
    result, err := i.BatchCommonInfoByUids(ctx, []uint32{uid})
    if err != nil {
        return nil, err
    }
    info, ok := result[uid]
    if !ok || info == nil {
        return nil, nil
    }
    return info, nil
}

// BatchCommonInfoByUidsWithNum 大批量按 UID 并发查询（支持超过 100 个），自动分片
func (i *Instance) BatchCommonInfoByUidsWithNum(ctx context.Context,
    uids []uint32, num int,
    source func(ctx context.Context, uids []uint32) (map[uint32]*proombase.CommonInfo, error),
) (ret map[uint32]*proombase.CommonInfo, err error) {
    uids = lo.Uniq(uids)
    ret = make(map[uint32]*proombase.CommonInfo, len(uids))
    if len(uids) == 0 {
        err = errors.New("not uids")
        return
    }
    mu := sync.Mutex{}
    wg := sync.WaitGroup{}
    uidsGroup := lo.Chunk(uids, num)
    for _, tmpUids := range uidsGroup {
        wg.Add(1)
        go func(tmpUids []uint32) {
            defer wg.Done()
            res, err := source(ctx, tmpUids)
            if err != nil {
                return
            }
            mu.Lock()
            for k, v := range res {
                ret[k] = v
            }
            mu.Unlock()
        }(tmpUids)
    }
    wg.Wait()
    return
}
```

**关键点：**
- `gusty.Invoker("roombase")` 的参数对应 TOML 配置中的 `[minerva.grpc.roombase]`
- proto 生成的 Client 接口来自 `git.dz11.com/wsd/proto/gen/go/live/srv/roombase`
- `roomCache` 使用 xfreecache 本地缓存，配置对应 `[jupiter.cache.roomInfo]`
- `roomCacheByUid` 使用 xfreecache 本地缓存，配置对应 `[jupiter.cache.roomInfoByUid]`
- `WithCache` 后缀方法内置缓存回源逻辑，业务方直接调用即可（支持按 rid 和按 uid 两种维度）

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 gRPC 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    roombase.NewInstance,
    // ... 其他 gRPC 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    RoomBaseGrpc *roombase.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

## 可用方法

| 方法 | 说明 | 参数限制 | 内置 | 缓存 |
|------|------|----------|------|------|
| `GetCommonInfoByRidWithCache` | 按 rid 查询单个房间 CommonInfo（**推荐**） | 单个 rid | ✅ | ✅ |
| `BatchCommonInfoByRidsWithCache` | 按 rid 批量查询 CommonInfo（**推荐**） | rids ≤ 100 | ✅ | ✅ |
| `GetCommonInfoByUidWithCache` | 按 uid 查询单个房间 CommonInfo（**推荐**） | 单个 uid | ✅ | ✅ |
| `BatchCommonInfoByUidsWithCache` | 按 uid 批量查询 CommonInfo（**推荐**） | uids ≤ 100 | ✅ | ✅ |
| `GetCommonInfoByRid` | 按 rid 查询单个房间 CommonInfo | 单个 rid | ✅ | — |
| `GetCommonInfoByUid` | 按 uid 查询单个房间 CommonInfo | 单个 uid | ✅ | — |
| `BatchCommonInfoByRids` | 按房间号批量查询 CommonInfo | rids ≤ 100 | ✅ | — |
| `BatchCommonInfoByUids` | 按 UID 批量查询 CommonInfo | uids ≤ 100 | ✅ | — |
| `BatchCommonInfoByRidsWithNum` | 按房间号并发批量查询（支持超过 100 个） | 自动分片 | ✅ | — |
| `BatchCommonInfoByUidsWithNum` | 按 UID 并发批量查询（支持超过 100 个） | 自动分片 | ✅ | — |
| `GetAllInfoByRid` | 获取单个房间的 AllInfo（按需字段掩码） | 单个 rid | ✅ | — |

> 所有方法均已内置实现。推荐优先使用 `WithCache` 后缀方法（自带 xfreecache 本地缓存）。无缓存方法仅在明确不需要缓存时使用。

## 调用示例

### 1. 查询单个房间信息（推荐，带缓存）

```go
// 场景：查询单个房间信息，优先读本地缓存
roomInfo, err := i.RoomBaseGrpc.GetCommonInfoByRidWithCache(ctx, rid)
if err != nil {
    log.L(ctx).Error("GetCommonInfoByRidWithCache failed", zap.Error(err))
    return nil, err
}
// 使用 roomInfo.GetRoomShowType() / roomInfo.GetOwnerUID() 等
```

### 2. 批量查询房间信息（推荐，带缓存）

```go
// 场景：批量查询房间信息，先查缓存再回源，仅对 miss 的 rid 发起 gRPC
roomMap, err := i.RoomBaseGrpc.BatchCommonInfoByRidsWithCache(ctx, ridList)
if err != nil {
    log.L(ctx).Error("BatchCommonInfoByRidsWithCache failed", zap.Error(err))
    return nil, err
}
for rid, info := range roomMap {
    // info.GetRoomShowType() / info.GetOwnerUID() 等
}
```

### 3. 按 UID 查询单个房间信息（推荐，带缓存）

```go
// 场景：根据主播 UID 查询房间信息，优先读本地缓存
roomInfo, err := i.RoomBaseGrpc.GetCommonInfoByUidWithCache(ctx, uid)
if err != nil {
    log.L(ctx).Error("GetCommonInfoByUidWithCache failed", zap.Error(err))
    return nil, err
}
// 使用 roomInfo.GetRid() / roomInfo.GetRoomShowType() 等
```

### 4. 按 UID 批量查询房间信息（推荐，带缓存）

```go
// 场景：批量按 UID 查询房间信息，先查缓存再回源，仅对 miss 的 uid 发起 gRPC
roomMap, err := i.RoomBaseGrpc.BatchCommonInfoByUidsWithCache(ctx, uidList)
if err != nil {
    log.L(ctx).Error("BatchCommonInfoByUidsWithCache failed", zap.Error(err))
    return nil, err
}
for uid, info := range roomMap {
    // info.GetRid() / info.GetRoomShowType() 等
}
```

### 5. 批量查询房间信息（无缓存）

```go
// 场景：不需要缓存，直接 gRPC 查询
roomMap, err := i.RoomBaseGrpc.BatchCommonInfoByRids(ctx, []uint32{rid})
if err != nil {
    log.L(ctx).Error("BatchCommonInfoByRids failed", zap.Error(err))
    return nil, err
}
roomInfo, ok := roomMap[rid]
if !ok || roomInfo == nil {
    return nil, errors.New("房间信息不存在")
}
// 使用 roomInfo.GetRoomShowType() / roomInfo.GetOwnerUID() 等
```

### 6. 大批量并发查询（超过 100 个房间号）

```go
// 自动按 num 分片并发请求，超过 100 个 rid 时使用
roomInfos, err := i.RoomBaseGrpc.BatchCommonInfoByRidsWithNum(
    ctx,
    lo.Uniq(ridList),
    100,  // 每批数量
    i.RoomBaseGrpc.BatchCommonInfoByRids,  // 数据源函数
)
```

### 7. 获取单个房间的 AllInfo（按需字段掩码）

```go
// 仅请求 RoomName + Cid2 + OwnerUid + ShowDetails 字段
allInfo, err := i.RoomBaseGrpc.GetAllInfoByRid(ctx, rid)
if err != nil {
    return nil, err
}
// allInfo.GetRoomName(), allInfo.GetShowDetails() 等
```


## 本地缓存说明

本地缓存默认内置，基于 xfreecache（Jupiter 框架封装的 freecache）。缓存方法（`WithCache` 后缀）已在初始化代码中包含，无需额外配置。

- 缓存过期时间通过 `[jupiter.cache.roomInfo].expire`（rid 维度）和 `[jupiter.cache.roomInfoByUid].expire`（uid 维度）配置，默认 10 秒
- 缓存容量通过 `[jupiter.cache].size` 配置，默认 256MB（所有缓存实例共享）
- 更多 xfreecache 用法详见 [local-xfreecache.md](./local-xfreecache.md)

## 注意事项

1. **参数数量限制**：单次请求 rids/uids 不能超过 100，超过需使用 `WithNum` 系列方法自动分片
2. **proto 引用**：`proombase "git.dz11.com/wsd/proto/gen/go/live/srv/roombase"` — 返回值均为 proto 生成的结构体
3. **缓存依赖**：本地缓存依赖 `github.com/douyu/jupiter/pkg/cache/xfreecache/v2`，需确保项目 `go.mod` 中已包含 `github.com/douyu/jupiter`
