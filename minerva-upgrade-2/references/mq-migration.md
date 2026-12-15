# vega/mq → minerva rocketmq/v2 迁移指南

## 目录

1. [概述](#概述)
2. [三种使用模式识别](#三种使用模式识别)
3. [Producer 迁移](#producer-迁移)
4. [Consumer 迁移](#consumer-迁移)
5. [消息构造迁移（Pattern B）](#消息构造迁移pattern-b)
6. [工具函数迁移](#工具函数迁移)
7. [配置文件变更](#配置文件变更)
8. [API 差异速查表](#api-差异速查表)
9. [minerva rocketmq/v2 标准模式](#minerva-rocketmqv2-标准模式)

## 概述

`vega/mq` 是基于旧版 rocketmq-client-go 的封装，API 使用接口类型（`MessageExt` 是接口，`Body()`/`MsgId()` 是方法）。minerva rocketmq/v2 是基于 `apache/rocketmq-client-go/v2` 的新封装，使用结构体类型（`*primitive.MessageExt` 是结构体，`Body`/`MsgId` 是字段）。

两者 API 差异很大，不能简单替换 import，需要逐个 consumer/producer 重写。

**涉及的 import 变更**：

| 旧 import | 新 import | 用途 |
|-----------|-----------|------|
| `git.dz11.com/vega/mq/api` | `git.dz11.com/vega/minerva/client/rocketmq` 或项目 `libs/rocketmq` | Producer/Consumer 初始化 |
| `git.dz11.com/vega/mq/api/model` | `github.com/apache/rocketmq-client-go/v2/primitive` | 消息类型 |

## 三种使用模式识别

实际项目中 vega/mq 的使用存在三种共存模式，需分别处理：

### Pattern A：旧 vega/mq 直接 API

直接使用 vega/mq 的 Producer/Consumer API，涉及 `rocketmq.MQProducer`、`rocketmq.InitRocketMQClientInstance`、`consumer.RegisterMessageListener` 等。

```go
// 特征：直接 import vega/mq/api 和 vega/mq/api/model
import (
    rocketmq "git.dz11.com/vega/mq/api"
    rocketmqm "git.dz11.com/vega/mq/api/model"
)
```

**迁移策略**：完全重写 Producer/Consumer 初始化和回调，见后续章节。

### Pattern B：仅消息构造

只使用 vega/mq 的消息模型（`rocketmqm.NewMessage()`）构造消息，通过已有的 producer 发送。

```go
// 特征：只 import vega/mq/api/model，用 NewMessage + SetTopic/SetBody
import rocketmqm "git.dz11.com/vega/mq/api/model"

msg := rocketmqm.NewMessage()
msg.SetTopic(topic)
msg.SetBody(body)
msg.SetTags(tag)
producer.Send(msg)
```

**迁移策略**：替换为 `producer.Send([]byte)` 或 `producer.SendWithTag([]byte, tag)`，无需构造消息对象。

### Pattern C：已有 libs/rocketmq wrapper

项目已有基于 minerva rocketmq 的 wrapper 层（如 `libs/rocketmq`），部分代码已经使用新 API。

**迁移策略**：无需修改，确认 wrapper 层功能完整即可。

**扫描命令**：

```bash
# 找出所有 vega/mq 使用位置
grep -rn 'vega/mq' --include='*.go' | grep -v vendor/
# 按模式分类
grep -rn 'InitRocketMQClientInstance\|NewDefaultMQPushConsumer\|RegisterMessageListener' --include='*.go' | grep -v vendor/  # Pattern A
grep -rn 'rocketmqm\.NewMessage\|\.SetTopic\|\.SetBody' --include='*.go' | grep -v vendor/  # Pattern B
```

## Producer 迁移

### 类型变更

```go
// 旧类型
var producer rocketmq.MQProducer

// 新类型
var producer *mrocketmq.Producer
```

### 初始化

```go
// ❌ 旧代码（Pattern A）
// 通常在全局变量或 init 函数中初始化
func getProducer() rocketmq.MQProducer {
    instance := rocketmq.InitRocketMQClientInstance(nameServerAddress)
    producer := rocketmq.NewDefaultMQProducer(producerGroup)
    instance.RegisterProducer(producer)
    instance.Start()
    return producer
}

// ✅ 新代码 — 使用 libs/rocketmq wrapper
import mrocketmq "libs/rocketmq"  // 或项目实际路径

func startProducer() *mrocketmq.Producer {
    p := mrocketmq.StdNewProducer("producerConfigName")
    if err := p.Start(); err != nil {
        panic("初始化 producer 失败: " + err.Error())
    }
    return p
}
```

### 发送消息

```go
// ❌ 旧代码 — 构造消息对象发送
msg := rocketmqm.NewMessage()
msg.SetTopic(topic)
msg.SetBody(body)
msg.SetTags(tag)
result, err := producer.Send(msg)  // 返回 (SendResult, error)

// ✅ 新代码 — 直接发送字节
err := producer.Send(body)                     // 只发 body，返回 error
err := producer.SendWithTag(body, tag)         // 带 tag 发送
err := producer.SendWithContext(ctx, body)      // 带 ctx 发送

// ✅ 需要 SendResult（如 MsgId）时
import "github.com/apache/rocketmq-client-go/v2/primitive"

msg := &primitive.Message{
    Topic: topic,
    Body:  body,
}
msg.WithTag(tag)
err := producer.SendMsg(msg)  // 使用 *primitive.Message
```

## Consumer 迁移

### 初始化

```go
// ❌ 旧代码
instance := rocketmq.InitRocketMQClientInstance(nameServerAddress)
consumer := rocketmq.NewDefaultMQPushConsumer(consumerGroup)
consumer.Subscribe(topic, "*")
consumer.RegisterMessageListener(callback)
instance.RegisterConsumer(consumer)
instance.Start()

// ✅ 新代码
import mrocketmq "libs/rocketmq"  // 或项目实际路径

c := mrocketmq.StdNewPushConsumer("consumerConfigName")
c.Subscribe(topic, func(ctx context.Context, ext *primitive.MessageExt) error {
    // 处理消息
    return nil  // 返回 nil 表示消费成功
})
c.Start()
```

### 回调函数签名对比

```go
// ❌ 旧签名
func(messageList []rocketmqm.MessageExt) rocketmqm.ConsumeConcurrentlyResult {
    for _, msg := range messageList {
        data := msg.Body()    // 方法调用（接口）
        id := msg.MsgId()     // 方法调用（接口）
        // ...处理消息
    }
    return rocketmqm.ConsumeConcurrentlyResult{
        ConsumeConcurrentlyStatus: rocketmqm.CONSUME_SUCCESS,
        AckIndex:                  len(messageList) - 1,
    }
}

// ✅ 新签名 — 单条消息处理
func(ctx context.Context, ext *primitive.MessageExt) error {
    data := ext.Body     // 字段访问（结构体）
    id := ext.MsgId      // 字段访问（结构体）
    // ...处理消息
    return nil           // nil = 成功，error = 失败重试
}
```

### 消息字段映射

| 旧（vega/mq 接口） | 新（primitive.MessageExt 结构体） |
|---------------------|----------------------------------|
| `msg.Body()` | `ext.Body`（`[]byte`） |
| `msg.MsgId()` | `ext.MsgId`（`string`） |
| `msg.Topic()` | `ext.Topic`（`string`） |
| `msg.Tags()` | `ext.GetTags()`（`string`） |
| `msg.Keys()` | `ext.GetKeys()`（`string`） |
| `msg.Properties()` | `ext.GetProperties()`（`map[string]string`） |

### 消费结果映射

| 旧（vega/mq） | 新（libs/rocketmq） |
|---------------|---------------------|
| `ConsumeConcurrentlyResult{Status: CONSUME_SUCCESS}` | `return nil` |
| `ConsumeConcurrentlyResult{Status: RECONSUME_LATER}` | `return errors.New("...")` |

## 消息构造迁移（Pattern B）

Pattern B 只使用 vega/mq 的消息模型，不涉及 Consumer：

```go
// ❌ 旧代码
import rocketmqm "git.dz11.com/vega/mq/api/model"

msg := rocketmqm.NewMessage()
msg.SetTopic(topic)
msg.SetBody(body)
msg.SetTags(tag)
producer.Send(msg)

// ✅ 新代码 — 无需构造消息对象
producer.SendWithTag(body, tag)

// ✅ 如果需要更多控制（如 Keys、Properties）
import "github.com/apache/rocketmq-client-go/v2/primitive"

msg := &primitive.Message{
    Topic: topic,
    Body:  body,
}
msg.WithTag(tag)
msg.WithKeys([]string{key})
producer.SendMsg(msg)
```

## 工具函数迁移

项目中常有封装的 MQ 工具函数（如 `mq_utils.StartConsumer()`），也需要一并迁移：

```go
// ✅ 新版 StartConsumer 工具函数
import mrocketmq "libs/rocketmq"

func StartConsumer(name, topic string, handler func(ctx context.Context, ext *primitive.MessageExt) error) {
    c := mrocketmq.StdNewPushConsumer(name)
    c.Subscribe(topic, handler)
    c.Start()
}
```

## 配置文件变更

从 vega/mq 迁移后，每个 consumer/producer 需要在 TOML 配置文件中有对应 section：

```toml
# 旧配置（代码中硬编码，通常在 cfg 中读取 rmq.cluster1/cluster2 等）
[rmq]
  cluster1 = "nameserver1:9876"
  cluster2 = "nameserver2:9876"

# 新配置（minerva rocketmq 标准格式）
[minerva.rocketmq.producerName]
  addr = ["nameserver1:9876"]
  topic = "topicName"

[minerva.rocketmq.consumerName]
  addr = ["nameserver1:9876"]
  topic = "topicName"
  group = "consumerGroupName"
  # subExpression = "*"   # 可选，默认 "*"
```

> ⚠ **必须通知运维同步修改部署配置文件**，否则新代码无法连接到 RocketMQ。

**配置名命名规范**：使用 camelCase，如 `orderProducer`、`auditConsumer`。

## API 差异速查表

| 维度 | vega/mq | minerva rocketmq/v2 / libs/rocketmq |
|------|---------|--------------------------------------|
| **消息类型** | `rocketmqm.MessageExt`（接口） | `*primitive.MessageExt`（结构体） |
| **Body 访问** | `msg.Body()`（方法） | `ext.Body`（字段） |
| **MsgId 访问** | `msg.MsgId()`（方法） | `ext.MsgId`（字段） |
| **消费结果** | `ConsumeConcurrentlyResult{Status, AckIndex}` | `error`（nil=成功） |
| **Producer 初始化** | `InitRocketMQClientInstance` + `RegisterProducer` + `Start` | `StdNewProducer(name)` + `Start()` |
| **Consumer 初始化** | `NewDefaultMQPushConsumer` + `Subscribe` + `RegisterMessageListener` + `RegisterConsumer` + `Start` | `StdNewPushConsumer(name)` + `Subscribe(topic, handler)` + `Start()` |
| **发送方式** | `producer.Send(rocketmqm.Message)` → `(SendResult, error)` | `producer.Send([]byte)` → `error` |
| **带 Tag 发送** | `msg.SetTags(tag)` + `producer.Send(msg)` | `producer.SendWithTag([]byte, tag)` |
| **NameServer** | 代码中硬编码地址 | 配置文件 `minerva.rocketmq.<name>.addr` |
| **回调签名** | `func([]MessageExt) ConsumeConcurrentlyResult` | `func(ctx, *MessageExt) error` |
| **消费模式** | 批量消费（`[]MessageExt`） | 单条消费（`*MessageExt`） |

## minerva rocketmq/v2 标准模式

如果不使用 libs/rocketmq wrapper，直接使用 minerva rocketmq/v2 的标准初始化模式：

```go
import (
    rocketmq "git.dz11.com/vega/minerva/client/rocketmq"
    "go.uber.org/zap"
)

// 使用 StdConsumerConfig/StdProducerConfig 读取 TOML 配置
func New() InstanceInterface {
    ins := &Instance{
        consumer: rocketmq.StdConsumerConfig("orderpel").Build(),
        producer: rocketmq.StdProducerConfig("peacematchopen").Build(),
    }
    if err := ins.producer.Start(); err != nil {
        log.L(context.Background()).Panic("初始化 producer 失败", zap.Error(err))
        return nil
    }
    return ins
}
```

与 libs/rocketmq wrapper 的区别：
- `StdConsumerConfig`/`StdProducerConfig` 返回 config builder，需 `.Build()` 创建实例
- `StdNewProducer`/`StdNewPushConsumer` 是简化版，直接返回可用实例

两种方式都从 `[minerva.rocketmq.<name>]` 读取配置。
