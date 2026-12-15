---
name: browser-auth-flows
description: Complete and recover browser-based authentication flows in Hermes, including SMS OTP, QR-code handoff, and state-loss recovery.
---

# Browser Auth Flows

## When to use
Use this skill when a task requires logging into a website through Hermes browser automation, especially if the flow includes:
- SMS / email one-time codes
- QR-code login that must be completed on the user's phone
- Consent checkboxes before sending codes
- Fragile page state where refs become invalid or the page falls back to `about:blank`

## Outcome
Get the user authenticated with the least friction possible, while keeping the session recoverable if the browser state resets.

## Workflow
1. **Open the login page directly**
   - Navigate to the exact login URL when possible, not just the site home page.
   - Prefer the specific auth route if the homepage redirects there anyway.

2. **Read the current login mode from the page**
   - Use the browser snapshot to identify whether the page is in SMS-code, password, QR, or third-party login mode.
   - Do not assume the current mode from a previous snapshot; refs can change after navigation.

3. **For SMS / OTP login**
   - Fill the phone number.
   - Tick any required agreement checkbox before requesting the code.
   - Click the send-code button.
   - Tell the user the code was requested and ask them to send the code back.
   - After the user provides the code, fill it immediately and submit.

4. **For QR login**
   - If the user is away from the computer, capture a browser screenshot and send it as `MEDIA:/absolute/path/to/file`.
   - Ask the user to scan and confirm once complete.
   - Do not block on extra explanation if the next obvious action is to provide the QR image.

5. **If refs fail or the page looks empty**
   - Check page state programmatically.
   - If `location.href` is `about:blank`, `document.title` is empty, or `document.body` is empty, re-navigate to the login URL immediately.
   - Reacquire a fresh snapshot after re-navigation.
   - Re-enter any transient form state such as phone numbers or checkboxes.
   - Never reuse stale refs after a reset.

6. **Continue obvious next steps without redundant reconfirmation**
   - If the user already chose SMS login, proceed to request the code.
   - If the user already chose QR login, proceed to send the QR screenshot.
   - Only ask for user input when the user must perform an out-of-band action (scan QR, read SMS code, complete mobile confirmation, solve CAPTCHA).

7. **Verify success**
   - Confirm the page left the login route and entered the authenticated dashboard / creator backend.
   - Verify with both URL/title and visible page text, not just a click succeeding.

## Pitfalls
- **Stale refs after navigation**: a previously valid ref can become unusable after rerender or navigation. Always refresh the snapshot before retrying.
- **Silent reset to `about:blank`**: if a screenshot comes back black or the page becomes empty, inspect the live page state and re-navigate rather than clicking blindly.
- **Consent checkbox required**: many Chinese sites require agreement acceptance before OTP dispatch; missing this can make the send-code button appear to do nothing.
- **OTP / device-code sensitivity**: do not store or restate one-time codes in durable memory or skills. Treat them as transient secrets.

## Verification checklist
- Login page no longer visible
- URL changed away from auth route
- Dashboard / account / creator text is present
- If relevant, account avatar/name or creator-center navigation is visible

## Files
- `references/toutiao-login-notes.md` — concrete notes from a Toutiao creator login session showing the recovery pattern and user-handoff points.
