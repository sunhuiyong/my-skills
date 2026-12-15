# CSRF 中间件（csrf）

## 概述

`csrf` 是 Minerva 框架提供的跨站请求伪造（Cross-Site Request Forgery）防护中间件，用于验证请求来源的合法性，防止恶意站点伪造用户请求。

**包路径：** `git.dz11.com/vega/minerva-contrib/middleware/csrf`

## 原理

CSRF 中间件采用 **Double Submit Cookie** 模式：
1. 服务端在用户首次访问时，通过 Cookie 下发一个随机 Token
2. 前端在发起 POST 请求时，需要从 Cookie 中读取该 Token，并作为请求参数提交
3. 服务端校验请求参数中的 Token 与 Cookie 中的 Token 是否一致
4. 校验通过后，服务端会刷新 Cookie 中的 Token（防止重放攻击）

## 安装依赖

CSRF 中间件来自 `minerva-contrib` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `minerva-contrib` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep minerva-contrib go.mod
# 输出示例：git.dz11.com/vega/minerva-contrib v1.8.9

# 使用相同版本下载
go get git.dz11.com/vega/minerva-contrib/middleware/csrf@<上面查到的版本>
# 例如：
go get git.dz11.com/vega/minerva-contrib/middleware/csrf@v1.8.9
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 依赖配置

CSRF 中间件依赖以下配置项，**根据当前运行环境在对应配置文件中添加**：

| 环境 | Cookie 名称 |
|------|-------------|
| 生产环境 | `acf_ccn` |
| 测试环境 | `dyv_csrf_cookie_name` |

> **环境选择**：服务启动时通过 `--config` 参数指定配置文件

### 生产环境配置

```toml
[auth]
  prefix = "acf_"           # Cookie 名称前缀

[csrf]
  cookie = "ccn"            # Cookie 名称（实际 Cookie = auth.prefix + csrf.cookie）
  name = "ctn"              # 请求参数名称
  expire = "7200s"          # Token 有效期（可选，默认 7200s）
```

> **实际 Cookie 名称** = `auth.prefix` + `csrf.cookie`，如 `acf_ccn`

### 测试环境配置

```toml
[auth]
  prefix = "dyv_"

[csrf]
  cookie = "csrf_cookie_name"
  name = "csrf_test_name"
  expire = "7210s"
```

> **实际 Cookie 名称** = `dyv_csrf_cookie_name`

### 配置项说明

| 配置项 | 说明 | 生产环境 | 测试环境 |
|--------|------|----------|----------|
| `auth.prefix` | Cookie 名称前缀，与 Token 中间件共用 | `acf_` | `dyv_` |
| `csrf.cookie` | CSRF Token 的 Cookie 名称后缀 | `ccn` | `csrf_cookie_name` |
| `csrf.name` | 请求中携带 CSRF Token 的参数名 | `ctn` | `csrf_test_name` |
| `csrf.expire` | Token 有效期（可选） | `7200s` | `7210s` |

---

## 初始化示例

```go
import "git.dz11.com/vega/minerva-contrib/middleware/csrf"

// 创建 CSRF 中间件实例（从配置文件读取 cookie/name 配置）
csrfMW := csrf.NewCSRF()
```

---

## 路由挂载

中间件通常封装在项目的 `Middleware` 结构体中，仅对**需要 CSRF 保护的 POST 接口**挂载：

### 方式一：定义中间件聚合结构体

```go
package util

import (
    "git.dz11.com/vega/minerva-contrib/middleware/csrf"
    "git.dz11.com/vega/minerva-contrib/middleware/token/v2"
)

type Middleware struct {
    AuthJwtMustLogin token.AuthJwt
    Csrf             csrf.CSRF
    // ...
}

// 初始化
func NewMiddleware(authClient auth.AuthClientExt) *Middleware {
    return &Middleware{
        AuthJwtMustLogin: token.NewAuthJwt(true, authClient),
        Csrf:             csrf.NewCSRF(),
    }
}
```

### 方式二：路由注册时挂载

```go
// 挂载到路由 — Web 端 POST 接口需要同时挂载 CSRF 和 Token 中间件
g := s.Group("/wgapi/audio/v1/mic")
g.POST("/joinChat", c.JoinChat, mw.Csrf, mw.AuthJwtMustLogin)
g.POST("/optMic", c.OptMic, mw.Csrf, mw.AuthJwtMustLogin)
g.POST("/cleanAll", c.CleanMic, mw.Csrf, mw.AuthJwtMustLogin)

```

---

## 使用场景

| 场景 | 是否需要 CSRF | 说明 |
|------|--------------|------|
| `/wgapi/` Web 端 POST 接口 | ✅ 需要 | 浏览器环境，存在 CSRF 风险 |
| GET 查询接口 | ❌ 不需要 | GET 请求不修改数据，无需保护 |

---

## 错误响应

当 CSRF 校验失败时，中间件返回：

```json
{
  "code": -1,
  "error": -1,
  "msg": "用户csrf token无效"
}
```

**HTTP 状态码**：200（业务错误通过响应体返回）

### 常见失败原因

| 原因 | 排查方式 |
|------|----------|
| Cookie 不存在 | 检查浏览器是否禁用 Cookie，或 Cookie 已过期 |
| Token 参数缺失 | 检查请求是否携带 `csrf.name` 参数 |
| Token 不匹配 | 检查参数值与 Cookie 值是否一致 |
| 跨域问题 | 检查请求是否携带 Cookie（credentials: 'include'） |

---

## 注意事项

1. **Cookie 属性**：CSRF Cookie 设置了 `HttpOnly=false`（允许 JS 读取）、`Secure=true`（仅 HTTPS）、`Path=/`
2. **Token 刷新**：每次校验通过后，服务端会刷新 Cookie 中的 Token，防止重放攻击
3. **Token 有效期**：默认 7200 秒（2 小时）
4. **中间件顺序**：CSRF 中间件应在 Token 中间件之前执行，确保先验证请求来源，再验证登录态
5. **首次访问**：用户首次访问时 Cookie 不存在，需要先调用一个不需要 CSRF 的接口（如 GET 接口）让服务端下发 Cookie
