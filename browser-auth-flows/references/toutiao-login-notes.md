# Toutiao creator login notes

## Scenario
Logging into Toutiao Creator Platform (`mp.toutiao.com`) for the user through Hermes browser automation.

## Durable lessons
- The login page exposes both SMS-code login and QR login at the same time; inspect the page before deciding which fields/buttons to use.
- If the user is away from the computer, sending a screenshot of the QR code is the fastest viable handoff.
- For SMS login, the practical order is: fill phone number -> tick agreement checkbox -> click `获取验证码` -> wait for user to relay the OTP.
- When the browser tool drops to `about:blank`, the right recovery is: re-open the auth URL, refresh snapshot, then re-enter the phone number and re-tick the agreement checkbox.
- Empty snapshots often mean the page state is gone, not that the site removed the login form.

## Do not preserve
- Any phone number beyond the current session
- Any OTP / verification code
- Any auth URL parameters or device-style codes

## Handy verification cues after success
- URL leaves `/auth/page/login`
- The page shows creator-center / profile backend content instead of `验证码登录` and `扫码登录`
