#!/usr/bin/env python3
"""Obtain a verified ConfigCenter Cookie without exposing it in command output."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Final, TypeVar

from config_center_keychain import (
    KeychainError,
    delete_password,
    read_password,
    write_password,
)
from config_center_keychain import (
    KeychainUnlockRequired as PlatformKeychainUnlockRequired,
)

CACHE_SECONDS: Final = 8 * 60 * 60
KEYCHAIN_SERVICE: Final = "codex.config-center.deploy_sesssion_id.v1"
KEYCHAIN_ORIGIN: Final = "https://cpp.dz11.com"


class ApiError(RuntimeError):
    """A ConfigCenter request or local credential operation failed."""


class CredentialRejected(ApiError):
    """ConfigCenter rejected the Cookie during login/status."""


class KeychainUnlockRequired(ApiError):
    """The login Keychain must be unlocked by the user."""


@dataclass(frozen=True, slots=True)
class CredentialScope:
    base_url: str
    site: str
    cookie_env: str

    @property
    def uses_keychain(self) -> bool:
        return self.base_url.rstrip("/") == KEYCHAIN_ORIGIN and self.site in ("live", "online")


@dataclass(frozen=True, slots=True)
class CachedCookie:
    cookie: str
    expires_at: int


T = TypeVar("T")
U = TypeVar("U")


def cookie_value(raw: str) -> str:
    """Extract only deploy_sesssion_id from a copied Cookie line or bare value."""
    candidate = raw.strip()
    if "\r" in candidate or "\n" in candidate:
        raise ApiError("credential must be a single Cookie line")
    if not candidate.isascii():
        raise ApiError("credential must contain ASCII Cookie data")
    if candidate.lower().startswith("cookie:"):
        candidate = candidate.split(":", 1)[1].strip()
    for part in candidate.split(";"):
        name, separator, value = part.strip().partition("=")
        if separator and name == "deploy_sesssion_id" and value:
            return value
    if candidate and "=" not in candidate:
        return candidate
    raise ApiError("credential does not contain a non-empty deploy_sesssion_id Cookie")


def _keychain_operation(operation: Callable[[], U]) -> U:
    try:
        return operation()
    except PlatformKeychainUnlockRequired as exc:
        raise KeychainUnlockRequired(str(exc)) from exc
    except KeychainError as exc:
        raise ApiError(str(exc)) from exc


def _delete_cached(scope: CredentialScope) -> None:
    _keychain_operation(lambda: delete_password(KEYCHAIN_SERVICE, scope.site))


def _read_cached(scope: CredentialScope) -> CachedCookie | None:
    serialized = _keychain_operation(lambda: read_password(KEYCHAIN_SERVICE, scope.site))
    if serialized is None:
        return None
    try:
        payload = json.loads(serialized)
        if not isinstance(payload, dict) or payload.get("v") != 1:
            raise ValueError
        cookie = payload["cookie"]
        expires_at = payload["expires_at"]
        if not isinstance(cookie, str) or not isinstance(expires_at, int) or isinstance(expires_at, bool):
            raise TypeError
        if cookie_value(cookie) != cookie:
            raise ValueError
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        _delete_cached(scope)
        return None
    return CachedCookie(cookie, expires_at)


def _save_cached(scope: CredentialScope, cached: CachedCookie) -> None:
    payload = json.dumps(
        {"v": 1, "cookie": cached.cookie, "expires_at": cached.expires_at},
        ensure_ascii=True,
        separators=(",", ":"),
    )
    _keychain_operation(lambda: write_password(KEYCHAIN_SERVICE, scope.site, payload))
    if _read_cached(scope) != cached:
        raise ApiError("ConfigCenter credential Keychain readback did not match the saved value")


def _read_clipboard() -> str:
    try:
        result = subprocess.run(["/usr/bin/pbpaste"], capture_output=True, text=True, check=False)
    except OSError as exc:
        raise ApiError("clipboard is unavailable; copy the correct ConfigCenter Cookie first") from exc
    if result.returncode != 0 or not result.stdout.strip():
        raise ApiError("clipboard is empty; copy the correct ConfigCenter Cookie first")
    if len(result.stdout) > 4096:
        raise ApiError("clipboard content is too long to be a ConfigCenter Cookie")
    return result.stdout


def _verified_clipboard(scope: CredentialScope, verify: Callable[[str], T]) -> T:
    cookie = cookie_value(_read_clipboard())
    try:
        resource = verify(cookie)
    except CredentialRejected as exc:
        raise CredentialRejected(f"clipboard Cookie was rejected by ConfigCenter {scope.site}; copy a fresh Cookie") from exc
    if scope.uses_keychain:
        try:
            _save_cached(scope, CachedCookie(cookie, int(time.time()) + CACHE_SECONDS))
        except KeychainUnlockRequired:
            raise
        except ApiError:
            print(
                "warning: verified Cookie could not be cached in Keychain; continuing with the current command",
                file=sys.stderr,
            )
    return resource


def refresh_from_clipboard(scope: CredentialScope, verify: Callable[[str], T]) -> T:
    """Discard a Cookie rejected during later use, then verify one clipboard replacement."""
    if scope.uses_keychain:
        try:
            _delete_cached(scope)
        except ApiError:
            print("warning: stale ConfigCenter Keychain item could not be deleted", file=sys.stderr)
    return _verified_clipboard(scope, verify)


def verified_resource(scope: CredentialScope, verify: Callable[[str], T]) -> T:
    """Return a resource after login/status verifies its Cookie; cache only verified values."""
    if scope.uses_keychain:
        try:
            cached = _read_cached(scope)
        except KeychainUnlockRequired:
            raise
        except ApiError:
            print(
                "warning: ConfigCenter Keychain could not be read; trying the clipboard",
                file=sys.stderr,
            )
            cached = None
        if cached is not None:
            if cached.expires_at <= int(time.time()):
                try:
                    _delete_cached(scope)
                except ApiError:
                    print("warning: expired ConfigCenter Keychain item could not be deleted", file=sys.stderr)
            else:
                try:
                    return verify(cached.cookie)
                except CredentialRejected:
                    try:
                        _delete_cached(scope)
                    except ApiError:
                        print("warning: rejected ConfigCenter Keychain item could not be deleted", file=sys.stderr)
        return _verified_clipboard(scope, verify)

    explicit = os.environ.get(scope.cookie_env)
    if explicit:
        try:
            return verify(cookie_value(explicit))
        except CredentialRejected:
            explicit = ""  # Unsupported scopes can still try a copied Cookie.
    return _verified_clipboard(scope, verify)
