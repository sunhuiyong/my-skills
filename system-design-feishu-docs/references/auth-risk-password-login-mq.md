# dy_auth 密码登录风控 MQ 设计要点

用于后续整理“密码登录行为上报风控 MQ”。以 `dy_auth` 当前对外 RPC 和用户当轮确认口径为准。

## 代码事实与边界

`LoginAuthByPassword1Req` 当前可提供：

```text
uid / nickname / email / phone / password1 / client_type /
long_token_expired_time / vec_biz_info / client_ip / appid / req_src
```

当前请求没有 `did`。如果所有日志要求客户端上下文完整，上线前必须给请求补 `did` 并由可信调用链透传，不能在 MQ 生产阶段猜测。

来源服务固定为 `dy_auth`；不要把 package、Topic、文档或图写成 yuba，也不要从 `dy_token` 旧 MQ 反推密码登录字段。

## 当前已确认的字段口径

```protobuf
message PasswordLoginRiskEvent {
  int64 event_time_ms = 1;
  uint32 appid = 2;
  string req_src = 3;
  LoginAccountType account_type = 4;
  uint32 uid = 5;
  string nickname = 6;
  string phone = 7;        // 手机号登录时直接上报明文手机号
  int32 ct = 8;
  string client_ip = 9;    // 最终用户 IP，可信链路透传
  string did = 10;         // 必填，需补上游 RPC
  LoginResult result = 11;
  LoginFailReason fail_reason = 12;
  string caller_ip = 13;   // 当前生产服务 RPC Controller 看到的直接调用方 IP
}
```

硬约束：

- `phone` 直接上报明文，不使用 `phone_hmac`。
- 不上报 `password/password1/password2/salt`，也不设计 `password1_hmac` 或其他密码派生字段。
- `did` 可直接上报，但为必填，不再是“拿不到就省略”。
- `client_ip` 与 `caller_ip` 必须同时存在且语义不同：前者来自可信透传，后者来自当前连接，不能互相替代。
- `ct/client_ip/did/caller_ip` 是所有登录、Token 校验和 Token 变更事件的公共必填上下文。
- 当前三类事件都不携带 `source`：生产服务是实现边界，不是事件业务语义；Token 鉴权尤其允许 `dy_auth` 与 `dy_token` 共同生产同一事件。
- 当前三类事件都不携带 `event_id`，消费端按 MQ 至少一次语义处理可能的重复消息，不虚构事件级幂等保证。
- 若用户说“先不用写飞书 / 先看最终 proto”，只在聊天或本地 schema 中收口，不自动写飞书。

## 上报时机

- 密码登录成功和失败都上报。
- 在最终登录结果确定后构造一次，避免查询、脏昵称回退等中间路径重复发送。
- Token 生成另由独立 Token 变更事件记录；同一次登录可以同时产生密码登录事件和 Token 生成事件。
