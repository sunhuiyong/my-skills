# Golang 代码规范指南

> 基于生产项目实践的 Go 代码规范，聚焦命名、错误处理、日志、依赖注入等核心要点。

## 目录
- [命名规范](#命名规范)
- [注释规范](#注释规范)
- [项目结构](#项目结构)
- [错误处理](#错误处理)
- [日志规范](#日志规范)
- [配置管理](#配置管理)
- [依赖注入 Wire](#依赖注入-wire)
- [并发编程](#并发编程)
- [测试规范](#测试规范)
- [Protocol Buffers 规范](#protocol-buffers-规范)
- [常用工具库](#常用工具库)
- [最佳实践总结](#最佳实践总结)

---

## 命名规范

### 包、变量、函数命名

```go
package user  // 包名：全小写，简短有意义

// 常量：全大写 + 下划线
const (
    DEFAULT_TIMEOUT = 30
    MAX_RETRY_COUNT = 3
)

// 枚举：使用 iota
type Status int

const (
    StatusActive Status = iota
    StatusInactive
    StatusBanned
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

### 命名建议

```go
// ✅ 清晰的命名
userID      uint64
userName    string
isActive    bool
startTime   time.Time
userMap     map[uint64]*User

// ❌ 避免的命名
uid         uint64    // 除非在特定上下文明确
n           string    // 太短
flag        bool      // 不明确
t           time.Time // 太短
m           map[uint64]*User  // 太短
```

---

## 注释规范

### 基本原则

- 公开类型、函数必须有注释，以名称开头
- 包注释在 package 语句前说明包用途
- 复杂逻辑添加行内注释

### 示例

```go
// Package user 提供用户管理相关功能
package user

// User 用户信息
type User struct {
    ID        uint64    `json:"id"`
    Name      string    `json:"name"`
    CreatedAt time.Time `json:"created_at"`
}

// GetUser 根据用户ID获取用户信息
// 如果用户不存在，返回 ErrUserNotFound
func (s *Service) GetUser(ctx context.Context, uid uint64) (*User, error) {
    if uid == 0 {
        return nil, ErrInvalidUserID
    }
    
    // 先从缓存获取
    if user, ok := s.cache.Get(uid); ok {
        return user, nil
    }
    
    // 缓存未命中，查询数据库
    user, err := s.dao.FindByID(ctx, uid)
    if err != nil {
        return nil, err
    }
    
    // 写入缓存
    s.cache.Set(uid, user)
    return user, nil
}
```

---

## 项目结构

### 标准分层架构

```
project/
├── cmd/server/main.go          # 应用入口
├── config/                     # 配置文件（local.toml, prod.toml）
├── internal/
│   ├── controller/http/       # HTTP 处理器（参数绑定、错误转换）
│   ├── service/               # 业务服务层（业务逻辑、校验、日志）
│   ├── dao/mysql/             # 数据访问层
│   ├── model/                 # 数据模型
│   └── pkg/grpc/              # grpc 客户端封装
│   └── pkg/resty/              # resty 客户端封装
```

### 分层职责与示例

**Controller 层** - 参数绑定、错误转换，不含业务逻辑
```go
func (h *Controller) UpdateUserInfo(c *echo.Context) error {
    param, err := h.Srv.BuildBaseRequestParam(c)
    if err != nil {
        return c.JSON(http.StatusOK, xerror.Convert(err))
    }
    
    req := new(UpdateUserInfoReq)
    if err = c.Bind(req); err != nil {
        return c.JSON(http.StatusOK, xerror.Convert(err))
    }
    
    _, err = h.Srv.UpdateUserInfo(c.Context, req, param)
    if err != nil {
        return c.JSON(http.StatusOK, xerror.Convert(err))
    }
    return c.JSON(http.StatusOK, xerror.OK)
}
```

**Service 层** - 业务逻辑、参数校验、事务控制、详细日志
```go
func (s *Service) UpdateUserInfo(ctx context.Context, req *UpdateUserInfoReq, param *BaseRequestParam) (err error) {
    // 入口日志
    log.L(ctx).Info("UpdateUserInfo", zap.Any("req", req), zap.Uint64("uid", param.Uid))
    
    // 参数校验
    if req.NationCode != "" && !country.IsCountryCodeExists(req.NationCode) {
        return xerror.InvalidArgument
    }
    
    // 分布式锁
    lockKey := cast.ToString(param.Uid)
    if err = s.RedisApi.Lock.RateLock(ctx, lock.UserInfoUpdateRateLock, lockKey); err != nil {
        log.L(ctx).Info("UpdateUserInfo", zap.String("step", "lock failed"), zap.Error(err))
        return err
    }
    defer s.RedisApi.Lock.UnRateLock(ctx, lock.UserInfoUpdateRateLock, lockKey)
    
    // 调用下游服务
    err = s.MemberGrpc.UpdateUserInfo(ctx, &UpdateUserInfoRequest{...})
    if err != nil {
        return err
    }
    
    // 出口日志
    log.L(ctx).Info("UpdateUserInfo", zap.String("step", "finished"))
    return nil
}
```

**Pkg 层** - gRPC 封装、错误转换、请求响应日志
```go
func (ins *Instance) UpdateUserInfo(ctx context.Context, req *UpdateUserInfoRequest) error {
    res, err := ins.memberClient.UpdateUserInfo(ctx, req)
    if err != nil {
        log.L(ctx).Error("[grpc]UpdateUserInfo fail", zap.Error(err), zap.Any("req", req))
        return xerror.SystemError
    }
    
    if res.GetError() != 0 {
        log.L(ctx).Error("[grpc]UpdateUserInfo fail", zap.Any("res", res))
        return xerror.New(codes.Code(res.GetError()), res.GetMsg(), "")
    }
    
    log.L(ctx).Info("[grpc]UpdateUserInfo finished", zap.Any("req", req), zap.Any("res", res))
    return nil
}
```

---

## 错误处理

### 统一错误定义

```go
package xerr

import "git.dz11.com/vega/minerva-contrib/pkg/xerror/v2"

const CodeInvalidParam codes.Code = 10001

var ErrInvalidParam = xerror.New(CodeInvalidParam, "invalid parameter", "")
```

### 分层错误处理

| 层级 | 错误处理策略 | 日志记录 |
|------|------------|---------|
| **Controller** | 统一使用 `xerror.Convert(err)` 转换 | 不记录 |
| **Service** | 参数错误返回 `xerror.InvalidArgument`<br>下游错误直接返回 | 记录错误日志 |
| **Pkg** | 网络错误直接使用 `xerror.SystemError`<br>业务错误转换为 `xerror.New()` | 记录错误日志 |

### 最佳实践

```go
// ✅ 参数校验
if uid == 0 {
    return nil, xerror.InvalidArgument
}

// ✅ 记录错误日志
if err != nil {
    log.L(ctx).Error("find user failed", zap.Uint64("uid", uid), zap.Error(err))
}

// ✅ 判断错误类型
if errors.Is(err, gorm.ErrRecordNotFound) {
}

// ❌ 忽略错误
data, _ := os.ReadFile("config.json")
```

---

## 日志规范

### 分层日志策略

| 层级 | 日志策略 | 说明 |
|------|---------|------|
| **Controller** | 不记录 | 避免重复，特殊情况除外（限流、熔断） |
| **Service** | 入口 + 关键步骤 + 出口 | 方法名、请求参数、业务 ID、完成标识 |
| **Pkg** | 下游调用结果 | 成功用 Info、失败用 Error |

### 日志字段规范

```go
import (
    "go.uber.org/zap"
    "git.dz11.com/vega/minerva/log"
)

// ✅ Service 层日志示例
log.L(ctx).Info("UpdateUserInfo", zap.Uint64("uid", uid), zap.Any("req", req))  // 入口
log.L(ctx).Info("UpdateUserInfo", zap.String("step", "lock failed"), zap.Error(err))  // 关键步骤
log.L(ctx).Info("UpdateUserInfo", zap.String("step", "finished"))  // 出口

// ✅ Pkg 层日志示例
log.L(ctx).Error("grpc UpdateUserInfo fail", zap.Error(err), zap.Any("req", req), zap.Any("res", res))  // 失败
log.L(ctx).Info("grpc UpdateUserInfo succ", zap.Any("req", req), zap.Any("res", res))  // 成功

// ❌ 避免
log.L(ctx).Info("update user " + userName + " success")  // 字符串拼接
log.L(ctx).Error("update failed", zap.Error(err))  // 缺少上下文
```

### 日志级别

| 级别 | 使用场景 |
|------|---------|
| **Error** | 系统错误、业务失败、下游调用失败 |
| **Warn** | 警告但不影响流程（缓存未命中、降级） |
| **Info** | 关键业务流程（入口/出口、关键步骤） |
| **Debug** | 调试信息（生产环境关闭） |

### 最佳实践

- 使用 `log.L(ctx)` 携带 trace ID
- 使用结构化字段（`zap.String`、`zap.Any`、`zap.Error`）
- 统一使用 `step` 标识步骤、`finished` 标识完成
- 不记录敏感信息（密码、token、身份证号）

---

## 配置管理

```go
import "git.dz11.com/vega/minerva/cfg"

cfg.GetString("a.b.c")
cfg.GetInt("a.b.d")
cfg.GetDuration("a.b.timeout")
```

**config.toml** 示例：
```toml
[a.b]
    c = "hello world"
    d = 1
    timeout = "2s"
```

---

## 依赖注入 Wire

```go
// service/wire.go
var ProviderSet = wire.NewSet(
    NewUserService,
    wire.Struct(new(UserServiceOptions), "*"),
)

// service/user.go
type UserServiceOptions struct {
    UserDAO UserDAO
    Cache   *cache.Cache
}

type UserService struct {
    UserServiceOptions
}

func NewUserService(opts UserServiceOptions) *UserService {
    return &UserService{UserServiceOptions: opts}
}

// generate.go
//go:generate go run github.com/google/wire/cmd/wire ./internal/service
```

---

## 并发编程

### errgroup 并发处理

```go
import "git.dz11.com/vega/minerva/util/sync/errgroup"

func (s *Service) GetUserDetail(ctx context.Context, uid uint64) (*UserDetail, error) {
    var user *User
    var profile *Profile
    
    eg := errgroup.WithContext(ctx)
    eg.Go(func(ctx context.Context) error {
        var err error
        user, err = s.userDAO.FindByID(ctx, uid)
        return err
    })
    eg.Go(func(ctx context.Context) error {
        var err error
        profile, err = s.profileDAO.FindByUID(ctx, uid)
        return err
    })
    
    if err := eg.Wait(); err != nil {
        return nil, err
    }
    return &UserDetail{User: user, Profile: profile}, nil
}
```

### sync.Once 单次初始化

```go
type Manager struct {
    data map[string]string
    once sync.Once
}

func (m *Manager) Init() {
    m.once.Do(func() {
        m.data = loadData()  // 只执行一次
    })
}
```

---

## 测试规范

```go
func TestCalculate(t *testing.T) {
    tests := []struct {
        name    string
        a, b    int
        want    int
        wantErr bool
    }{
        {"正常情况", 10, 5, 15, false},
        {"负数", -5, 3, 0, true},
    }
    
    for _, tt := range tests {
        t.Run(tt.name, func(t *testing.T) {
            got, err := Calculate(tt.a, tt.b)
            if tt.wantErr {
                assert.Error(t, err)
                return
            }
            assert.NoError(t, err)
            assert.Equal(t, tt.want, got)
        })
    }
}
```

---

## 常用工具库

### cast - 安全类型转换

```go
import "github.com/spf13/cast"

userID := cast.ToUint64(req.UID)       // 安全转换，失败返回 0
userName := cast.ToString(userObj.Name)
timeout := cast.ToInt(cfg.Timeout)

age, err := cast.ToIntE(ageStr)        // 带错误返回
```

### lo - 函数式工具

```go
import "github.com/samber/lo"

lo.Uniq([]uint64{1, 2, 2, 3})                          // 去重 -> [1, 2, 3]
lo.Filter(ids, func(id uint64, _ int) bool { return id > 0 })  // 过滤
lo.Map(users, func(u User, _ int) string { return u.Name })    // 映射
lo.Find(users, func(u User) bool { return u.ID == targetID })  // 查找
lo.GroupBy(users, func(u User) string { return u.Role })       // 分组
lo.Contains(ids, targetID)                             // 包含判断
lo.SliceToMap(users, func(u User) (uint64, User) { return u.ID, u })  // 转 map
```

---

## Protocol Buffers 规范

### 字段访问规范

**始终使用 `GetXXX()` 方法访问 proto 字段，不要直接访问字段属性**

```go
// ✅ 正确：使用 Get 方法
res = &model.ListRes{
    Total:      queryRes.GetData().GetTotal(),
    Count:      queryRes.GetData().GetCount(),
    HavingSize: queryRes.GetData().GetHavingSize(),
    List:       list,
}

// ❌ 错误：直接访问字段
res = &model.ListRes{
    Total:      queryRes.Data.Total,
    Count:      queryRes.Data.Count,
    HavingSize: queryRes.Data.HavingSize,
    List:       list,
}
```

### 原因说明

1. **空指针安全**：`GetXXX()` 方法会在字段为 `nil` 时返回零值，而直接访问可能导致 panic
2. **向后兼容**：protobuf 生成的代码保证 Get 方法始终可用
3. **代码一致性**：统一的访问方式提高可读性和可维护性

---

## 最佳实践总结

### 命名与注释
- 包名简短小写，函数/变量驼峰命名
- 公开 API 必须有注释，以名称开头
- 避免过短或过长的命名

### 模块分层
- **Controller 层**：参数绑定、统一错误转换、不包含业务逻辑
- **Service 层**：核心业务逻辑、参数校验、事务控制、详细日志
- **Pkg 层**：gRPC 客户端封装、错误码转换、请求响应日志
- 职责清晰，避免跨层调用

### 错误处理
- **Controller 层**：统一使用 `xerror.Convert(err)` 转换错误
- **Service 层**：参数错误返回 `xerror.InvalidArgument`，下游错误直接返回
- **Pkg 层**：网络错误直接返回，业务错误转换为 `xerror.New()`
- 不忽略错误，记录详细日志

### 日志规范
- **Controller 层**：通常不记录日志
- **Service 层**：记录入口/出口、关键步骤、错误详情
- **Pkg 层**：记录下游调用成功/失败
- 使用结构化字段（`zap.String`、`zap.Any`、`zap.Error`）
- 始终使用 `log.L(ctx)` 携带 trace ID
- 合理选择日志级别：Error / Warn / Info / Debug
- 统一使用 `step` 字段标识步骤、`finished` 标识完成
- 不记录敏感信息（密码、token）

### 配置管理
- 使用 TOML 配置文件
- 结构化配置定义，使用 tag 映射
- 支持多环境配置（local/dev/prod）

### 依赖注入
- 使用 Wire 自动化依赖注入
- 面向接口编程，降低耦合
- 通过 Options 结构体注入依赖

### 并发与测试
- 使用 errgroup 处理并发任务
- 使用 sync.Once 确保单次初始化
- 表驱动测试，使用 Mock 隔离依赖
- 追求高测试覆盖率

### Protocol Buffers
- **字段访问**：始终使用 `GetXXX()` 方法，不直接访问字段属性
- 嵌套字段使用链式 Get 调用，避免空指针异常

### 工具库使用
- cast：安全类型转换，避免 panic
- lo：函数式编程，简化数组操作
- 选择成熟稳定的第三方库

---

## 参考资源

- [Effective Go](https://golang.org/doc/effective_go)
- [Uber Go Style Guide](https://github.com/uber-go/guide/blob/master/style.md)
- [Google Wire](https://github.com/google/wire)
- [samber/lo](https://github.com/samber/lo)
- [spf13/cast](https://github.com/spf13/cast)
