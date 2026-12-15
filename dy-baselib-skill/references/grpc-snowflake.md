# gRPC 雪花算法服务（snowflake）

## 概述

`snowflake` 是分布式唯一 ID 生成服务，通过 gRPC（gusty）协议访问 `wsd-live-srv-snowflake-go` 服务。
提供生成全局唯一数字 ID 和 Hash ID 的能力，常用于订单号、流水号等业务场景。

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.grpc` 关键字，定位现有配置文件

在配置文件中添加：

```toml
[minerva.grpc.snowflake]
    addr = "grpc:wsd-live-srv-snowflake-go:v1:live"
    timeout = "3s"
```

- `addr`：gRPC 服务地址，格式为 `grpc:<服务名>:<版本>:<环境>`
- `timeout`：请求超时时间

## 安装依赖

snowflake 服务的 proto 包来自 `wsd/proto` 仓库，需手动执行 `go get` 下载。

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

```go
package snowflake

import (
    "git.dz11.com/vega/minerva/client/gusty"
    snowflakepb "git.dz11.com/wsd/proto/gen/go/live/srv/snowflake"
)

type Instance struct {
    cc snowflakepb.SnowflakeServiceClient
}

func NewInstance() *Instance {
    cc := snowflakepb.NewSnowflakeServiceClient(gusty.Invoker("snowflake"))
    return &Instance{cc: cc}
}
```

**关键点：**
- `gusty.Invoker("snowflake")` 的参数对应 TOML 配置中的 `[minerva.grpc.snowflake]`
- proto 生成的 Client 接口来自 `git.dz11.com/wsd/proto/gen/go/live/srv/snowflake`

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 gRPC 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    snowflake.NewInstance,
    // ... 其他 gRPC 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    SnowflakeGrpc *snowflake.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

## 可用方法

| 方法 | 说明 | 参数 | 返回值 |
|------|------|------|--------|
| `NextID` | 获取单个全局唯一数字 ID | 无 | `uint64` |
| `NextHashId` | 获取单个全局唯一 Hash ID（字符串） | 无 | `string` |
| `BatchNextID` | 批量获取全局唯一数字 ID | count uint32 | `[]int64` |
| `BatchGetHashIDById` | 根据数字 ID 批量获取 Hash ID | ids []uint32, bid string | `map[uint32]string` |
| `BatchGetIdByHashID` | 根据 Hash ID 批量反查数字 ID | hashIds []string, bid string | `map[string]uint32` |

## 调用示例

### 1. 获取单个唯一 ID

```go
// 场景：生成订单号、流水号等需要全局唯一 ID 的场景
snowId, err := s.SnowflakeGrpc.NextID(ctx)
if err != nil {
    log.L(ctx).Error("NextID failed", zap.Error(err))
    return err
}
// snowId 为 uint64 类型的全局唯一 ID
```

### 2. 获取单个 Hash ID

```go
// 场景：需要字符串形式的唯一标识，如对外暴露的订单号
orderId, err := s.SnowflakeGrpc.NextHashId(ctx)
if err != nil {
    log.L(ctx).Error("NextHashId failed", zap.Error(err))
    return err
}
// orderId 为字符串形式的 Hash ID
```

### 3. 批量获取唯一 ID

```go
// 场景：一次性需要多个唯一 ID，如批量创建记录
ids, err := s.SnowflakeGrpc.BatchNextID(ctx, 10)
if err != nil {
    log.L(ctx).Error("BatchNextID failed", zap.Error(err))
    return err
}
// ids 为 []int64，包含 10 个唯一 ID
```

### 4. 数字 ID 与 Hash ID 互转

```go
// 场景：根据用户 UID 获取对应的 Hash ID（用于对外展示）
hashIdMap, err := s.SnowflakeGrpc.BatchGetHashIDById(ctx, []uint32{uid1, uid2}, "user")
if err != nil {
    log.L(ctx).Error("BatchGetHashIDById failed", zap.Error(err))
    return err
}
// hashIdMap[uid1] 即为 uid1 对应的 Hash ID

// 场景：根据 Hash ID 反查原始数字 ID
idMap, err := s.SnowflakeGrpc.BatchGetIdByHashID(ctx, []string{hashId1, hashId2}, "user")
if err != nil {
    log.L(ctx).Error("BatchGetIdByHashID failed", zap.Error(err))
    return err
}
// idMap[hashId1] 即为 hashId1 对应的原始数字 ID
```

## 注意事项

1. **NextID 返回值校验**：调用 `NextID` 后应检查返回的 ID 是否大于 0，避免无效 ID 进入业务逻辑
2. **bid 参数**：`BatchGetHashIDById` 和 `BatchGetIdByHashID` 的 `bid` 参数用于区分不同业务的 Hash ID 空间（如 `"user"`、`"order"` 等）
3. **错误处理**：gRPC 调用失败时应记录日志并返回业务错误，避免将底层错误直接暴露给上层
