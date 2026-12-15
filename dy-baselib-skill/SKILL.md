---
name: dy-baselib-skill
description: '基础库使用指南。涵盖 gRPC 房间信息服务（roombase）、gRPC 视频信息服务（videoinfo）、gRPC 雪花算法服务（snowflake）、dyRPC 会员信息服务（auth）、HTTP 文件上传服务（efs）、飞书消息推送服务（feishu）、短信验证码服务（CaptchaRpc）、移动端 Schema 跳转协议、CDN 缓存中间件、CSRF 防护中间件、JWT Token 校验中间件、本地缓存（xfreecache）等基础库的接入方式、配置要求和调用示例。Use when: 需要调用房间信息、查询视频信息、视频基础信息、视频详情、视频热度、视频播放量、视频UP主、视频转码、生成唯一ID、雪花ID、HashID、查询用户/会员信息、文件上传、上传图片、上传视频、临时访问URL、私有文件、飞书消息推送、飞书通知、飞书卡片消息、飞书群消息、短信验证码、会员中台验证码、CaptchaRpc、sendPhoneCaptchaV1、接入 roombase gRPC、接入 videoinfo gRPC、接入 snowflake gRPC、接入 auth dyRPC、接入 efs resty、接入 feishu 推送、构造 Schema 跳转 URL、CDN 缓存控制、CSRF 防护、JWT Token 登录态校验、本地内存缓存 xfreecache、新增基础库客户端。'
---

# 基础库使用指南（dy-baselib-skill）

## 概述

本技能提供 Minerva 框架下常用基础库的接入指南，包括配置、初始化、Wire 注入和业务调用示例。

## 当前覆盖的基础库

| 基础库 | 协议 | 用途 | 参考文档 |
|--------|------|------|----------|
| roombase | gRPC (gusty) | 房间基础信息查询（批量/单个/缓存） | [grpc-roombase.md](./references/grpc-roombase.md) |
| videoinfo | gRPC (gusty) | 视频信息查询（基础/详情/热度/播放量/UP主/转码，带缓存/不带缓存） | [grpc-videoinfo.md](./references/grpc-videoinfo.md) |
| snowflake | gRPC (gusty) | 分布式唯一 ID 生成（数字ID/HashID/批量） | [grpc-snowflake.md](./references/grpc-snowflake.md) |
| auth | dyRPC | 会员/用户信息查询（单个/批量/封禁状态） | [dyrpc-auth.md](./references/dyrpc-auth.md) |
| efs | HTTP (resty) | 文件上传服务（上传/临时URL/删除/批量） | [resty-efs.md](./references/resty-efs.md) |
| feishu | HTTP (resty) | 飞书消息推送（文本/Markdown/卡片/群消息，URL 签名鉴权） | [resty-feishu.md](./references/resty-feishu.md) |
| sms | HTTP (resty) | 短信验证码服务（CaptchaRpc 发送，内置防刷） | [resty-sms.md](./references/resty-sms.md) |
| schema | douyuapp:// | 移动端 Schema 跳转协议（直播间/H5/视频等） | [schema-jump.md](./references/schema-jump.md) |
| cdncache | HTTP 中间件 | CDN 缓存控制（Cache-Control Header） | [mw-cdncache.md](./references/mw-cdncache.md) |
| csrf | HTTP 中间件 | CSRF 跨站请求伪造防护（Double Submit Cookie） | [mw-csrf.md](./references/mw-csrf.md) |
| token/v2 | HTTP 中间件 | JWT Token 登录态校验（强校验/弱校验） | [mw-token.md](./references/mw-token.md) |
| xfreecache | 本地缓存 | 基于 freecache 的泛型本地内存缓存（单值/批量/回源） | [local-xfreecache.md](./references/local-xfreecache.md) |

## 接入新基础库的通用步骤

### gRPC 类（gusty）

1. **下载 proto 依赖** 执行 `go get <proto包路径>`（如 `go get git.dz11.com/wsd/proto/gen/go/live/srv/roombase`）
2. **创建客户端包** 在项目中搜索包含 `gusty.Invoker` 的 Go 文件，定位 gRPC 客户端目录，在同级目录下新建 `<服务名>/` 子包，实现 `Instance` + `NewInstance()`
3. **检测依赖注入方式** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件
   - **使用 Wire**：在 gRPC 客户端目录父级下包含 `wire.NewSet` 的文件中，将 `<pkg>.NewInstance` 添加到 `ProviderSet`，并在服务的 `Options` 结构体中添加字段，然后更新 `wire_gen.go`
   - **不使用 Wire**：参考项目现有客户端的初始化方式
4. **添加配置** 在配置文件中添加 `[minerva.grpc.<config-key>]` 段
5. **内置本地缓存**（如参考文档要求）部分 gRPC 服务（如 roombase、videoinfo）的参考文档中内置了 xfreecache 本地缓存，**必须完整生成缓存相关代码**（import、字段、初始化、WithCache 方法），同时在配置文件中添加对应的 `[jupiter.cache]` 段。不得因项目中已有 gRPC 客户端没有使用缓存而省略

### dyRPC 类

1. **下载 proto 依赖** 执行 `go get <proto包路径>`（如 `go get git.dz11.com/wsd/proto/gen/go/cpp/dy/auth`）
2. **创建客户端包** 在项目中搜索包含 `dyrpc.Invoker` 的 Go 文件，定位 dyRPC 客户端目录，在同级目录下新建 `<服务名>/` 子包，实现 `Instance` + `NewInstance()`
3. **检测依赖注入方式** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件
   - **使用 Wire**：在 dyRPC 客户端目录父级下包含 `wire.NewSet` 的文件中，将 `<pkg>.NewInstance` 添加到 `ProviderSet`，并在服务的 `Options` 结构体中添加字段，然后更新 `wire_gen.go`
   - **不使用 Wire**：参考项目现有客户端的初始化方式
4. **添加配置** 在配置文件中添加 `[minerva.dyrpc.<config-key>]` 段（含 `groupid` 和 `timeout`）

### HTTP 中间件类

1. **引入中间件包** 在 `import` 中添加中间件依赖（如 `middleware/token/v2`、`middleware/cdncache`）
2. **注册到路由** 在路由注册文件中，对需要的路由组调用 `.Use(<middleware>.New(...))`
3. **添加配置**（如需要）在配置文件中添加中间件所需的配置段

> 中间件不走 Wire 注入，直接在路由层注册。

### 本地缓存类（xfreecache）

1. **声明缓存字段** 在使用缓存的结构体中添加 `*cache.Cache[K, V]` 字段
2. **初始化** 在构造函数中调用 `xfreecache.StdNew[K, V]("<name>")`
3. **添加配置** 在配置文件中添加 `[jupiter.cache]` 全局段和 `[jupiter.cache.<name>]` 实例段（设置 `expire`）

> 本地缓存无需 Wire 注册，在结构体内直接初始化。详见 [local-xfreecache.md](./references/local-xfreecache.md)。

## 代码生成规则

> **⚠️ 编译安全（强制）**：参考文档中同一个包的代码可能分布在多个 ```` ```go ```` 代码块中（如"初始化"、"发送验证码"、"校验验证码"等小节各有一个代码块）。生成代码时**必须**遵守以下规则：
> 1. **同一个 Go 文件只能有一个 `package` 声明**——将参考文档中属于同一包的所有代码块合并写入同一个文件，只在文件开头声明一次 `package`
> 2. **`import` 不得重复**——将所有代码块用到的 import 合并为一个 `import (...)` 块，放在 `package` 声明之后
> 3. 生成完成后**必须执行 `go build -mod=vendor ./...`** 验证编译通过，若出现 `expected 'package', found ...` 等语法错误，立即修复

## 接入后验证流程

> **⚠️ 强制要求**：完成代码编写后，**必须严格按照以下步骤依次执行验证**，不可跳过任何步骤。未通过全部验证不得提交代码。

按以下步骤确保依赖正确引入并通过编译：

1. **确认 Go 版本兼容性**
   - 读取项目 `go.mod` 文件中的 `go` 版本声明（如 `go 1.20`）
   - 新增的依赖库**必须兼容该 Go 版本**，若依赖要求更高版本则需评估升级或选择兼容版本
   - 检查依赖库的 `go.mod` 或文档确认其最低 Go 版本要求

2. **拉取依赖**
   ```bash
   go get <依赖包路径>       # 下载新引入的依赖库
   go mod tidy               # 清理并对齐 go.mod / go.sum
   ```
3. **vendor 同步**
   ```bash
   go mod vendor
   ```
4. **依赖注入更新**
   - 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件
   - **使用 Wire**：确认新依赖已加入对应的 `ProviderSet`，然后重新生成：
     ```bash
     go generate ./internal/...   # 或 make generate（视项目 Makefile）
     ```
     手动检查 `wire_gen.go` 中新依赖的初始化与注入是否正确
   - **不使用 Wire**：确认新客户端已按项目现有方式完成初始化
5. **编译验证**
   ```bash
   go build -mod=vendor ./...
   ```
   
   > **⚠️ 依赖兼容性问题处理**：若编译出现依赖版本冲突或兼容性错误，**必须通过修改 go.mod 解决**，禁止通过修改业务代码绕过。常见处理方式：
   > - 使用 `replace` 指令强制指定兼容版本
   > - 使用 `exclude` 排除问题版本
   > - 升级/降级依赖版本至兼容版本
   > - 修改后重新执行 `go mod tidy` 和 `go mod vendor`
   > - 一个包下面出现 package 重复声明，需要合并成一个 package 声明，并且 import 合并到一起，修改后重新执行 `go build` 验证编译通过
   > - 若出现 `expected 'package', found ...` 等语法错误，立即修复，确保代码格式正确且符合 Go 语法规范

6. **运行测试**（如有）
   ```bash
   go test -mod=vendor ./...
   ```

## 使用时机

- 需要查询房间信息（开播状态、房间类型、房间名称等） → 查阅 [grpc-roombase.md](./references/grpc-roombase.md)
- 需要查询视频信息（视频基础信息、详情、热度、播放量、UP主、转码信息等） → 查阅 [grpc-videoinfo.md](./references/grpc-videoinfo.md)
- 需要生成分布式唯一 ID（雪花 ID、HashID、批量 ID） → 查阅 [grpc-snowflake.md](./references/grpc-snowflake.md)
- 需要查询用户/会员信息（昵称、头像、性别、封禁状态等） → 查阅 [dyrpc-auth.md](./references/dyrpc-auth.md)
- 需要文件上传（图片、视频、临时访问 URL、私有文件等） → 查阅 [resty-efs.md](./references/resty-efs.md)
- 需要发送飞书消息（文本、Markdown、卡片、群通知等，含 URL 签名鉴权） → 查阅 [resty-feishu.md](./references/resty-feishu.md)
- 需要发送短信验证码（CaptchaRpc、防刷限制） → 查阅 [resty-sms.md](./references/resty-sms.md)
- 需要构造 Schema 跳转 URL（直播间、H5、视频、个人主页等） → 查阅 [schema-jump.md](./references/schema-jump.md)
- 需要接入 CDN 缓存控制 → 查阅 [mw-cdncache.md](./references/mw-cdncache.md)
- 需要接入 CSRF 防护（Web 端 POST 接口） → 查阅 [mw-csrf.md](./references/mw-csrf.md)
- 需要接入 JWT Token 登录态校验（强校验/弱校验） → 查阅 [mw-token.md](./references/mw-token.md)
- 需要本地内存缓存（减少 Redis/RPC 调用、热点数据缓存） → 查阅 [local-xfreecache.md](./references/local-xfreecache.md)
- 需要接入一个新的基础库客户端 → 参照上方通用步骤 + 对应协议的参考文档
