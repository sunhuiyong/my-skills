# Migrated skill package: web-authentication-automation

This reference preserves the former `web-authentication-automation` skill after consolidation into `software-quality-and-delivery`. Support files, if any, were copied under `references/web-authentication-automation/...`; relative links in the original text were rewritten on a best-effort basis.

---

---
name: web-authentication-automation
description: Automate common website login/auth flows with browser tools, including SMS codes, QR login, and anti-bot verification handoff.
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [browser, authentication, login, sms, qr, captcha, troubleshooting]
---

# Web Authentication Automation

## When to use

Use this skill when a user asks you to log into a website on their behalf or guide a live login flow in the browser, especially when the site uses:

- SMS verification codes
- QR-code login
- account/password login
- anti-bot or human-verification gates
- multi-step creator/admin dashboards after login

This skill is for **interactive login execution**, not just explaining how login works.

## Core principles

1. **Do the mechanical parts immediately.** Open the page, choose the right tab, fill visible fields, click obvious buttons.
2. **Keep the user in the loop only for human-only steps.** Typical human-only steps are receiving an SMS, approving on mobile, scanning a QR code, or solving a challenge that requires unavailable interactions.
3. **Re-verify page state after every major click.** Login pages often replace DOM nodes or open overlays, so old refs can become invalid.
4. **Treat blank snapshots as a recoverable state, not a dead end.** Check the real URL/page state, then re-navigate and reacquire refs.
5. **Distinguish between “message not sent” and “sent but not received.”** If an anti-bot challenge appears before countdown/success text, the code likely was never sent.

## Recommended workflow

### 1. Establish the actual page state

After navigating, verify with both the page snapshot and page JS state.

Check for:
- current URL
- page title
- whether the body is empty
- whether the expected login form exists

If the snapshot is empty or suspicious, inspect page state before assuming failure.

### 2. Identify the login mode

Common choices:
- SMS / phone verification
- QR login
- password login
- third-party identity providers

Default to the mode the user requested. If they say “use phone verification,” do that directly rather than asking again.

### 3. Execute the browser-only steps

Typical sequence:
- fill the phone/email/account field
- check required consent boxes
- click “Get code” / “Next” / “Login”
- watch for overlays, iframes, or error text

### 4. Immediately inspect the result of “Get code”

Do not assume the code was sent.

Look for one of these outcomes:
- success/countdown text
- inline error message
- anti-bot challenge overlay
- captcha iframe
- redirect to another step

If the site presents a challenge **before** a resend countdown or success state, conclude that the message is still blocked pending verification.

### 5. Handle anti-bot challenges systematically

Use all three views when needed:
- accessibility snapshot for clickable refs
- page JS/console inspection for iframe existence, current URL, and text
- visual screenshot analysis for captcha type and layout

Useful indicators:
- a new iframe appears after requesting a code
- central modal with puzzle/slider imagery
- text like “请完成下列验证后继续” or equivalent human-verification instructions

### 6. If the challenge is solvable with available interactions, try once

Examples:
- click a refresh control
- click a close button
- retry the send action after dismissing a stale/expired overlay

Only attempt actions the toolset can actually perform.

### 7. If the challenge requires unsupported human interaction, hand off just that step

Examples include:
- press-and-hold / drag slider puzzles
- complex image selection challenges
- mobile approval prompts

In that case:
- explain that login is blocked at the challenge step
- tell the user exactly what to do next
- stay ready to resume immediately after they complete it
- once the user reports success or shares the SMS code, continue the flow without re-asking prior context

Do **not** abandon the task just because one step needs the user.

### 8. After successful authentication, verify landing state

Confirm you are actually inside the target dashboard or authenticated area before proceeding with the user’s real task.

Check for:
- dashboard URL/path
- authenticated nav items
- creation/publish controls
- profile/account identity markers

## Troubleshooting patterns

### Flow recovery after state loss or about:blank

Browser-driven login sessions can silently lose page state after a rerender, redirect, or browser-session hiccup.

Recovery rules:
1. inspect `location.href`, `document.title`, and whether `document.body` is empty
2. if the page is really `about:blank` or otherwise blank, re-open the exact login URL instead of trying to recover with stale refs
3. reacquire a fresh snapshot before any more clicks
4. restore transient state such as phone number inputs, selected login mode, and required consent checkboxes
5. continue from the current live mode (SMS, QR, password) rather than assuming the earlier DOM is still present

This pattern is common enough to treat as a first-class recovery path, not an edge case.

### Mode-specific execution rules

For multi-mode login pages, explicitly read the live mode before acting:
- SMS / OTP login: fill the phone number, tick required agreements, trigger code send, then confirm whether a countdown/success state or a verification gate appeared
- QR login: if the user needs to act from a phone, send a screenshot immediately as the handoff artifact rather than narrating the page
- Password login: fill and submit, then verify whether the site inserted a secondary challenge or redirected into the authenticated area

Do not let visible QR expiry text or other inactive-tab signals distract from the currently active login mode.

### Empty snapshot or black screenshot after prior success

Symptoms:
- browser snapshot becomes empty
- screenshots are black/blank
- page seems to have disappeared

Recovery:
1. inspect `location.href`, `document.title`, and whether `document.body` is empty
2. if the page is really `about:blank` or body is empty, re-navigate to the known login URL
3. reacquire fresh refs from a new snapshot
4. re-enter the current form state if needed

Do not keep clicking stale refs after a blank-state transition.

### Refs become invalid after input/click

Cause:
- login UIs frequently rerender the form or replace DOM nodes

Recovery:
1. refresh the snapshot
2. reacquire refs
3. continue from the current visible state

### User says “I didn’t receive the SMS”

Check whether the site actually sent it.

Interpretation guide:
- countdown / resend timer visible → code was probably sent
- challenge modal shown, no countdown → code probably not sent yet
- inline rate-limit / failure text → report that exact block to the user

### Captcha embedded in iframe

Treat iframe appearance after the send-code click as strong evidence of a verification gate.

Use:
- JS inspection to confirm iframe presence and approximate position
- vision to identify captcha type and user-facing controls
- snapshot to find any close/refresh buttons surfaced in the accessibility tree

## Communication pattern with the user

Be concise and operational:
- state what happened
- state whether the code was actually sent
- if blocked, name the exact blocker
- ask only for the next human input needed

Good examples:
- “短信还没发出去，页面先弹了滑块验证。”
- “你完成滑块后，把收到的验证码发我，我继续替你填。”
- “我已经重新打开登录页并填好手机号，现在卡在人机验证这一步。”

## Pitfalls

- Assuming a code was sent just because “Get code” was clicked
- Continuing to use stale refs after the page rerenders
- Treating blank snapshots as unrecoverable instead of checking `about:blank`
- Asking the user to repeat context you can recover from the live page state
- Declaring failure before checking whether an iframe-based verification modal appeared

## Support files

- `references/web-authentication-automation/references/web-authentication-automation/references/bytedance-login-captcha.md` — concrete cues from a ByteDance/Toutiao login flow: blank-state recovery, captcha iframe detection, and SMS-send interpretation.
- `references/web-authentication-automation/references/web-authentication-automation/references/toutiao-login-notes.md` — narrower Toutiao creator login notes covering QR-vs-SMS mode reading, agreement-checkbox ordering, and direct re-navigation after `about:blank` state loss.

## Outcome standard

A login task is only complete when one of these is true:
- the browser is verified to be inside the authenticated target area, or
- the task is paused at a clearly identified human-only step and the user knows the exact next action.
