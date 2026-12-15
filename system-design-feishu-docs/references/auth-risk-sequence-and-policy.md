# 鉴权风控策略与时序图收口要点

用于后续整理 `dy_auth / dy_token` 或更抽象的“cpp会员服务”鉴权风控方案时复用。本笔记是领域知识卡；以用户当轮给出的文档和口径为准。

## 用户收口偏好

- 当用户要求“融合进已有飞书/wiki 文档中的时序图那部分”时，不要重写全文档；用 `docs +fetch --scope outline/section --detail with-ids` 定位目标章节和 `<whiteboard>` block，然后 `docs +update --command block_replace` 精准替换该画板。
- 时序图中的服务粒度要按用户口径选择：如果用户说“不用区分具体 dy_auth 和 dy_token，统一写 cpp会员服务”，图里只保留一个参与方 `cpp会员服务`，不要再出现 `dy_auth` / `dy_token` participant。
- 讨论策略位置时，优先表达为“前置粗拦截 + 后置精准判断”，不要简单写成全部校验前或全部校验后。

## 推荐时序语义

1. 请求进入 cpp会员服务，携带 `ip / ct / did / req_src / token声明字段`。
2. **前置阶段**：只做轻量粗拦截，不依赖可信 uid。
   - 可查 `ip / did / req_src` 维度 Redis。
   - 适合明确 `DENY` 或 `GEETEST_VERIFY`。
   - 不做账号画像、session/token 维度精准判断。
3. 执行密码校验或 token 校验。
4. 校验失败：
   - 上报 `PasswordLoginRiskEvent` 或 `TokenVerifyRiskEvent(result=FAILED)`。
   - 风控消费失败行为日志并更新短 TTL Redis 策略。
   - 不请求实时风控接口。
5. 校验成功：
   - 上报成功行为事件。
   - 后置查询 `token/session -> user -> device -> ip` 策略。
   - 此时 `uid / ct / long_token_id` 才是可信上下文，可做精准判断。
6. 仅当高危操作且 `operation_risk_level >= HIGH` 时请求实时风控接口。

## Mermaid 模板：抽象 cpp会员服务

```mermaid
sequenceDiagram
  participant C as Client / Biz
  participant S as cpp会员服务
  participant Redis as Risk Redis
  participant API as Risk API
  participant MQ as Risk MQ
  participant R as Risk Service

  C->>S: 密码登录 / token 校验请求，携带 ip、ct、did、req_src、token声明字段

  Note over S,Redis: 前置阶段：只做轻量粗拦截，不依赖可信 uid
  S->>Redis: 可选前置检查 ip / did / req_src
  alt 前置策略命中明确 DENY / GEETEST_VERIFY
    Redis-->>S: action
    S-->>C: 阻断 / 人机验证
  else 未命中或仅需继续校验
    S->>S: 密码校验 / token 校验

    alt 登录或 token 校验失败
      S->>MQ: PasswordLoginRiskEvent / TokenVerifyRiskEvent(result=FAILED)
      MQ->>R: 消费失败行为日志
      R->>Redis: 更新短 TTL 风控策略
      S-->>C: 登录或 token 校验失败，不请求实时风控接口
    else 登录或 token 校验成功
      S->>MQ: PasswordLoginRiskEvent / TokenVerifyRiskEvent(result=SUCCESS)
      MQ->>R: 消费成功/失败行为日志
      R->>Redis: 写入 token/user/device/ip 策略

      Note over S,Redis: 后置阶段：uid、ct、long_token_id 已可信，可做精准判断
      S->>Redis: 查询 token/session -> user -> device -> ip 策略
      Redis-->>S: PASS / 二次验证 / LOGOUT_TOKEN / DENY

      opt 高危操作且 operation_risk_level >= HIGH
        S->>API: RiskCheck(uid, ct, ip, did, long_token_id, req_src, operation_type)
        API-->>S: action / risk_level / reason / rule_id
      end

      S-->>C: PASS / 二次验证 / LOGOUT_TOKEN / DENY
    end
  end

  MQ->>R: 风控维护账号、设备、IP、session 风险画像
```
