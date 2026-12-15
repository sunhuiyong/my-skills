# CPP 会员服务鉴权风控联动方案要点

用于后续整理 `dy_auth / dy_token / cpp会员服务` 鉴权风控联动文档时复用。以用户当轮修订为准，本文件记录本次收口后的领域约定与文档编辑坑点。

## 命名与边界

- 文档标题推荐：`CPP 会员服务鉴权风控联动方案`。
- 对外讲解时统一称为 `cpp会员服务`，时序图中不要拆成 `dy_auth` 和 `dy_token` 两个参与方，除非用户明确要求看内部模块。
- 范围不是 yuba；不要把 package、服务来源或标题写成 yuba。

## 已收口的 MQ

三类事件的最终公共口径：实际载荷为 JSON，`event_time` 使用 Unix 秒；不包含 `event_id/source/appid`；类别、结果、失败原因和 Token 操作类型均使用小写下划线字符串，不定义 protobuf `enum`。草案未发布时删除字段后连续重排 tag，已发布协议则保留或 `reserved` 旧 tag。

### PasswordLoginRiskEvent

- 基于 `LoginAuthByPassword1Req` 选字段，尽量扁平，不做复杂 `RequestContext/ClientContext/AccountContext` 嵌套。
- 覆盖手机号、昵称密码登录；成功和失败都上报。
- 关注字段：`event_time/req_src/account_type/uid/nickname/phone_hmac/ct/ip/did/result/fail_reason/password1_hmac`。
- 手机号用 `phone_hmac`；昵称按用户版本保留明文；`did` 用户明确认为不敏感，可直接上报。
- `password1_hmac` 仅预留，默认不填，等风控确认是否需要做同密码撞多账号聚合。

### TokenVerifyRiskEvent

### TokenVerifyRiskEvent

- 仅由 `dy_auth` 在收到最终 Token 校验结果后生产；`dy_token` 保持现有 RPC 和业务逻辑不变。
- `short_token` 不明文上报，使用 `short_token_hmac`。
- `did` 可直接上报。
- 当前事件不包含 `operation_risk_level` 和 `operation_type`，也不再为 `VerifyShortTokenRequest` 追加这两个字段。高危操作实时风控与非高危操作 Redis 策略的分支属于业务策略链路，不进入 Token 鉴权 MQ Schema。

## 风控执行路径

用户最终修正：**高危操作请求实时风控接口，非高危操作从 Redis 读取风控策略，二者是二选一，不要两个都做。**

推荐流程：

1. cpp会员服务执行密码/token 校验。
2. 校验失败：上报 MQ，不请求实时风控接口，也不读取执行策略。
3. 校验成功：上报 MQ。
4. 若 `operation_risk_level >= HIGH`：请求实时风控接口，根据返回动作执行。
5. 否则：读取 Redis 策略，根据 `PASS/二次验证/LOGOUT_TOKEN/DENY` 执行。

## 风控画像与策略

风控侧维护画像，cpp 服务侧只执行动作，不理解复杂模型：

- `account_value_level`：等级、余额、主播、公会、管理员身份。
- `account_risk_level`：撞库、疑似盗号、token 泄露。
- `operation_risk_level`：扣鱼翅、提现、改绑、改密等操作风险。
- `session_risk_level`：新设备、异地、受限态、异常复用。
- 常用 `did` 集合、常用 IP / 地理位置。

Redis 策略可按 `user/device/ip/token(session)` 维度写短 TTL 决策；实时接口用于提现、扣鱼翅、改绑、改密等低频高危操作。

## 文档编辑注意

- 用户要求“先不用写飞书”时只在聊天里给 proto；确认后再写文档。
- 用户让“融合进时序图那部分”时，用 `docs +fetch --scope outline/section --detail with-ids` 定位章节，优先替换对应 `<whiteboard>`，不要全文覆盖。
- wiki URL 传给 `docs +fetch/+update` 可自动解析到底层 docx；回读验证时检查目标段落内容而不是只看命令成功。