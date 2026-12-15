# ByteDance / Toutiao login flow notes

Session-derived notes for websites under the ByteDance/Toutiao login stack.

## Observed durable patterns

### 1. After clicking SMS send, verify whether the platform inserted a captcha iframe

A reliable signal of verification gating was the appearance of a central iframe after clicking “获取验证码”.

Interpretation:
- If a captcha iframe/modal appears, the SMS has not completed sending yet.
- Do not tell the user “the SMS should arrive soon” unless you also see a resend countdown or equivalent success state.

### 2. Distinguish QR refresh issues from SMS flow issues

The same login page may show QR-code expiry text like “二维码已失效点击刷新” while the SMS flow is active.

Do not confuse expired QR status with the phone-code result. Inspect the currently active login flow and the overlay state.

### 3. Blank browser states are recoverable

In this flow, the browser sometimes fell into:
- empty accessibility snapshot
- black screenshot
- `about:blank`

Recovery pattern:
1. inspect URL/title/body
2. if blank, navigate directly back to the known login URL
3. reacquire refs
4. restore current inputs
5. retry the user-requested step

### 4. DOM refs can shift after retry

After re-navigation or verification overlay changes, refs for the same semantic controls changed (for example, phone input / get-code button / consent checkbox got new ref ids).

Always reacquire refs immediately before continuing.

### 5. With click/type-only browser tooling, slider captcha is effectively a human handoff step

Useful automation actions before handoff:
- fill the phone number
- tick agreement checkbox
- click send-code to trigger the real gate
- detect whether the blocker is captcha vs send failure
- close a stale captcha and retry once

But if the active challenge requires press-and-drag slider control, report that it is blocked on human interaction rather than claiming the SMS failed.

## Suggested wording to user

- “短信还没发出去，页面先弹了滑块验证。”
- “你先把滑块过一下，短信到了把验证码发我，我马上继续。”
- “我确认不是短信通道报错，而是人机验证拦住了发送动作。”
