# CDN 缓存中间件（cdncache）

## 概述

`cdncache` 是 Minerva 框架提供的 HTTP 响应缓存控制中间件，通过设置 `Cache-Control` 等 Header 控制 CDN 和浏览器缓存行为。

**包路径：** `git.dz11.com/vega/minerva-contrib/middleware/cdncache`

## 安装依赖

CDN 缓存中间件来自 `minerva-contrib` 仓库，需手动执行 `go get` 下载。

**版本号以当前项目 `go.mod` 中 `minerva-contrib` 的版本为准**，例如：

```bash
# 先查看当前项目 go.mod 中的版本
grep minerva-contrib go.mod
# 输出示例：git.dz11.com/vega/minerva-contrib v1.8.9

# 使用相同版本下载
go get git.dz11.com/vega/minerva-contrib/middleware/cdncache@<上面查到的版本>
# 例如：
go get git.dz11.com/vega/minerva-contrib/middleware/cdncache@v1.8.9
```

如果项目使用 vendor 模式，还需同步到 vendor 目录：

```bash
go mod vendor
```

## 依赖

无额外配置依赖，仅需引入包即可使用。

```go
import "git.dz11.com/vega/minerva-contrib/middleware/cdncache"
```

## API

### `cdncache.New(isCache bool, maxAge int) Cache`

| 参数 | 类型 | 说明 |
|------|------|------|
| isCache | bool | `true` = 启用缓存，`false` = 禁用缓存 |
| maxAge | int | 缓存最大时间（秒），`≤ 0` 时默认 60 秒 |

### 行为

| isCache | 设置的 Header |
|---------|--------------|
| `true` | `Cache-Control: max-age=<maxAge>` |
| `false` | `Cache-Control: no-store, no-cache, must-revalidate` + `Expires: Thu, 19 Nov 1981 08:52:00 GMT` + `Pragma: no-cache` |

## 初始化示例

```go
import "git.dz11.com/vega/minerva-contrib/middleware/cdncache"

// 启用缓存，30 秒过期
cdn := cdncache.New(true, 30)

// 禁用缓存
cdnNoCache := cdncache.New(false, 0)
```

## 路由挂载

中间件通常封装在项目的 `Middleware` 结构体中，路由注册时按需传入：

```go
// 定义中间件聚合结构体
type Middleware struct {
    CdnCache cdncache.Cache
    // ...
}

// 初始化
mw := Middleware{
    CdnCache: cdncache.New(true, 30),
}

// 挂载到路由 — 需要缓存的接口加上 mw.CdnCache
g.GET("/publicData", handler, mw.CdnCache)
```

## 使用场景

| 场景 | 推荐配置 |
|------|----------|
| 公开查询接口（如房间列表、排行榜） | `New(true, 30)` — 缓存 30 秒 |
| 低频变动的配置接口 | `New(true, 300)` — 缓存 5 分钟 |
| 用户个性化数据（如设置、权限） | `New(false, 0)` — 禁用缓存 |
| 写操作接口（POST） | 不挂载此中间件，或 `New(false, 0)` |

## 注意事项

1. `maxAge ≤ 0` 且 `isCache = true` 时，自动降级为 60 秒
2. 此中间件仅控制 HTTP 响应头，实际缓存行为取决于 CDN 和浏览器对 Header 的遵守
3. POST 等写接口一般不需要挂载缓存中间件
