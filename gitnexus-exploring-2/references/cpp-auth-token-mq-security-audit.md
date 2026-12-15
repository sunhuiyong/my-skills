# C++ Auth/Token MQ Security Audit Pattern

Use this reference when exploring C++ authentication/token services for MQ payload safety, login-risk reporting, or Redis-based risk controls.

## Search strategy

1. Find all MQ producers first:
   - `send_message_mq(`
   - topic constants such as `CTID_TOKEN_INFO`, `CTID_TOKEN_INFO_EVENT`, `CTID_BAN_INFO`
   - protobuf event names such as `TokenOperationEvent`
2. For each producer, inspect the exact payload construction, not only the topic name:
   - JSON assignments like `v_obj["st"] = ...`, `v_obj["lt"] = ...`
   - protobuf setters like `event.set_long_token_id(...)`
3. Check logs next to MQ sends. Sensitive values often leak through `DY_DEBUG_LOG(... json.c_str())` even if the MQ is later fixed.
4. Distinguish request-flow MQ from lifecycle-event MQ:
   - request-flow MQ may be emitted before validation/result and may include raw request credentials/tokens
   - lifecycle-event MQ is often emitted only after success and may include only metadata
5. Inspect service proto/request types to determine whether fields are bearer credentials (`long_token`, `short_token`, password hashes) or metadata (`uid`, `client_type`, `long_token_id`, `biz_type`, `expire_time`).

## Security classification

Treat as sensitive/high-risk if MQ/log payload includes:
- `long_token`, `short_token`, `password`, `password1`, `password2`, `pw1`, `ltk`, `stk`, `lt`, `st`
- full request debug strings that may include the above

Treat as lower risk but still internal if payload includes only:
- `uid`, `client_type`, `long_token_id`, `biz_type`, `expire_time`, `operation_type`, timestamps

## Recommended answer shape

When asked whether MQ has sensitive token exposure, answer with:

1. A table comparing topics: purpose, format, send timing, payload fields, and exposure risk.
2. File/line evidence for each sensitive field assignment.
3. A clear verdict:
   - lifecycle protobuf event with only IDs/metadata: lower risk
   - JSON/request-flow MQ containing `st`/`lt`: high risk
4. Remediation:
   - replace raw token fields with `*_hash` using a one-way hash such as SM3/SHA-256
   - remove raw JSON from debug logs or log a masked version
   - do not reuse old request-flow MQ for risk events if it lacks result/error code; create a dedicated risk-event MQ or tag
   - never publish plaintext bearer tokens to broad analytics topics

## Integration pattern for risk reporting

- Password/login failures belong in the auth service where password validation happens.
- Token verification failures belong in the token service where the authoritative mismatch/expired/not-found result is known.
- If auth proxies token verification, avoid duplicate reporting: let token service report token validation failures; auth can report RPC timeout/failure separately.
- For Redis risk policy checks, start with UID-scoped policy reads in auth flows before issuing or returning login state; only add token-service checks if callers can bypass auth and call token verification directly.
