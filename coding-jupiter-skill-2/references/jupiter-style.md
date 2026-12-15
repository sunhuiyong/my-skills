# Jupiter 代码规范指南

> 本指南基于 Douyu Jupiter 框架，旨在提供一套完整的 Go 代码规范。对于从 Minerva 迁移的项目，请重点关注[库替代对照表](#库替代对照表)。

## 目录
- [库替代对照表](#库替代对照表)
- [命名规范](#命名规范)
- [注释规范](#注释规范)
- [项目结构](#项目结构)
- [应用启动](#应用启动)
- [配置管理](#配置管理)
- [日志规范](#日志规范)
- [错误处理](#错误处理)
- [依赖注入 Wire](#依赖注入-wire)
- [并发编程](#并发编程)
- [常用工具库](#常用工具库)

---

## 库替代对照表

在 Jupiter 项目中，**严禁**使用 `git.dz11.com/vega/minerva` 系列的内部库。请参考下表进行替换：

| 功能 | Minerva (内部库) | Jupiter (开源库) / 替代方案 | 备注 |
| :--- | :--- | :--- | :--- |
| **日志** | `git.dz11.com/vega/minerva-contrib/log` | `github.com/douyu/jupiter/pkg/xlog` | 核心日志库 |
| **配置** | `git.dz11.com/vega/minerva-contrib/conf` | `github.com/douyu/jupiter/pkg/conf` | 核心配置库 |
| **错误** | `git.dz11.com/vega/minerva-contrib/pkg/xerror` | `github.com/douyu/jupiter/pkg/xerror` (如无则用标准库) | 错误定义 |
| **并发** | `git.dz11.com/vega/minerva/util/sync/errgroup` | `golang.org/x/sync/errgroup` | 标准并发库 |
| **并发** | `git.dz11.com/vega/minerva/util/xgo` | `github.com/douyu/jupiter/pkg/util/xgo` | 协程池等工具 |
| **其他** | `git.dz11.com/vega/minerva-contrib/...` | `github.com/douyu/jupiter/pkg/...` | 优先查找 Jupiter 对应包 |

---

## 命名规范

遵循标准 Go 命名规范。

### 包、变量、函数命名

```go
package user  // 包名：全小写，简短有意义

// 常量：全大写 + 下划线
const (
    DEFAULT_TIMEOUT = 30
    MAX_RETRY_COUNT = 3
)

// 结构体：PascalCase（公开）
type Service struct {
    dao   UserDAO          // 私有字段：camelCase
    cache *cache.Cache     // 私有字段
}

// 构造函数：New + 类型名
func NewService(dao UserDAO) *Service {
    return &Service{dao: dao}
}

// 公开方法：PascalCase
func (s *Service) GetUser(ctx context.Context, uid uint64) (*User, error) {
    return s.dao.FindByID(ctx, uid)
}
```

---

## 注释规范

- **公开接口**：必须有注释，且以函数/类型名开头。
- **包注释**：在 `package` 语句前说明包的用途。

```go
// Package user 提供用户管理相关功能
package user

// User 用户信息实体
type User struct {
    ID   uint64 `json:"id"`
    Name string `json:"name"`
}
```

---

## 项目结构

推荐采用典型的 DDD 或整洁架构分层。

```
project/
├── cmd/
│   └── server/
│       └── main.go           # 应用入口，使用 jupiter.Application
├── config/                   # 配置文件
├── internal/
│   ├── app/                  # 应用层
│   │   ├── controller/       # HTTP/GRPC 接口实现
│   │   └── service/          # 业务逻辑
│   ├── domain/               # 领域层 (Model, Repository 接口)
│   └── infra/                # 基础设施层 (DAO, RPC Client)
│       ├── mysql/
│       └── redis/
└── pkg/                      # 公共库
```

---

## 应用启动

使用 `jupiter.Application` 管理应用生命周期。

```go
package main

import (
    "github.com/douyu/jupiter"
    "github.com/douyu/jupiter/pkg/xlog"
)

func main() {
    app := jupiter.New()
    // 注册 HTTP/GRPC 服务
    // app.Serve(startHTTP(), startGRPC())
    
    if err := app.Run(); err != nil {
        xlog.Panic(err.Error())
    }
}
```

---

## 配置管理

使用 `jupiter/pkg/conf` 加载配置。

```go
import "github.com/douyu/jupiter/pkg/conf"

type Config struct {
    Name string `json:"name"`
}

func init() {
    // 读取配置键值
    name := conf.GetString("app.name")
    
    // 映射到结构体
    var cfg Config
    if err := conf.UnmarshalKey("app", &cfg); err != nil {
        panic(err)
    }
}
```

---

## 日志规范

使用 `jupiter/pkg/xlog`。

### 基本用法

```go
import "github.com/douyu/jupiter/pkg/xlog"

func (s *Service) DoSomething(ctx context.Context) {
    // 携带 Context (TraceID)
    xlog.L(ctx).Info("start doing something", 
        xlog.String("key", "value"),
        xlog.Int("count", 10),
    )
    
    if err := s.dao.Create(ctx); err != nil {
        xlog.L(ctx).Error("create failed", xlog.FieldErr(err))
        return
    }
}
```

### 最佳实践

- **携带 Context**：始终使用 `xlog.L(ctx)` 以确保链路追踪 ID 被记录。
- **结构化日志**：使用 `xlog.String`, `xlog.Int` 等强类型字段，避免 `fmt.Sprintf` 拼接。
- **错误记录**：使用 `xlog.FieldErr(err)` 或 `xlog.String("error", err.Error())`。

---

## 错误处理

### 错误定义

推荐使用标准库 `errors` 或 Jupiter 提供的错误包（如有）。

```go
import "errors"

var ErrUserNotFound = errors.New("user not found")
```

### 错误检查

```go
if errors.Is(err, ErrUserNotFound) {
    // 处理特定错误
    return nil
}
```

---

## 依赖注入 Wire

Jupiter 项目推荐使用 Google Wire 进行依赖注入。

```go
// wire.go
// +build wireinject

package main

import (
    "github.com/google/wire"
    "github.com/douyu/jupiter"
)

func initApp() (*jupiter.Application, error) {
    wire.Build(
        jupiter.New,
        // 注入其他服务 providers
    )
    return nil, nil
}
```

---

## 并发编程

### errgroup

使用 `golang.org/x/sync/errgroup` 替代内部库。

```go
import "golang.org/x/sync/errgroup"

func (s *Service) BatchFetch(ctx context.Context) error {
    eg, ctx := errgroup.WithContext(ctx)
    
    eg.Go(func() error {
        return s.fetchUserInfo(ctx)
    })
    
    eg.Go(func() error {
        return s.fetchOrders(ctx)
    })
    
    return eg.Wait()
}
```

### xgo

使用 `jupiter/pkg/util/xgo` 进行安全的 goroutine 启动（防 panic）。

```go
import "github.com/douyu/jupiter/pkg/util/xgo"

xgo.Go(func() {
    // 即使这里 panic，也不会导致进程崩溃
    doAsyncJob()
})
```

---

## 常用工具库

推荐使用社区成熟的工具库。

- **类型转换**：`github.com/spf13/cast`
- **集合操作**：`github.com/samber/lo`

```go
import (
    "github.com/spf13/cast"
    "github.com/samber/lo"
)

// Cast
uid := cast.ToUint64(req.UID)

// Lo
names := lo.Map(users, func(u User, _ int) string { return u.Name })
```
## 参考资源

- [Effective Go](https://golang.org/doc/effective_go)
- [Uber Go Style Guide](https://github.com/uber-go/guide/blob/master/style.md)
- [Google Wire](https://github.com/google/wire)
- [samber/lo](https://github.com/samber/lo)
- [spf13/cast](https://github.com/spf13/cast)