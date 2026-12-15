# 鉴权行为 MQ 与风控策略联动设计要点

用于 `dy_auth` / `dy_token` / C++ 会员服务一类的登录、Token 校验与 Token 生命周期风控事件。以用户当轮确认的生产边界和现有 RPC/proto 为准。

## 1. 先冻结生产边界

- 用户指定“只看某服务”时，只能从该服务的：对外 RPC、转调请求、回调结果推导事件。
- 不要复用被用户排除服务里的既有 MQ、操作枚举或字段，即使名字相似。
- 先列出真实可观察的操作，再设计枚举；不要加入生产方无法观察的 `PARTIAL`、`NOOP`、内部清理等状态。
- 若生产方只能看见下游响应，就只记录响应结果；不要把下游内部落库效果写成事实。

## 2. Schema 形状

- 默认使用扁平事件，避免先抽象成大而全的多层 `RequestContext/ClientContext/TokenContext`。
- 登录、Token 校验、Token 变更语义不同，优先拆成独立事件/Topic。
- 同一 `TokenVerifyRiskEvent` 可由 `dy_auth` 与 `dy_token` 在各自得到最终鉴权结果后生产；事件表达鉴权行为本身，不携带 `source`。
- 默认不携带 `event_id`。当前方案按 MQ 至少一次语义接受重复消息，不把不存在的事件 ID 写成消费幂等前提。若未来确有事件级去重需求，应先明确 ID 的生成方、稳定性和重试复用规则，再升级协议。
- 当前 V1 尚未发布时，删除字段后可连续重排 tag；协议一旦发布，删除字段必须保留或 `reserved` 原 tag，禁止复用。
- Token 变更事件同时保留：
  - `operation_type`：发生了什么 Token 操作；
  - `rpc_method`：哪个上游 Auth RPC 触发，用于区分登录、登出、改密、强制改密、注销等业务原因。
- 同一次业务请求可以同时产生登录事件和 Token 生成事件；每次实际下游 Token 变更调用产生一条 Token 变更事件。
- 当前收口口径中，三类新风控 MQ 均由 `dy_auth` 生产：`TokenVerifyRiskEvent` 由 `dy_auth` 在收到 Token 校验最终结果后发送；`dy_token` 保持现有鉴权 RPC、旧日志和业务逻辑不变，不新增 MQ 上报。
- 三类事件均不包含 `source`、`event_id` 和 `appid`。消费端按 MQ 至少一次语义容忍重复消息，不依赖事件内 ID 去重。
- 实际载荷为 JSON 时，proto3 只作为 Schema 文档：
  - 时间统一为 `int64 event_time`，使用 Unix 秒；禁止继续保留名称与语义不一致的 `event_time_ms`；
  - 账号类型、结果、失败原因和 Token 操作类型全部使用 `string`，值采用原枚举变量名的小写下划线形式；每个由枚举改为字符串的字段，都必须在字段注释中完整列出当前所有可选字符串（包括 `*_unknown`）；
  - 不定义 protobuf `enum`，不发送数字枚举值或大写枚举名称；消费者忽略未知字符串并回退到对应的 `*_unknown`；
  - `TokenVerifyRiskEvent` 删除 `operation_risk_level`、`operation_type` 和 `short_token_hmac`，字段号在未发布草案中连续重排；`VerifyShortTokenRequest` 不为此追加字段。Token 变更事件自己的字符串 `operation_type` 继续保留。
- 若协议尚未发布，删除字段后可连续重排字段号；若已经发布，则必须保留或 `reserved` 旧字段号，不得复用。

## 3. 四个公共客户端上下文字段

所有登录、Token 校验、Token 变更日志都必须携带：

```protobuf
int32 ct;
string client_ip;
string did;
string caller_ip;
```

语义固定：

- `ct`：发起本次行为的客户端类型，不是 Token 操作范围。
- `client_ip`：可信网关沿链路透传的最终操作发起者 IP。
- `did`：调用方透传的最终操作发起者设备 ID；在当前 CPP 会员服务口径中可直接上报。
- `caller_ip`：当前服务通过 `RpcController.remote_address()._ip` 看到的直接 RPC 对端 IP。

约束：

- `client_ip` 与 `caller_ip` 不能混用，也不能互相兜底。
- 删除 UID 全部 Token 时，`ct` 仍传真实发起端类型，不能用 `-1` 表示“全部”；操作范围由 `operation_type` 表达。
- 跨 CT 生成时，公共 `ct` 表示发起端，另设 `target_ct` 表示目标 Token CT。
- 现有请求缺 `ct/client_ip/did` 时，必须补上游协议和透传链路；MQ 生产阶段不得猜测、留空或复用其他字段。
- 后台管理/强制改密场景中，这三个字段描述原始操作发起者，不是目标用户最近一次登录设备。

## 4. 敏感字段口径

当前 CPP 会员服务方案的已确认口径：

- `phone`：手机号密码登录事件中直接上报明文手机号。
- `did`：不作为敏感字段，可直接上报。
- `password/password1/password2/salt`：全部不进入事件，也不设计密码派生 HMAC。
- `short_token/long_token`：禁止明文上报。
- `TokenVerifyRiskEvent` 不再上报 `short_token_hmac`；Token 鉴权事件只保留 UID、长 Token ID、客户端上下文和最终校验结果等非凭据字段。

不要把通用安全默认值覆盖用户已明确确认的业务口径。

## 5. Token 变更事件的真实操作集合

只从 `dy_auth` 可观察链路推导时，可收敛为：

```text
token_change_operation_type_generate_long_token
token_change_operation_type_generate_short_token
token_change_operation_type_exchange_long_token
token_change_operation_type_generate_token_for_other_ct
token_change_operation_type_renewal_long_token
token_change_operation_type_delete_long_token
token_change_operation_type_delete_all_token_by_uid
token_change_operation_type_delete_all_token_by_uid_and_ct
```

不要因为 `dy_token` 里存在其他 RPC/MQ，就自动加入强制修改短 Token、清理无效 Token等操作。

## 6. 上报时机与结果

- 在对应下游 TokenServer 回调中构造 Token 变更事件，不要统一等外层 Auth RPC 最终结束。
- 原因：Token 已生成后，后续用户绑定更新仍可能失败；外层 Auth 失败不等于 Token 生成失败。
- `result_code`：RPC 通信失败取 Controller 错误码；正常返回取下游 `response.result`。
- 改密/强制改密链路若外层业务为了兼容始终返回成功，Token 删除事件仍必须独立读取并记录下游真实结果。
- 若现有回调忽略 `response.result`，应补结果观察；不要从外层成功码推断 Token 删除成功。

## 7. 风控策略执行关系

- 风控侧维护画像；C++ 服务侧只执行有限动作，例如 `PASS`、`GEETEST_VERIFY`、`SMS_VERIFY`、`EMAIL_VERIFY`、`DENY`、`LOGOUT_TOKEN`、`TEMP_LOCK`。
- 若用户定义“高危操作请求实时风控接口、非高危操作读 Redis”为二选一，时序图必须用互斥分支表达，不要两个都执行。
- 登录/Token 校验失败时只上报行为事件；成功后再按风险等级选择实时接口或 Redis 策略。

## 8. 对外接口调整的落地规则

当三类事件要求 `ct/client_ip/did/caller_ip` 全量必填时，文档不能只改 MQ Schema，还要列出现有 RPC 的字段缺口和公共 proto 调整：

- `caller_ip` 不进入任何对外请求，由当前服务从 `RpcController.remote_address()._ip` 获取。
- `ct/client_ip/did` 缺失时追加到原始操作入口，不允许 MQ 生产阶段猜测或用其他字段兜底。
- proto2 风格的存量消息只在尾部追加字段号，不复用、重排既有字段；存在历史编号空洞时也从当前最大字段号之后追加。例如 `LogoutAuthReq` 当前最大字段号为 7，则新字段从 8 开始，不占用 2～5。
- 删除全部 Token 的接口也必须新增真实操作发起端 `client_type`；操作范围已经由 `DELETE_ALL_TOKEN_BY_UID` 表达，`ct` 不得填 `-1`。
- 跨 CT 生成时，公共 `ct` 表示发起端，`target_ct` 表示目标端；不要把目标 CT 填进公共 `ct`。
- 后台管理、强制改密等场景的 `client_ip/did/ct` 描述原始操作发起者，不是目标用户最近一次登录设备。

接口调整章节应至少按文件分组给出“消息名 / 新增字段 / 建议字段号”表，并明确升级顺序：公共 proto → 调用方透传 → 服务入口保存上下文 → 字段完整性指标清零 → 开启必填校验和 MQ。

## 9. 四部分飞书评审稿的推荐骨架

用户要求将鉴权风控协议整理为飞书文档时，若指定以下四部分，应严格保持一级章节顺序：

1. 密码登录相关：`PasswordLoginRiskEvent`、字段来源、结果映射、敏感字段和发送时机。
2. Token 流转：只从 `dy_auth` 推导的八类操作、`TokenChangeRiskEvent`、`rpc_method`、下游回调结果和流转时序图。
3. Token 鉴权：`TokenVerifyRiskEvent`、失败原因、最终结果发送时机，以及不携带长短 Token 或 Token HMAC 的安全边界。
4. 对外接口调整：公共上下文字段语义、按 proto 文件分组的消息改动、建议字段号、兼容上线顺序。

交付时使用用户身份和最小文档 scopes；创建后至少回读 outline，确认四个一级章节的顺序，再按关键词验证三个事件名和 `caller_ip`。文档含 Mermaid 时还要获取 whiteboard token、导出预览，检查参与者、中文、连线、截断和重叠，不能只确认创建命令成功。

## 10. 验收检查

- Schema 是否只使用指定生产边界能获得的字段？
- 是否误用了被用户要求忽略的旧 MQ/枚举？
- 三类事件是否都有 `ct/client_ip/did/caller_ip`？
- `ct` 是否仍表示发起端，而非删除范围？
- 是否明确区分 `client_ip` 和直接调用方 `caller_ip`？
- 是否遗漏现有 RPC 的上下文字段补链路？
- Token 变更结果是否来自下游回调，而非外层业务结果？
- 是否完全排除了明文 Token、密码及密码派生字段？
