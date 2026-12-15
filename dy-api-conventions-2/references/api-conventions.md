# 斗鱼 API 设计规范

本文档概述了斗鱼项目必须遵守的 API 设计规范。

## 1. 响应结构

所有 API 响应必须遵循以下 JSON 结构：

```json
{
  "error": 0,          // 错误码。0 表示成功，非 0 表示失败。
  "msg": "success",    // 结果或错误的描述信息。
  "data": { ... }      // 响应载荷（对象、数组或 null）。
}
```

- **HTTP 状态码**：无论成功或失败，始终返回 `200 OK`。应用层面的错误码通过 `error` 字段返回。
- **成功**：`error` 为 `0`，`msg` 通常为 "success" 或为空，`data` 包含请求的信息。
- **失败**：`error` 为非零整数（在 `xerr` 中定义），`msg` 包含错误描述，`data` 通常为 `null` 或空。

## 2. 错误处理

- **库**：使用 `github.com/douyu/jupiter/pkg/util/xerror` 进行错误处理。
- **定义**：在 `internal/pkg/util/xerr`（或类似位置）中定义特定的错误码。
- **编号**：遵守基于模块的错误码编号规则（例如：用户模块 3000+，资源模块 4000+）。
- **使用**：
  - 对于通用错误，直接使用 `xerror`。
  - 对于自定义错误，在 `xerr` 中定义并返回。

## 3. URL 路由与方法

- **路径参数**：**严禁使用**。不要使用像 `/users/:id` 或 `/orders/{order_id}` 这样的路径参数。
- **GET 请求**：
  - 用于检索数据（查询）。
  - 参数必须通过 **Query String** 传递（例如：`/users?id=123`）。
- **POST 请求**：
  - 用于创建、更新或复杂查询。
  - 参数必须通过 **Request Body**（JSON）传递。
- **更新操作**：
  - 使用 **POST** 方法。
  - 在资源路径后附加 `/update`（例如：`/users/update`）。
- **禁止的方法**：**不允许**使用 `PUT`、`DELETE`、`PATCH`。

### 路由前缀

斗鱼 Go 服务通常使用以下前缀来区分接口类型：

- **/mgapi/**：保留给 **移动端 APP** 接口（例如：`/mgapi/user/info`）。
- **/wgapi/**：保留给 **Web 端** 接口（例如：`/wgapi/user/info`）。
- **/api/**：当不需要特定前缀时，用于 **通用** 接口（例如：`/api/user/info`）。

**文档格式**：在编写通用接口文档时，使用格式 `接口地址：/api/your/endpoint`。

## 4. 示例

### 获取用户信息
**错误示例**：`GET /users/123`
**正确示例**：`GET /users/info?uid=123`

### 更新用户资料
**错误示例**：`PUT /users/123`
**正确示例**：`POST /users/update` Body: `{"uid": 123, "name": "New Name"}`

### 创建订单
**正确示例**：`POST /orders/create` Body: `{"product_id": 456, "count": 1}`

## 5. Go 实现示例

```go
type Response struct {
    Error int         `json:"error"` // 0 表示成功
    Msg   string      `json:"msg"`   // 错误信息
    Data  interface{} `json:"data"`  // 数据载荷
}

// 使用 Gin 的处理程序示例
func GetUserInfo(c *gin.Context) {
    uid := c.Query("uid")
    if uid == "" {
        // 始终返回 200 OK
        c.JSON(200, Response{
            Error: 3001, // 自定义错误码
            Msg:   "uid is required",
            Data:  nil,
        })
        return
    }

    // 成功
    c.JSON(200, Response{
        Error: 0,
        Msg:   "success",
        Data:  map[string]interface{}{"uid": uid, "name": "Test User"},
    })
}
```
