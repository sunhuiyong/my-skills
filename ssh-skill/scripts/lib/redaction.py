from __future__ import annotations

from typing import Any, Mapping


SENSITIVE_KEYS = {
    "password",
    "passphrase",
    "key_passphrase",
    "private_key",
    "secret",
    "token",
}


def redact_sensitive(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: (
                "[REDACTED]"
                if str(key).lower() in SENSITIVE_KEYS
                else redact_sensitive(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_sensitive(item) for item in value)
    return value
