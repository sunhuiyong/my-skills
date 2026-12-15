# 基础库使用指南

> Minerva 框架下常用基础库的接入指南，涵盖 gRPC、dyRPC、中间件、本地缓存等基础库的配置、初始化与调用示例。

## 📖 简介

本技能提供 Minerva 框架下常用基础库的接入指南，包括配置、初始化、Wire 注入和业务调用示例。适用于需要接入房间信息查询、用户/会员信息查询、Schema 跳转、CDN 缓存控制、Token 登录态校验、本地内存缓存等场景。

## 📁 目录结构

```
dy-baselib-skill/
├── README.md                      # 项目说明文档
├── SKILL.md                       # 技能定义与使用指南
└── references/                    # 各基础库参考文档
    ├── grpc-roombase.md           # gRPC 房间信息查询（roombase）
    ├── grpc-videoinfo.md          # gRPC 视频信息查询（videoinfo）
    ├── grpc-snowflake.md          # gRPC 雪花算法唯一 ID 生成（snowflake）
    ├── dyrpc-auth.md              # dyRPC 会员/用户信息查询（auth）
    ├── resty-efs.md               # HTTP 文件上传服务（efs）
    ├── resty-feishu.md            # 飞书消息推送服务（feishu，URL 签名鉴权）
    ├── resty-sms.md               # 短信验证码服务（CaptchaRpc）
    ├── schema-jump.md             # 移动端 Schema 跳转协议
    ├── mw-cdncache.md             # CDN 缓存控制中间件
    ├── mw-csrf.md                 # CSRF 跨站请求伪造防护中间件
    ├── mw-token.md                # JWT Token 登录态校验中间件
    └── local-xfreecache.md        # 基于 freecache 的泛型本地内存缓存
```

## 🔧 依赖

- Go + Minerva 框架（vendor 模式，接入后需执行 `go get` / `go mod tidy` / `go mod vendor` 更新本地依赖）
- Wire 依赖注入（gRPC / dyRPC 类基础库）

## 🚀 使用方法

### 作为 AI Skill 使用

将本技能集成到 AI 编程助手中，使其在接入基础库时自动遵循规范：

```
接入 roombase gRPC 客户端时，请参考 dy-baselib-skill 中的规范
```

### 安装技能

```bash
npx skills add git@git.dz11.com:skills/platform/skills.git -skill dy-baselib-skill
```

### 手动参考

开发者可直接查阅 `references/` 目录下的对应文档：

- **房间信息查询**：[references/grpc-roombase.md](references/grpc-roombase.md)
- **视频信息查询**：[references/grpc-videoinfo.md](references/grpc-videoinfo.md)
- **雪花算法唯一 ID**：[references/grpc-snowflake.md](references/grpc-snowflake.md)
- **用户/会员信息查询**：[references/dyrpc-auth.md](references/dyrpc-auth.md)
- **文件上传服务**：[references/resty-efs.md](references/resty-efs.md)
- **飞书消息推送（含 URL 签名鉴权）**：[references/resty-feishu.md](references/resty-feishu.md)
- **短信验证码服务**：[references/resty-sms.md](references/resty-sms.md)
- **Schema 跳转协议**：[references/schema-jump.md](references/schema-jump.md)
- **CDN 缓存控制**：[references/mw-cdncache.md](references/mw-cdncache.md)
- **CSRF 防护**：[references/mw-csrf.md](references/mw-csrf.md)
- **JWT Token 校验**：[references/mw-token.md](references/mw-token.md)
- **本地内存缓存**：[references/local-xfreecache.md](references/local-xfreecache.md)

## 📚 内容概览

| 基础库 | 协议 | 用途 |
|--------|------|------|
| roombase | gRPC (gusty) | 房间基础信息查询（批量/单个/缓存） |
| videoinfo | gRPC (gusty) | 视频信息查询（基础/详情/热度/播放量/UP主/转码，带缓存/不带缓存） |
| snowflake | gRPC (gusty) | 分布式唯一 ID 生成（数字ID/HashID/批量） |
| auth | dyRPC | 会员/用户信息查询（单个/批量/封禁状态） |
| efs | HTTP (resty) | 文件上传服务（上传/临时URL/删除/批量） |
| feishu | HTTP (resty) | 飞书消息推送（文本/Markdown/卡片/群消息，URL 签名鉴权） |
| sms | HTTP (resty) | 短信验证码服务（CaptchaRpc 发送，内置防刷） |
| schema | douyuapp:// | 移动端 Schema 跳转协议（直播间/H5/视频等） |
| cdncache | HTTP 中间件 | CDN 缓存控制（Cache-Control Header） |
| csrf | HTTP 中间件 | CSRF 跨站请求伪造防护（Double Submit Cookie） |
| token/v2 | HTTP 中间件 | JWT Token 登录态校验（强校验/弱校验） |
| xfreecache | 本地缓存 | 基于 freecache 的泛型本地内存缓存（单值/批量/回源） |

## 🔧 适用场景

- 需要查询房间信息（开播状态、房间类型、房间名称等）
- 需要查询视频信息（视频基础信息、详情、热度、播放量、UP主、转码信息等）
- 需要生成全局唯一 ID（雪花 ID、订单号、流水号、HashID 等）
- 需要查询用户/会员信息（昵称、头像、性别、封禁状态等）
- 需要上传文件（图片、视频、文档等）、获取私有文件临时访问 URL
- 需要发送飞书消息（文本、Markdown、卡片、群通知等，含 URL 签名鉴权）
- 需要发送短信（验证码）
- 需要构造 Schema 跳转 URL（直播间、H5、视频、个人主页等）
- 需要接入 CDN 缓存控制
- 需要接入 CSRF 防护（Web 端 POST 接口）
- 需要接入 JWT Token 登录态校验（强校验/弱校验）
- 需要本地内存缓存（减少 Redis/RPC 调用、热点数据缓存）
- 需要接入一个新的基础库客户端

## 📝 扩展指南

### 添加新基础库文档

1. 在 `references/` 目录下创建新文件，如 `grpc-xxx.md` 或 `mw-xxx.md`
2. 参考已有文档结构组织内容（概述、配置、初始化、Wire 注入、调用示例）
3. 更新 `SKILL.md` 中的基础库列表和使用时机
4. 更新本 README 的目录结构与内容概览
