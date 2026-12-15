#!/usr/bin/env python3
"""Store ConfigCenter credentials in the macOS login Keychain."""

from __future__ import annotations

import os
import pty
import select
import signal
import subprocess
import sys
import termios
import time
from collections.abc import Callable
from contextlib import suppress
from typing import Final, TypeVar

SECURITY_PATH: Final = "/usr/bin/security"
PASSWORD_PROMPTS: Final = (
    b"password data for new item:",
    b"retype password for new item:",
)
LOCK_MARKERS: Final = (
    b"password to unlock",
    b"user interaction is not allowed",
)
WRITE_TIMEOUT_SECONDS: Final = 30.0
TERMINATE_GRACE_SECONDS: Final = 0.25


class KeychainError(RuntimeError):
    """A local macOS Keychain operation failed."""


class KeychainUnlockRequired(KeychainError):
    """The user must unlock the login Keychain."""


T = TypeVar("T")


def _requires_unlock(output: bytes) -> bool:
    lowered = output.lower()
    return any(marker in lowered for marker in LOCK_MARKERS)


def _security(*args: str) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(
            [SECURITY_PATH, *args],
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise KeychainError("macOS Keychain is unavailable") from exc
    if _requires_unlock(result.stderr.encode("utf-8", errors="ignore")):
        raise KeychainUnlockRequired("login Keychain is locked")
    return result


def _default_keychain_path() -> str:
    result = _security("default-keychain", "-d", "user")
    if result.returncode != 0:
        raise KeychainError("could not resolve the default user Keychain")
    path = result.stdout.strip()
    if len(path) >= 2 and path.startswith('"') and path.endswith('"'):
        path = path[1:-1]
    if not path:
        raise KeychainError("the default user Keychain path is empty")
    return path


def _unlock_default_keychain() -> None:
    keychain_path = _default_keychain_path()
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise KeychainUnlockRequired(
            f"login Keychain is locked; run: {SECURITY_PATH} unlock-keychain {keychain_path}"
        )
    try:
        result = subprocess.run(
            [SECURITY_PATH, "unlock-keychain", keychain_path],
            check=False,
        )
    except OSError as exc:
        raise KeychainError("could not start the macOS Keychain unlock prompt") from exc
    if result.returncode != 0:
        raise KeychainUnlockRequired("login Keychain remains locked")


def _after_unlock(operation: Callable[[], T]) -> T:
    try:
        return operation()
    except KeychainUnlockRequired:
        _unlock_default_keychain()
        return operation()


def _terminate_child(child_pid: int) -> None:
    with suppress(ProcessLookupError):
        os.kill(child_pid, signal.SIGTERM)
    deadline = time.monotonic() + TERMINATE_GRACE_SECONDS
    while time.monotonic() < deadline:
        try:
            waited_pid, _ = os.waitpid(child_pid, os.WNOHANG)
        except ChildProcessError:
            return
        if waited_pid == child_pid:
            return
        time.sleep(0.01)
    with suppress(ProcessLookupError):
        os.kill(child_pid, signal.SIGKILL)
    with suppress(ChildProcessError):
        _ = os.waitpid(child_pid, 0)


def _run_password_prompt(command: tuple[str, ...], secret: str) -> int:
    """Answer hidden password-data prompts through a private pseudo-terminal."""
    try:
        child_pid, master_fd = pty.fork()
    except OSError as exc:
        raise KeychainError("could not create a private Keychain terminal") from exc
    if child_pid == 0:
        try:
            os.execv(command[0], command)
        except OSError:
            os._exit(127)

    child_status: int | None = None
    try:
        attributes = termios.tcgetattr(master_fd)
        attributes[3] &= ~termios.ECHO
        termios.tcsetattr(master_fd, termios.TCSANOW, attributes)
        deadline = time.monotonic() + WRITE_TIMEOUT_SECONDS
        prompt_tail = b""
        transcript = b""
        next_prompt = 0
        while child_status is None:
            waited_pid, status = os.waitpid(child_pid, os.WNOHANG)
            if waited_pid == child_pid:
                child_status = status
                continue
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise KeychainError("timed out while saving the ConfigCenter credential in Keychain")
            readable, _, _ = select.select((master_fd,), (), (), remaining)
            if not readable:
                continue
            try:
                chunk = os.read(master_fd, 4096)
            except OSError as exc:
                waited_pid, status = os.waitpid(child_pid, os.WNOHANG)
                if waited_pid == child_pid:
                    child_status = status
                    continue
                raise KeychainError("macOS Keychain password prompt failed") from exc
            transcript = (transcript + chunk)[-4096:]
            if _requires_unlock(transcript):
                raise KeychainUnlockRequired("login Keychain is locked")
            if next_prompt < len(PASSWORD_PROMPTS):
                prompt_tail = (prompt_tail + chunk)[-4096:]
                if PASSWORD_PROMPTS[next_prompt] in prompt_tail:
                    _ = os.write(master_fd, secret.encode("utf-8") + b"\n")
                    next_prompt += 1
                    prompt_tail = b""
        if _requires_unlock(transcript):
            raise KeychainUnlockRequired("login Keychain is locked")
        return os.waitstatus_to_exitcode(child_status)
    except OSError as exc:
        raise KeychainError("macOS Keychain password prompt failed") from exc
    finally:
        os.close(master_fd)
        if child_status is None:
            _terminate_child(child_pid)


def delete_password(service: str, account: str) -> None:
    result = _after_unlock(
        lambda: _security("delete-generic-password", "-s", service, "-a", account)
    )
    if result.returncode not in (0, 44):
        raise KeychainError("could not delete the ConfigCenter Keychain item")


def read_password(service: str, account: str) -> str | None:
    result = _after_unlock(
        lambda: _security("find-generic-password", "-s", service, "-a", account, "-w")
    )
    if result.returncode == 44:
        return None
    if result.returncode != 0:
        raise KeychainError("could not read the ConfigCenter Keychain item")
    return result.stdout.strip()


def write_password(service: str, account: str, secret: str) -> None:
    command = (
        SECURITY_PATH,
        "add-generic-password",
        "-s",
        service,
        "-a",
        account,
        "-U",
        "-w",
    )
    returncode = _after_unlock(lambda: _run_password_prompt(command, secret))
    if returncode != 0:
        raise KeychainError("could not save the ConfigCenter credential in Keychain")
