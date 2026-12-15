"""Download one file through the interactive DouyuTV bastion menu."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
from typing import Any, Final
import uuid

from result_protocol import error_result, success_result


MAX_FILE_BYTES: Final = 64 * 1024 * 1024
_EXPECT_SCRIPT: Final = Path(__file__).with_name("douyu_bastion_exec.exp")
_HOST_RE: Final = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\Z")
_SHA256_RE: Final = re.compile(r"[0-9a-f]{64}\Z")


def _failure(
    code: str, message: str, *, outcome: str = "failed", request_id: str | None = None,
) -> dict[str, Any]:
    return error_result(
        "download", code=code, message=message, retryable=False, outcome=outcome,
        request_id=request_id, transport="douyu_bastion_menu",
    )


def _remote_command(remote_path: str, marker: str) -> str:
    source = shlex.quote(remote_path)
    return (
        f"src={source}; "
        f"if [ ! -f \"$src\" ]; then printf '\\n{marker}:ERROR:not_regular_file\\n'; "
        f"else size=$(wc -c < \"$src\"); "
        f"if [ \"$size\" -gt {MAX_FILE_BYTES} ]; then printf '\\n{marker}:ERROR:file_too_large\\n'; "
        f"else digest=$(sha256sum -- \"$src\" | cut -c 1-64); "
        f"printf '\\n{marker}:BEGIN:%s:%s\\n' \"$size\" \"$digest\"; "
        f"base64 -- \"$src\"; printf '\\n{marker}:END\\n'; fi; fi"
    )


def _parse_helper_result(output: str) -> dict[str, Any] | None:
    try:
        value = json.loads(output.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _decode_verified(
    encoded: Path, decoded: Path, expected_size: int, expected_sha: str, request_id: str,
) -> dict[str, Any] | None:
    digest = hashlib.sha256()
    total = 0
    try:
        with encoded.open("rb") as source, decoded.open("xb") as target:
            os.chmod(decoded, 0o600)
            for line in source:
                if not line.strip():
                    continue
                chunk = base64.b64decode(line.strip(), validate=True)
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    return _failure("file_too_large", "remote file exceeds the menu download limit", request_id=request_id)
                digest.update(chunk)
                target.write(chunk)
    except (binascii.Error, ValueError):
        return _failure("invalid_payload", "bastion returned invalid encoded file data", request_id=request_id)
    if total != expected_size or digest.hexdigest() != expected_sha:
        return _failure("checksum_mismatch", "downloaded file size or SHA-256 does not match the source", request_id=request_id)
    return None


def run_menu_download(
    alias: str, target: str, remote_path: str, local_path: Path, timeout: int,
) -> dict[str, Any]:
    """Copy one bounded regular file without exposing its bytes in result streams."""
    request_id = uuid.uuid4().hex
    if not _HOST_RE.fullmatch(alias) or not _HOST_RE.fullmatch(target):
        return _failure("invalid_arguments", "invalid bastion alias or menu target", request_id=request_id)
    if not remote_path.startswith("/") or any(char in remote_path for char in "\x00\r\n"):
        return _failure("invalid_arguments", "remote path must be an absolute single-line POSIX path", request_id=request_id)
    if timeout <= 0:
        return _failure("invalid_arguments", "timeout must be positive", request_id=request_id)
    if not local_path.parent.is_dir():
        return _failure("local_parent_missing", "local destination parent directory does not exist", request_id=request_id)
    if local_path.exists() or local_path.is_symlink():
        return _failure("local_file_exists", "local destination already exists", request_id=request_id)
    expect = shutil.which("expect")
    if not expect:
        return _failure("expect_not_found", "menu-based bastion download requires expect", request_id=request_id)

    marker = f"__SSH_SKILL_FILE_{request_id}__"
    command = _remote_command(remote_path, marker)
    with tempfile.TemporaryDirectory(prefix=".ssh-skill-download-", dir=local_path.parent) as directory:
        encoded = Path(directory) / "payload.base64"
        decoded = Path(directory) / "payload.bin"
        descriptor = os.open(encoded, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(descriptor)
        try:
            completed = subprocess.run(
                [expect, str(_EXPECT_SCRIPT), alias, target, command, str(timeout),
                 str(encoded), "download", marker, str(MAX_FILE_BYTES)],
                stdout=subprocess.PIPE,
                stderr=None,
                text=True,
                timeout=timeout + 10,
                shell=False,
            )
        except subprocess.TimeoutExpired:
            return _failure(
                "outcome_unknown", "bastion download timed out after dispatch; status is unknown",
                outcome="unknown", request_id=request_id,
            )
        helper = _parse_helper_result(completed.stdout)
        if helper is None:
            return _failure("outcome_unknown", "bastion download returned no valid completion result", outcome="unknown", request_id=request_id)
        if not helper.get("success") or completed.returncode != 0:
            stage = helper.get("stage")
            if stage in ("command_timeout", "connection_closed"):
                return _failure("outcome_unknown", "bastion download status is unknown", outcome="unknown", request_id=request_id)
            codes = {
                "not_regular_file": ("remote_file_unavailable", "remote path is not a regular file"),
                "file_too_large": ("file_too_large", "remote file exceeds the menu download limit"),
                "auth": ("authentication_failed", "bastion authentication failed or was cancelled"),
                "target": ("target_unavailable", "bastion menu target was not selected"),
                "invalid_payload": ("invalid_payload", "bastion returned invalid encoded file data"),
            }
            code, message = codes.get(stage, ("bastion_download_failed", "bastion download failed"))
            return _failure(code, message, request_id=request_id)
        size = helper.get("size_bytes")
        sha = helper.get("sha256")
        if not isinstance(size, int) or size < 0 or size > MAX_FILE_BYTES or not isinstance(sha, str) or not _SHA256_RE.fullmatch(sha):
            return _failure("bastion_protocol_error", "bastion returned invalid file metadata", request_id=request_id)
        invalid = _decode_verified(encoded, decoded, size, sha, request_id)
        if invalid is not None:
            return invalid
        try:
            os.link(decoded, local_path)
        except FileExistsError:
            return _failure("local_file_exists", "local destination already exists", request_id=request_id)
        return success_result(
            "download",
            {
                "alias": alias,
                "menu_target": target,
                "remote_path": remote_path,
                "local_path": str(local_path),
                "size_bytes": size,
                "sha256": sha,
                "method": "douyu_bastion_menu",
            },
            request_id=request_id, transport="douyu_bastion_menu",
        )
