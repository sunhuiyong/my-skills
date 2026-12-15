#!/usr/bin/env python3
"""Run clouddba.sh with a CloudDBA session cached in the macOS Keychain for 24 hours.

Usage: python3 clouddba_session.py --site live|online tables TABLE [PAGE [LIMIT]]
       ROW_JSON | python3 clouddba_session.py --site live|online ddl

Credential order: CLOUDDBA_X_TOKEN + CLOUDDBA_AUTHORIZATION env vars, then the verified
Keychain cache, then the clipboard (a copied browser cURL). A clipboard session that the
server accepts is cached. Credentials never appear in argv, logs or output.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Final

HERE: Final = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "config-center-service-config" / "scripts"))

from config_center_keychain import (  # noqa: E402
    KeychainError,
    KeychainUnlockRequired,
    delete_password,
    read_password,
    write_password,
)

ORIGIN: Final = "https://clouddba.dz11.com"
SERVICE: Final = "codex.clouddba.session.v1"
META: Final = "meta"
TTL_SECONDS: Final = 24 * 60 * 60
# `security` password prompts accept only ~128 chars, so the payload is stored in chunks.
CHUNK: Final = 100


class SessionError(RuntimeError):
    pass


def parse_credentials(raw: str) -> tuple[str, str]:
    text = html.unescape(raw).replace("\\_", "_").replace("\\:", ":")
    token = re.search(r"x-token:\s*([^'\"\s\\]+)", text, re.IGNORECASE)
    auth = re.search(r"Authorization=([^;'\"\s\\]+)", text)
    if not token or not auth:
        raise SessionError(
            "clipboard has no x-token header and Authorization cookie; "
            "copy a CloudDBA request as cURL from the browser and retry"
        )
    return token.group(1), auth.group(1)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        return None


def verify(token: str, auth: str, site: str = "live") -> bool:
    """True if CloudDBA accepts the session, False if it rejects it; raise on other failures."""
    params = {"page": 1, "limit": 1}
    if site == "live":
        params.update({"ip_dns": "", "db_type": "mysql",
                       "table_name": "ranklist_info", "table_schema": ""})
    query = urllib.parse.urlencode(params)
    endpoint = "getTableInfo" if site == "online" else "DBTestTable"
    request = urllib.request.Request(
        f"{ORIGIN}/v1/instance/{endpoint}?{query}",
        headers={"x-token": token, "Cookie": f"Authorization={auth}", "Accept": "application/json"},
    )
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=15) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            return False
        raise SessionError(f"CloudDBA verification failed with HTTP {exc.code}") from exc
    except (OSError, ValueError) as exc:
        raise SessionError("CloudDBA verification network or JSON response error; cache retained") from exc
    if not isinstance(body, dict) or type(body.get("code")) is not int:
        raise SessionError("CloudDBA verification response must contain an integer code; cache retained")
    if body["code"] == 0:
        return True
    if body["code"] == 3:
        return False
    raise SessionError(f"CloudDBA verification returned business code {body['code']}; cache retained")


def _account(index: int) -> str:
    return f"chunk.{index}"


def _delete_cached() -> None:
    meta = read_password(SERVICE, META)
    count = 0
    if meta:
        try:
            count = int(json.loads(meta)["n"])
        except (ValueError, KeyError, TypeError):
            count = 0
    for index in range(count):
        delete_password(SERVICE, _account(index))
    delete_password(SERVICE, META)


def _load_cached() -> tuple[str, str, int] | None:
    meta = read_password(SERVICE, META)
    if meta is None:
        return None
    try:
        info = json.loads(meta)
        parts = [read_password(SERVICE, _account(i)) for i in range(int(info["n"]))]
        if info.get("v") != 1 or any(part is None for part in parts):
            raise ValueError
        payload = json.loads(base64.urlsafe_b64decode("".join(parts)))  # type: ignore[arg-type]
        return payload["x_token"], payload["authorization"], int(info["expires_at"])
    except (ValueError, KeyError, TypeError):
        _delete_cached()
        return None


def _save_cached(token: str, auth: str) -> None:
    expires_at = int(time.time()) + TTL_SECONDS
    encoded = base64.urlsafe_b64encode(
        json.dumps({"x_token": token, "authorization": auth}, separators=(",", ":")).encode()
    ).decode()
    chunks = [encoded[i : i + CHUNK] for i in range(0, len(encoded), CHUNK)]
    _delete_cached()
    for index, chunk in enumerate(chunks):
        write_password(SERVICE, _account(index), chunk)
    write_password(SERVICE, META, json.dumps({"v": 1, "n": len(chunks), "expires_at": expires_at}))
    if _load_cached() != (token, auth, expires_at):
        _delete_cached()
        raise KeychainError("CloudDBA Keychain readback did not match the saved session")


def _clipboard() -> str:
    import subprocess

    result = subprocess.run(["/usr/bin/pbpaste"], capture_output=True, text=True, check=False)
    if result.returncode != 0 or not result.stdout.strip():
        raise SessionError("clipboard is empty; copy a CloudDBA request as cURL and retry")
    if len(result.stdout) > 20000:
        raise SessionError("clipboard content is too long to be a cURL command")
    return result.stdout


def resolve_session(site: str = "live") -> tuple[str, str]:
    env_token, env_auth = os.environ.get("CLOUDDBA_X_TOKEN"), os.environ.get("CLOUDDBA_AUTHORIZATION")
    if env_token and env_auth:
        return env_token, env_auth

    keychain_ok = True
    try:
        cached = _load_cached()
        if cached is not None:
            token, auth, expires_at = cached
            if expires_at > int(time.time()) and verify(token, auth, site):
                return token, auth
            _delete_cached()
    except KeychainUnlockRequired:
        raise
    except KeychainError as exc:
        keychain_ok = False
        print(f"warning: CloudDBA Keychain unavailable ({exc}); trying the clipboard", file=sys.stderr)

    token, auth = parse_credentials(_clipboard())
    if not verify(token, auth, site):
        raise SessionError("CloudDBA rejected the clipboard session; copy a fresh cURL and retry")
    if keychain_ok:
        try:
            _save_cached(token, auth)
        except KeychainUnlockRequired:
            raise
        except KeychainError as exc:
            print(f"warning: session not cached in Keychain ({exc}); continuing", file=sys.stderr)
    return token, auth


def _validate_args(argv: list[str]) -> None:
    if len(argv) < 3 or argv[:1] != ["--site"] or argv[1] not in ("live", "online"):
        raise SessionError("specify --site live|online before tables or ddl")
    args = argv[2:]
    if args == ["ddl"]:
        return
    if args[0] != "tables" or len(args) not in (2, 3, 4, 8) or not args[1]:
        raise SessionError("expected tables TABLE [PAGE [LIMIT]] or ddl")
    for value in args[2:4]:
        if re.fullmatch(r"[1-9][0-9]*", value) is None:
            raise SessionError("PAGE and LIMIT must be positive integers")
    if len(args) >= 4 and (len(args[3]) > 4 or (len(args[3]) == 4 and args[3] > "1000")):
        raise SessionError("LIMIT must be at most 1000")
    if len(args) == 8 and (
        argv[1] != "online" or args[4] != "--db" or not args[5]
        or args[6] != "--instance-id" or re.fullmatch(r"[1-9][0-9]*", args[7]) is None
    ):
        raise SessionError("online filters require PAGE LIMIT --db SCHEMA --instance-id positive-ID")


def main(argv: list[str]) -> int:
    script = str(HERE / "clouddba.sh")
    if argv in (["-h"], ["--help"]) or (
        len(argv) == 3 and argv[:1] == ["--site"]
        and argv[1] in ("live", "online") and argv[2] in ("-h", "--help")
    ):
        os.execv("/bin/bash", ["bash", script, *argv])
        return 0
    try:
        _validate_args(argv)
        token, auth = resolve_session(argv[1])
    except (SessionError, KeychainUnlockRequired) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    env = dict(os.environ, CLOUDDBA_X_TOKEN=token, CLOUDDBA_AUTHORIZATION=auth)
    os.execve("/bin/bash", ["bash", script, *argv], env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
