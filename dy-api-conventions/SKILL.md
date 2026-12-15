---
name: dy-api-conventions
description: 斗鱼 API 规范，涵盖数据结构、错误处理和路由规则。在设计或实现 API 接口时使用，以确保合规性。
---

# 斗鱼 API 规范

本技能提供斗鱼项目的标准 API 规范，包括响应结构、错误处理和路由规则。

## 使用方法

在设计或实现 API 接口时，请参考 [API 规范](references/api-conventions.md) 获取详细指南。

核心规则：
- **响应结构**：`{"error": <错误码>, "msg": "<消息>", "data": <载荷>}`
- **HTTP 状态**：始终为 200 OK。
- **错误处理**：使用 `xerr` 中定义的特定错误码。
- **路由**：无路径参数（禁止 `/users/:id`）。GET 使用查询参数，POST 使用 Body。
- **方法**：仅限 GET/POST。更新操作使用 POST + `/update`。
