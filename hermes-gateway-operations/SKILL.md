---
name: hermes-gateway-operations
description: Diagnose and operate Hermes Agent messaging gateway services across platforms such as Feishu/Lark, Telegram, Discord, and API server. Use when gateway replies fail, platform messages show provider/model errors, launchd/systemd service state is stale, or the user asks to restart, verify, or troubleshoot Hermes Gateway.
version: 1.0.0
created_by: agent
---

# Hermes Gateway Operations

Use this for operational troubleshooting of Hermes Agent's messaging gateway, especially when a platform message (Feishu/Lark, Telegram, Discord, etc.) returns an error instead of an assistant response.

## Fast diagnosis loop

1. Load the canonical `hermes-agent` skill/docs first for up-to-date commands; this skill adds operational patterns, not a replacement for official docs.
2. Check current config without exposing secrets:
   - `hermes config path`
   - parse `~/.hermes/config.yaml` for `model.provider`, `model.default`, provider base URL, and any gateway-specific overrides.
3. Inspect gateway status and logs:
   - `hermes gateway status`
   - `~/.hermes/logs/gateway.log`
   - `~/.hermes/logs/gateway.error.log`
   - Search for provider/model, HTTP status, and platform connection lines.
4. Separate three layers:
   - Platform connectivity: websocket/webhook connected, messages received.
   - Gateway service manager: launchd/systemd loaded, service definition current, process running.
   - Model provider: provider/model accepted by the upstream backend.
5. Fix the layer that failed, then verify with both:
   - service/platform status (`hermes gateway status`, connection log lines)
   - a minimal model call using the same provider/model (`hermes chat -q '请只回复 OK' --provider ... -m ... -Q --toolsets safe`).

## macOS launchd service repair pattern

When `hermes gateway status` reports the service definition is stale relative to the current install, first run:

```bash
hermes gateway start
```

If status still says the service is not loaded, use launchd directly:

```bash
launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/ai.hermes.gateway.plist 2>&1 || true
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/ai.hermes.gateway.plist
launchctl print gui/$(id -u)/ai.hermes.gateway | head -160
```

Then confirm the gateway process is running and logs show platform reconnection.

## Provider/model error pattern

For platform-visible errors like `HTTP 400: The requested model is not supported`:

1. Do not assume the Feishu/Lark adapter is broken; first check the model/provider request in logs.
2. Confirm config says the intended provider and model.
3. If the model works from CLI but fails in the gateway, suspect stale gateway process/service definition or cached runtime state. Restart/reload gateway before changing model.
4. If the same minimal CLI call fails, use `hermes model` or provider docs to pick a supported model/provider.

See `references/openai-codex-gpt55-feishu-model-not-supported.md` for a concrete transcript-derived example.

## Reporting to the user

Keep the final concise and operational:

- State the root cause by layer, e.g. "Gateway launchd service was stale; provider/model config itself was OK."
- List actions actually performed.
- Include the verification command and real result.
- Ask the user to send one short test message in the platform only after service and model verification pass.

## Pitfalls

- Do not paste secrets or token-bearing websocket URLs back to the user; redact logs before quoting.
- Do not solve a stale service by randomly changing the model. Verify the model separately first.
- Do not treat old tail log lines as current state; look for fresh startup timestamps after restart.
- On macOS, `hermes gateway start` may update the plist yet not leave the service loaded; verify with `hermes gateway status` and `launchctl print`.
