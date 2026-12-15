# JWT Token 校验中间件（token/v2）

## 概述

`token/v2` 是 Minerva 框架提供的用户登录态校验中间件，基于 JWT Token 实现，支持两种校验强度（强校验/弱校验）。

**包路径：** `git.dz11.com/vega/minerva-contrib/middleware/token/v2`

## 安装依赖

Token 中间件来自 `minerva-contrib` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `minerva-contrib` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep minerva-contrib go.mod
# 输出示例：git.dz11.com/vega/minerva-contrib v1.8.9

# 使用相同版本下载
go get git.dz11.com/vega/minerva-contrib/middleware/token/v2@<上面查到的版本>
# 例如：
go get git.dz11.com/vega/minerva-contrib/middleware/token/v2@v1.8.9
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 依赖配置

Token 中间件的**强校验**模式需要通过 dyRPC 调用 auth 服务验证 Token 有效性，因此依赖以下配置：

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.dyrpc` 关键字，定位现有配置文件（通常为`config/*.toml`）

### 1. dyRPC 全局配置

```toml
[minerva.dyrpc]
    [minerva.dyrpc.etcd]
        addrs=[
            "etcd-cpp-live1.pub.unp.oyw:24800",
            "etcd-cpp-live2.pub.unp.oyw:24801",
            "etcd-cpp-live3.pub.unp.oyw:24802",
        ]
        headerTimeout="5s"
        registerTTL="10s"
    [minerva.dyrpc.puller]
        addrs=[
            "etcd-cpp-live1.pub.unp.oyw:24800",
            "etcd-cpp-live2.pub.unp.oyw:24801",
            "etcd-cpp-live3.pub.unp.oyw:24802",
        ]
```

### 2. auth 服务配置

```toml
[minerva.dyrpc.auth]
    groupid = 140000
    timeout = "2s"
```

### 3. 依赖的 proto 包

```
git.dz11.com/wsd/proto/gen/go/cpp/dy/auth      # AuthClient 接口
git.dz11.com/wsd/proto/gen/go/cpp/dy/authmsg    # 请求/响应消息
```

---

## 强校验 vs 弱校验

| 维度 | 弱校验（mustLogin=false） | 强校验（mustLogin=true） |
|------|--------------------------|------------------------|
| Token 不存在 | 放行，uid=0 | 返回错误（error=901） |
| Token 解析失败 | 放行，uid=0 | 返回错误（error=902） |
| Token 解析成功 | 写入 uid 到 ctx，不验证有效性 | 调用 auth 服务验证 Token 有效性 |
| auth 服务验证失败 | — | 返回错误（error=902） |
| 用户信息写入 ctx | 仅 uid | uid + 完整用户信息 |
| 适用场景 | 非登录用户也可访问（登录用户有增强体验） | 必须登录才能操作 |

### 错误码

| error | 含义 | msg |
|-------|------|-----|
| 901 | Token 不存在 | 请提供 token |
| 902 | Token 过期/无效 | 登录信息已过期，请重新登录 |

---

## JWT Token

**类型：** `AuthJwt`
**Token 来源：** HTTP Header `Live-Jwt-Payload`（由网关透传）
**适用端：** 移动端接口（mgapi）、Web 端接口（wgapi）

```go
import (
    token "git.dz11.com/vega/minerva-contrib/middleware/token/v2"
    "git.dz11.com/vega/minerva/client/dyrpc"
    "git.dz11.com/wsd/proto/gen/go/cpp/dy/auth"
)

authClient := auth.NewAuthClientExt(dyrpc.Invoker("auth").Meta())

// 弱校验：仅解析 JWT payload 获取 uid，不验证有效性
jwtNoMustLogin := token.NewAuthJwt(false, authClient)

// 强校验：解析 JWT payload + 调用 auth 服务验证 shortToken
jwtMustLogin := token.NewAuthJwt(true, authClient)
```

**JWT Payload 结构：**

```json
{
  "uid": 12345,
  "ct": 1,
  "ltkid": 100,
  "biz": 1,
  "stk": "short_token_string",
  "aud": ["dy"],
  "sub": "st",
  "exp": 1700000000
}
```

**校验流程：**
1. 从 Header `Live-Jwt-Payload` 读取 JSON payload
2. 解析为 `ShortTokenClaims`，校验 `aud`（必须包含 `dy`）、`sub`（必须为 `st`）、`exp`（过期时间）
3. 弱校验：写入 uid 到 ctx，结束
4. 强校验：额外调用 `auth.LoginAuthByShorttoken` 验证 shortToken 有效性，成功后写入完整用户信息到 ctx

---

## 初始化

> **路径自动识别：** 在项目中搜索 `token.NewAuthJwt` 或 `NewAuthJwt`，定位现有 Token 中间件初始化位置（通常在 `internal/*/server/` 下）

```go
import (
    token "git.dz11.com/vega/minerva-contrib/middleware/token/v2"
    "git.dz11.com/vega/minerva/client/dyrpc"
    "git.dz11.com/wsd/proto/gen/go/cpp/dy/auth"
)

// 创建 auth dyRPC 客户端
authClient := auth.NewAuthClientExt(dyrpc.Invoker("auth").Meta())

// 创建中间件实例
jwtNoMustLogin := token.NewAuthJwt(false, authClient)  // 弱校验
jwtMustLogin := token.NewAuthJwt(true, authClient)     // 强校验
```

## 路由挂载

```go
// 必须登录的接口 — 强校验
g.POST("/settings", handler, jwtMustLogin)

// 可选登录的接口 — 弱校验（未登录也能访问，登录用户有增强功能）
g.GET("/publicInfo", handler, jwtNoMustLogin)

// 内部接口（innerapi） — 不挂载 Token 中间件
g.GET("/internal/data", handler)
```

## 从 Context 获取用户信息

```go
import token "git.dz11.com/vega/minerva-contrib/middleware/token/v2"

// 获取 uid（弱校验和强校验都可用）
uid := token.UIDFromContext(ctx)

// 获取完整用户信息（仅强校验后可用）
userInfo := token.UserInfoFromContext(ctx)
userInfo.GetUid()
userInfo.GetNickname()
// ...
```

## 熔断保护

Token 强校验通过 `hystrix` 熔断器保护 auth 服务调用：
- 熔断器名称：`login_auth_by_shorttoken`
- 熔断降级策略：直接返回 Token 中解析的 uid（不阻断请求）

## 注意事项

1. **弱校验不验证 Token 有效性**：仅从 Token 中解析 uid，不调用 auth 服务，适用于"非登录用户也可访问"的场景
2. **强校验依赖 auth dyRPC**：确保 `[minerva.dyrpc.auth]` 配置正确，否则所有强校验请求会熔断降级
