#!/usr/bin/env python3
"""Run one read-only live-host command; success prints its body, failure prints safe JSON."""
# /// script
# requires-python = ">=3.12"
# ///
from __future__ import annotations

import argparse
import base64
import hashlib
import inspect
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import uuid
import zlib

SSH_SKILL = Path.home() / ".agents/skills/ssh-skill/scripts/ssh_skill.py"


def remote_worker(spec):
    """Self-contained remote payload. No remote files, shell trailers or retries."""
    import base64
    import hashlib
    import json
    import subprocess
    import sys
    import zlib

    argv = [sys.executable, "-c", spec["python_source"]] if spec["python_source"] is not None else ["/bin/sh", "-c", spec["cmd"]]
    child = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    chunks, retained, total = [], 0, 0
    while True:
        chunk = child.stdout.read(8192)
        if not chunk:
            break
        total += len(chunk)
        keep = chunk[:max(0, spec["max_bytes"] - retained)]
        if keep:
            chunks.append(keep)
        retained += len(keep)
    child.stdout.close()
    rc = child.wait()
    payload = json.dumps({"exit_code": rc, "stdout": b"".join(chunks).decode("utf-8", "replace"),
                          "output_bytes": total, "truncated": total > retained}, ensure_ascii=False).encode("utf-8")
    packed = base64.b64encode(zlib.compress(payload)).decode("ascii")
    frames = [packed[i:i + 768] for i in range(0, len(packed), 768)]
    for i, frame in enumerate(frames, 1):
        print("LLOG1:{}:{}:{}:{}".format(spec["token"], i, len(frames), frame))
    print("LLOG1:{}:END:{}:{}".format(spec["token"], len(frames), hashlib.sha256(payload).hexdigest()), flush=True)
    return rc if 0 <= rc <= 255 else 1


def build_remote_command(*, cmd=None, python_source=None, token, max_bytes=48000):
    if (cmd is None) == (python_source is None):
        raise ValueError("choose exactly one command source")
    if not re.fullmatch(r"[A-Za-z0-9-]{1,64}", token):
        raise ValueError("invalid frame token")
    spec = {"cmd": cmd, "python_source": python_source, "token": token, "max_bytes": max_bytes}
    source = inspect.getsource(remote_worker) + "\nraise SystemExit(remote_worker(" + repr(spec) + "))\n"
    encoded = base64.b64encode(zlib.compress(source.encode())).decode()
    bootstrap = "import base64,zlib;exec(zlib.decompress(base64.b64decode(" + repr(encoded) + ")))"
    return "python3 -c " + shlex.quote(bootstrap)


def decode_frames(transcript, token):
    """Ignore PTY echo; require a complete, unique, numbered and hashed frame set."""
    prefix = "LLOG1:" + token + ":"
    lines = [line for line in transcript.replace("\r", "").splitlines() if line.startswith(prefix)]
    if len(lines) < 2 or len(lines) > 1025:
        raise ValueError("missing or oversized frame set")
    footer = lines[-1][len(prefix):].split(":")
    if len(footer) != 3 or footer[0] != "END" or not footer[1].isdigit():
        raise ValueError("missing final frame")
    count = int(footer[1])
    if count != len(lines) - 1 or count < 1:
        raise ValueError("incomplete or duplicate frames")
    chunks = []
    for index, line in enumerate(lines[:-1], 1):
        parts = line[len(prefix):].split(":")
        if len(parts) != 3 or parts[0] != str(index) or parts[1] != str(count) or len(parts[2]) > 768:
            raise ValueError("invalid frame numbering")
        chunks.append(parts[2])
    try:
        compressed = base64.b64decode("".join(chunks), validate=True)
        inflater = zlib.decompressobj()
        payload = inflater.decompress(compressed, 2 * 1024 * 1024)
        if not inflater.eof or inflater.unused_data or inflater.unconsumed_tail:
            raise ValueError("incomplete or oversized payload")
        if hashlib.sha256(payload).hexdigest() != footer[2]:
            raise ValueError("payload checksum mismatch")
        result = json.loads(payload)
        if (not isinstance(result, dict) or type(result.get("exit_code")) is not int or
                not isinstance(result.get("stdout"), str) or type(result.get("truncated")) is not bool or
                type(result.get("output_bytes")) is not int):
            raise ValueError("invalid result payload")
        return result
    except (ValueError, TypeError, zlib.error, UnicodeError) as exc:
        raise ValueError("invalid or incomplete frames") from exc


def safe_token(value, default=None):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value) else default


def failure(code, stage, *, exit_code=None, outcome="unknown", data=None, meta=None, diagnostic=None):
    original = data if isinstance(data, dict) else {}
    details = {"stage": safe_token(stage, "transport"), "exit_code": exit_code, "outcome": outcome}
    request_id = safe_token(original.get("request_id"))
    if request_id:
        details["request_id"] = request_id
    if diagnostic:
        details["diagnostic"] = diagnostic
    metadata = {}
    if isinstance(meta, dict) and safe_token(meta.get("request_id")):
        metadata["request_id"] = meta["request_id"]
    return {"schema_version": "1.0", "success": False, "operation": "live_logs.exec", "data": details,
            "error": {"code": safe_token(code, "transport_failed"),
                      "message": "Operation did not complete successfully; raw output withheld.",
                      "retryable": False, "outcome": outcome}, "meta": metadata}


def execute(target, *, cmd=None, python_source=None, timeout=120, max_chars=12000, evidence_file=None, runner=None):
    """Exactly one unified SSH CLI invocation; injectable runner for offline tests."""
    if timeout <= 0 or not 1 <= max_chars <= 200000:
        return failure("invalid_arguments", "local_validation", outcome="not_started")
    token = uuid.uuid4().hex
    try:
        command = build_remote_command(cmd=cmd, python_source=python_source, token=token,
                                       max_bytes=min(max_chars * 4, 512 * 1024))
    except ValueError:
        return failure("invalid_arguments", "local_validation", outcome="not_started")
    evidence = None
    if evidence_file:
        try:
            fd = os.open(evidence_file, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            os.fchmod(fd, 0o600)
            evidence = os.fdopen(fd, "w", encoding="utf-8")
        except FileExistsError:
            return failure("evidence_exists", "local_evidence", outcome="not_started")
        except OSError:
            return failure("evidence_unavailable", "local_evidence", outcome="not_started")
    proc = None
    try:
        proc = (runner or subprocess.run)(
            ["uv", "run", "--python", "3.13", str(SSH_SKILL), "exec", "prod", command,
             "--menu-target", target, "--timeout", str(timeout)],
            capture_output=True, text=True, timeout=timeout + 60)
        if evidence:
            json.dump({"stdout": proc.stdout, "stderr": proc.stderr, "returncode": proc.returncode}, evidence)
            evidence.close()
            evidence = None
    except subprocess.TimeoutExpired:
        return failure("outcome_unknown", "transport_wait", outcome="unknown")
    except OSError:
        if proc is not None:
            return failure("evidence_write_failed", "local_evidence", outcome="unknown")
        return failure("transport_unavailable", "local_transport", outcome="not_started")
    finally:
        if evidence:
            try:
                evidence.close()
            except OSError:
                pass  # The operation is already reported as failed/unknown; never expose raw exceptions.
    try:
        doc = json.loads(proc.stdout)
        if not isinstance(doc, dict) or type(doc.get("success")) is not bool:
            raise ValueError("invalid envelope")
    except (ValueError, TypeError):
        return failure("invalid_transport_json", "transport_decode", diagnostic={"stdout_chars": len(proc.stdout),
                       "stderr_chars": len(proc.stderr), "transport_returncode": proc.returncode})
    data = doc.get("data") if isinstance(doc.get("data"), dict) else {}
    error = doc.get("error") if isinstance(doc.get("error"), dict) else {}
    transcript = data.get("stdout") if isinstance(data.get("stdout"), str) else ""
    diagnostic = {"transcript_chars": len(transcript), "transport_returncode": proc.returncode}
    # Transport failures remain authoritative (especially authentication and uncertain dispatch).
    # A complete framed command result is used only for success or a known command-stage exit.
    stage = data.get("stage", error.get("stage", "transport"))
    transport_rc = data.get("exit_code")
    known_command_exit = (stage in ("command", "command_complete", "command_exit", "remote_command") and
                          type(transport_rc) is int and error.get("code") in ("command_failed", "remote_command_failed", "remote_exit_nonzero"))
    if not doc["success"] and (error.get("code") == "outcome_unknown" or not known_command_exit):
        outcome = data.get("outcome", error.get("outcome", "unknown"))
        if outcome not in ("unknown", "outcome_unknown", "not_started", "failed", "incomplete", "completed"):
            outcome = "unknown"
        return failure(error.get("code", "transport_failed"), stage, exit_code=transport_rc if type(transport_rc) is int else None,
                       outcome=outcome, data=data, meta=doc.get("meta"), diagnostic=diagnostic)
    try:
        result = decode_frames(transcript, token)
    except ValueError:
        return failure("incomplete_result", "frame_decode", exit_code=transport_rc if type(transport_rc) is int else None,
                       outcome="incomplete", data=data, meta=doc.get("meta"), diagnostic=diagnostic)
    rc = result["exit_code"]
    if rc != 0:
        # Only verified command output is eligible; return fixed enums, never matched text.
        error_kinds = [kind for kind, pattern in (
            ("syntax_error", r"\bSyntaxError:|\bsyntax error(?: near unexpected token|:|[ \t\r]*$)"),
            ("indentation_error", r"\b(?:IndentationError|TabError):"),
            ("import_error", r"\b(?:ImportError|ModuleNotFoundError):"),
            ("file_not_found", r"\bFileNotFoundError:|\bNo such file or directory\b"),
            ("permission_denied", r"\bPermissionError:|\bPermission denied\b"),
            ("command_not_found", r"\bcommand not found\b|: not found[ \t\r]*$"),
        ) if re.search(pattern, result["stdout"], re.IGNORECASE | re.MULTILINE)]
        if error_kinds:
            diagnostic["error_kinds"] = error_kinds
        return failure(error.get("code", "command_failed"), stage if known_command_exit else "command", exit_code=rc, outcome="failed", data=data,
                       meta=doc.get("meta"), diagnostic=diagnostic)
    if not doc["success"] or proc.returncode != 0:
        return failure(error.get("code", "transport_failed"), stage, exit_code=transport_rc,
                       outcome="incomplete", data=data, meta=doc.get("meta"), diagnostic=diagnostic)
    body = result["stdout"]
    truncated = result["truncated"] or len(body) > max_chars
    result["stdout"] = body[:max_chars]
    result["truncated"] = truncated
    metadata = doc.get("meta") if isinstance(doc.get("meta"), dict) else {}
    return {"schema_version": "1.0", "success": True, "operation": "live_logs.exec", "data": result,
            "error": None, "meta": {"request_id": safe_token(metadata.get("request_id"))}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--cmd", help="read-only shell command; successful body is printed unchanged")
    source.add_argument("--python-file", type=Path, help="local Python source, encoded as one remote command; no upload")
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("--max-chars", type=int, default=12000)
    parser.add_argument("--evidence-file", type=Path, help="NEW private local file for raw SSH evidence (may contain secrets)")
    args = parser.parse_args()
    try:
        source_text = args.python_file.read_text(encoding="utf-8") if args.python_file else None
    except (OSError, UnicodeError):
        result = failure("python_file_unreadable", "local_source", outcome="not_started")
    else:
        result = execute(args.target, cmd=args.cmd, python_source=source_text, timeout=args.timeout,
                         max_chars=args.max_chars, evidence_file=args.evidence_file)
    if not result["success"]:
        print(json.dumps(result, ensure_ascii=False))
        rc = result["data"].get("exit_code")
        return rc if type(rc) is int and 1 <= rc <= 255 else 2
    print(result["data"]["stdout"], end="")
    if result["data"]["truncated"]:
        print("\n...[truncated; {} output bytes total]".format(result["data"]["output_bytes"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
