# OpenAI Codex gpt-5.5 + Feishu: `model_not_supported` with stale gateway service

This reference captures a reusable troubleshooting pattern from a macOS Hermes Gateway session.

## Symptom

In a Feishu/Lark message thread, the bot replied:

```text
Non-retryable error (HTTP 400): HTTP 400: The requested model is not supported.
Error code: 400 - {'error': {'message': 'The requested model is not supported.', 'code': 'model_not_supported', 'param': 'model', 'type': 'invalid_request_error'}}
```

## Observed config

`~/.hermes/config.yaml` contained:

```yaml
model:
  provider: openai-codex
  default: gpt-5.5
  base_url: https://chatgpt.com/backend-api/codex
```

No gateway-specific model override was present.

## Useful checks

Use redaction when printing logs; never expose tokens or access keys.

```bash
hermes config path
hermes --version
hermes gateway status

grep -i "model_not_supported\|requested model\|HTTP 400\|invalid_request" \
  ~/.hermes/logs/gateway.log | tail -40
```

On macOS, stale service status looked like:

```text
⚠ Service definition is stale relative to the current Hermes install
  Run: hermes gateway start
✓ Gateway service is loaded
```

After `hermes gateway start`, status briefly showed:

```text
✓ Service definition matches the current Hermes install
✗ Gateway service is not loaded
```

So direct launchd reload was needed.

## Repair sequence used

```bash
hermes gateway start

launchctl bootout gui/$(id -u) ~/Library/LaunchAgents/ai.hermes.gateway.plist 2>&1 || true
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/ai.hermes.gateway.plist
sleep 2
launchctl print gui/$(id -u)/ai.hermes.gateway | head -160
```

Then verify:

```bash
hermes gateway status
```

Expected fresh log markers:

```text
Starting Hermes Gateway...
Connecting to feishu...
[Feishu] Connected in websocket mode
Gateway running with 2 platform(s)
```

## Model verification

Do a minimal model call using the same provider/model outside the gateway:

```bash
hermes chat -q '请只回复 OK' --provider openai-codex -m gpt-5.5 -Q --toolsets safe
```

Successful result in this case:

```text
OK
```

## Lesson

If a platform channel reports `model_not_supported`, but the same provider/model works from CLI, the durable fix is likely gateway runtime/service refresh, not changing Feishu settings or downgrading the model. Always verify the model independently before changing config.
