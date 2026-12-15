# 飞书消息推送服务（feishu）

## 概述

飞书消息推送服务提供向飞书用户或群组发送消息的能力，支持多种消息类型：文本、Markdown、文本卡片、交互式卡片等。

通过内部统一推送网关 `dy-workspace-push-service` 调用，无需自行对接飞书 Open API。

**接口文档**：[飞书消息推送服务](https://doc.douyu.tv/ddse/preview/share/ad21ab0c8817147e2775?sid=1221&shareType=1)

> **⚠️ 接入申请**：调用前必须联系管理员提供应用名并完成后台配置，申请到 `appKey` 和 `appSecret`。线下环境可自行在后台创建，线上环境联系管理员创建。

## 服务地址

| 环境 | 地址 | 备注 |
|------|------|------|
| 线下 live | `http://dy-workspace-push-service.live.unp.oyw` | 测试环境 |
| 线上 | `http://dy-workspace-push-service-bj-g.prod.ali.oyw` | 生产环境 |
| 公网 | `https://push.douyucdn.cn` | 银联/未来城机房，办公网可测试，**线上禁止使用** |

## 配置

> **配置文件定位：** 在项目中搜索 `*.toml` 或 `minerva.resty` 关键字，定位现有配置文件

在配置文件中添加：

```toml
[minerva.resty.feishu]
    addr = "http://dy-workspace-push-service.live.unp.oyw"
    timeout = "5s"
    retryCount = 1
    debug = true
    enableTrace = true
    appKey = "your-app-key"          # 接入申请分配
    appSecret = "your-app-secret"    # 接入申请分配，禁止写入日志
```

**配置说明：**
- `appKey`：接入申请分配的应用 key，用于 URL 鉴权参数
- `appSecret`：接入申请分配的应用 secret，仅用于本地计算签名，禁止透传或打印

## API 接口

### 发送消息

```
POST /api/message/push?appKey={appKey}&sign={sign}&requestTime={requestTime}
Content-Type: application/json
```

## 鉴权规则

所有调用 `dy-workspace-push-service` 的请求，URL Query 中都必须携带鉴权信息：

```text
{url}?appKey={appKey}&sign={sign}&requestTime={requestTime}
```

| 参数 | 说明 |
|------|------|
| `appKey` | 接入申请分配的 key |
| `requestTime` | 请求时间戳，单位为秒，如 `1605237562` |
| `sign` | 签名字段，按下方规则计算 |

签名原文固定为：

```text
appSecret={appSecret}&appKey={appKey}&requestTime={requestTime}
```

签名值为签名原文的 MD5 小写十六进制结果。生成业务代码时必须统一封装签名 URL 方法，所有 `Post` 调用都使用该方法返回的路径，禁止直接请求 `/api/message/push`。

## 支持的消息类型

| 类型标识 | 消息类型 | msgType | 说明 |
|----------|----------|---------|------|
| `text` | 文本消息 | `text` | 纯文本，支持 `<at>` 标签 @ 用户 |
| `textcard` | 文本卡片 | `interactive` | 带标题、内容、跳转按钮的卡片 |
| `markdown` | Markdown | `interactive` | 支持 Markdown 格式的富文本卡片 |
| `card_obj` | 卡片模板模式 | `interactive` | 使用飞书卡片模板 ID + 变量渲染 |
| `card_json` | 卡片 JSON 模式 | `interactive` | 直接传入卡片 JSON 结构 |
| `replay_card_json` | 回复卡片 | `interactive` | 回复某条消息的卡片消息 |

## 请求参数

### SendWorkFeiShuMessageReq

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `oaUserIdList` | `List<Long>` | 否 | 接收消息的用户 OA UID 列表 |
| `groupKeyList` | `List<String>` | 否 | 接收消息的群 webhook key 列表 |
| `content` | `String` | 是 | 消息内容 |
| `msgType` | `String` | 否 | 消息类型，默认 `text` |
| `title` | `String` | 否 | 文本卡片标题（textcard 类型必填） |
| `url` | `String` | 否 | 文本卡片跳转地址 |
| `btntxt` | `String` | 否 | 文本卡片按钮文字 |
| `agentType` | `Integer` | 否 | 应用号类型 |
| `template_id` | `String` | 否 | 卡片模板 ID（card_obj 类型必填） |
| `template_version_name` | `String` | 否 | 卡片模板版本，默认 `1.0.0` |
| `template_variable_map` | `Map<String, Object>` | 否 | 卡片模板变量 |
| `replayTo` | `String` | 否 | 回复的消息 message_id |

**群 webhook key 说明**：
群链接为 `https://open.feishu.cn/open-apis/bot/v2/hook/bd7a20de-cea0-4eb3-8a55-4b36600b2454`，
只需传入 `bd7a20de-cea0-4eb3-8a55-4b36600b2454`。

## 调用示例

### 初始化

> **路径自动识别：** 
> 1. 在当前项目中搜索 `resty.StdNew` 或 `resty.Invoker`，定位现有 resty 客户端目录（通常为 `internal/pkg/resty/`）
> 2. 在该目录下新建 `feishu/` 子目录，创建 `feishu.go` 实现初始化
> 3. 若项目中无现有 resty 客户端，可参考 `internal/pkg/resty/` 或 `internal/pkg/hrpc/` 等目录结构新建

```go
package feishu

import (
    "context"
    "crypto/md5"
    "encoding/hex"
    "fmt"
    "net/url"
    "time"

    "git.dz11.com/vega/minerva/cfg"
    "git.dz11.com/vega/minerva/client/resty"
)

const pushMessagePath = "/api/message/push"

type Instance struct {
    client    *resty.Client
    appKey    string
    appSecret string
}

func NewInstance() *Instance {
    return &Instance{
        client:    resty.StdNew("feishu"),
        appKey:    cfg.GetString("minerva.resty.feishu.appKey"),
        appSecret: cfg.GetString("minerva.resty.feishu.appSecret"),
    }
}

func (i *Instance) pushPath() string {
    requestTime := time.Now().Unix()
    signSource := fmt.Sprintf("appSecret=%s&appKey=%s&requestTime=%d", i.appSecret, i.appKey, requestTime)
    sign := md5String(signSource)

    return fmt.Sprintf("%s?appKey=%s&sign=%s&requestTime=%d",
        pushMessagePath,
        url.QueryEscape(i.appKey),
        sign,
        requestTime,
    )
}

func md5String(s string) string {
    sum := md5.Sum([]byte(s))
    return hex.EncodeToString(sum[:])
}

// SendMessageReq 发送消息请求
type SendMessageReq struct {
    OaUserIdList        []int64                `json:"oaUserIdList,omitempty"`        // 用户 OA UID 列表
    GroupKeyList        []string               `json:"groupKeyList,omitempty"`        // 群 webhook key 列表
    Content             string                 `json:"content"`                       // 消息内容
    MsgType             string                 `json:"msgType,omitempty"`             // 消息类型，默认 text
    Title               string                 `json:"title,omitempty"`               // 文本卡片标题
    URL                 string                 `json:"url,omitempty"`                 // 跳转地址
    BtnTxt              string                 `json:"btntxt,omitempty"`              // 按钮文字
    TemplateID          string                 `json:"template_id,omitempty"`         // 卡片模板 ID
    TemplateVersionName string                 `json:"template_version_name,omitempty"` // 模板版本
    TemplateVariableMap map[string]interface{} `json:"template_variable_map,omitempty"` // 模板变量
    ReplayTo            string                 `json:"replayTo,omitempty"`            // 回复的消息 ID
}

// SendMessageResp 发送消息响应
type SendMessageResp struct {
    Code int    `json:"code"`
    Msg  string `json:"msg"`
}
```

> **注意**：以上所有类型和方法均属于同一个 `package feishu` 文件，生成代码时**不要重复声明 `package`**。以下调用示例中的方法也属于同一个包，直接追加到文件中即可。

## 依赖注入

> **检测项目依赖注入方式：** 搜索项目中是否存在 `wire.go` 或 `wire_gen.go` 文件。

### 方式一：使用 Wire

在 resty 客户端目录下的 `ProviderSet`（通常为同级的聚合文件，包含 `wire.NewSet`）中注册：

```go
var ProviderSet = wire.NewSet(
    feishu.NewInstance,
    // ... 其他 resty 实例
)
```

在服务层的 `Options` 结构体中引用：

```go
type Options struct {
    FeishuResty *feishu.Instance
    // ... 其他字段
}
```

### 方式二：不使用 Wire

参考项目现有客户端的初始化方式即可。

### 1. 发送文本消息

```go
func (i *Instance) SendText(ctx context.Context, content string, userIds []int64) error {
    req := &SendMessageReq{
        MsgType:      "text",
        Content:      content,
        OaUserIdList: userIds,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    if err != nil {
        return err
    }
    if resp.Code != 0 {
        return fmt.Errorf("feishu send failed: %s", resp.Msg)
    }
    return nil
}

// 调用示例
err := feishuClient.SendText(ctx, "这是一条测试消息", []int64{123456, 789012})
```

### 2. 发送群消息（@ 用户）

```go
func (i *Instance) SendToGroup(ctx context.Context, content string, groupKeys []string, atUserIds []int64) error {
    req := &SendMessageReq{
        MsgType:      "text",
        Content:      content,
        GroupKeyList: groupKeys,
        OaUserIdList: atUserIds,  // 同时传入会自动 @ 用户
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例 - 群 key 从 webhook URL 获取
// https://open.feishu.cn/open-apis/bot/v2/hook/bd7a20de-cea0-4eb3-8a55-4b36600b2454
// 只需传入: bd7a20de-cea0-4eb3-8a55-4b36600b2454
err := feishuClient.SendToGroup(ctx, "请处理此任务", []string{"bd7a20de-xxx"}, []int64{123456})
```

### 3. 发送 Markdown 消息

```go
func (i *Instance) SendMarkdown(ctx context.Context, content string, groupKeys []string) error {
    req := &SendMessageReq{
        MsgType:      "markdown",
        Content:      content,
        GroupKeyList: groupKeys,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例
content := `**告警通知**

- 服务：order-service
- 状态：<font color='red'>异常</font>
- 时间：2024-01-15 10:30:00`

err := feishuClient.SendMarkdown(ctx, content, []string{"告警群key"})
```

**Markdown 支持的语法**：
- 标题：`# 一级标题`、`## 二级标题`
- 加粗：`**文本**`
- 斜体：`*文本*`
- 链接：`[链接文字](URL)`
- 列表：`- 项目1`、`1. 项目1`
- 颜色：`<font color='red'>红色文字</font>`
- @ 用户：`<at id=用户ID></at>`

### 4. 发送文本卡片消息（带跳转按钮）

```go
func (i *Instance) SendTextCard(ctx context.Context, title, content, url, btnTxt string, userIds []int64) error {
    req := &SendMessageReq{
        MsgType:      "textcard",
        Title:        title,
        Content:      content,
        URL:          url,
        BtnTxt:       btnTxt,
        OaUserIdList: userIds,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例
err := feishuClient.SendTextCard(ctx,
    "工单通知",
    "您有一条新工单待处理\n\n**工单号**：WO202401150001\n**类型**：线上问题",
    "https://work.douyu.com/ticket/detail?id=WO202401150001",
    "查看详情",
    []int64{123456},
)
```

### 5. 发送卡片模板消息（card_obj）

```go
func (i *Instance) SendCardTemplate(ctx context.Context, templateID string, variables map[string]interface{}, userIds []int64) error {
    req := &SendMessageReq{
        MsgType:             "card_obj",
        TemplateID:          templateID,
        TemplateVersionName: "1.0.0",
        TemplateVariableMap: variables,
        OaUserIdList:        userIds,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例
variables := map[string]interface{}{
    "title":     "审批通知",
    "applicant": "张三",
    "amount":    "5000.00",
    "reason":    "出差报销",
}
err := feishuClient.SendCardTemplate(ctx, "AAqBxxxxxx", variables, []int64{123456})
```

### 6. 发送卡片 JSON 消息（card_json）

```go
func (i *Instance) SendCardJSON(ctx context.Context, cardJSON string, groupKeys []string) error {
    req := &SendMessageReq{
        MsgType:      "card_json",
        Content:      cardJSON,
        GroupKeyList: groupKeys,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例
cardJSON := `{
    "config": {"wide_screen_mode": true},
    "header": {
        "title": {"tag": "plain_text", "content": "告警通知"},
        "template": "red"
    },
    "elements": [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": "**服务**：order-service\n**状态**：异常"
            }
        }
    ]
}`
err := feishuClient.SendCardJSON(ctx, cardJSON, []string{"告警群key"})
```

### 7. 回复消息

```go
func (i *Instance) ReplyMessage(ctx context.Context, cardJSON, messageID string) error {
    req := &SendMessageReq{
        MsgType:  "replay_card_json",
        Content:  cardJSON,
        ReplayTo: messageID,
    }
    
    var resp SendMessageResp
    _, err := i.client.R().
        SetContext(ctx).
        SetBody(req).
        SetResult(&resp).
        Post(i.pushPath())
    
    return err
}

// 调用示例
err := feishuClient.ReplyMessage(ctx, cardJSON, "om_xxxxxxxxxxxxx")
```

## 错误码处理

| 错误码 | 说明 | 处理方式 |
|--------|------|----------|
| `99991663` | access_token 过期 | 自动重新获取 token 并重试 |
| `99991400` | 接口频率限制 | 等待 1 秒后重试 |
| `230020` | 接口频率限制 | 等待 1 秒后重试 |

## 注意事项

1. **鉴权必传**：所有请求 URL 必须携带 `appKey`、`sign`、`requestTime`，不得直接调用 `/api/message/push`
2. **签名安全**：`appSecret` 只用于本地计算 MD5 签名，禁止写入日志、错误信息或响应体
3. **时间戳单位**：`requestTime` 使用秒级时间戳，不是毫秒时间戳
4. **群 webhook key**：从群设置中获取 webhook URL，只需传入 URL 最后的 UUID 部分
5. **用户 ID**：使用 OA 系统的用户 ID（oaUid），非飞书 open_id
6. **@ 用户**：在群消息中，同时传入 `groupKeyList` 和 `oaUserIdList` 时会自动 @ 用户
7. **卡片模板**：使用 `card_obj` 类型需要先在飞书开放平台创建卡片模板
8. **频率限制**：飞书 API 有频率限制，高频场景建议使用消息队列削峰
9. **消息长度**：文本消息最大 4096 字符，卡片消息最大 30KB
