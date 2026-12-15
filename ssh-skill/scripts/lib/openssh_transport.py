from __future__ import annotations

import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, BinaryIO, Callable

from output_limits import OutputLimits, collect_text
from security import resolve_host_key_policy


@dataclass(frozen=True)
class OpenSSHOptions:
    executable: str
    config_path: str | None = None
    port: int | None = None
    key_file: str | None = None
    proxy_jump: str | None = None
    forward_agent: bool = False
    request_tty: bool = False
    batch_mode: bool = True
    strict_host_key_checking: str = "accept-new"
    known_hosts_file: str | None = None
    unsafe_disable_host_key_checking: bool = False


@dataclass(frozen=True)
class TransportResult:
    success: bool
    stdout: str
    stderr: str
    exit_code: int
    output: dict[str, Any] = field(default_factory=dict)
    warnings: tuple[str, ...] = ()
    error_code: str | None = None
    retryable: bool | None = None
    outcome: str | None = None

    @classmethod
    def from_completed_process(
        cls,
        completed: subprocess.CompletedProcess[Any],
        limits: OutputLimits | None = None,
        warnings: tuple[str, ...] = (),
    ) -> "TransportResult":
        stdout = collect_text(_decode(completed.stdout), limits)
        stderr = collect_text(_decode(completed.stderr), limits)
        success = completed.returncode == 0
        return cls(
            success=success,
            stdout=stdout.text,
            stderr=stderr.text,
            exit_code=completed.returncode,
            output={"stdout": stdout.to_meta(), "stderr": stderr.to_meta()},
            warnings=warnings,
            error_code=None if success else "remote_command_failed",
            retryable=None if success else False,
            outcome=None if success else "failed",
        )


def _decode(value: bytes | str | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return value


def build_ssh_argv(options: OpenSSHOptions, target: str, command: str | None = None) -> list[str]:
    policy = resolve_host_key_policy(
        unsafe_disable=options.unsafe_disable_host_key_checking
    )
    strict = (
        policy.strict_host_key_checking
        if options.unsafe_disable_host_key_checking
        else options.strict_host_key_checking
    )
    argv = [options.executable]
    if options.config_path:
        argv.extend(["-F", options.config_path])
    if options.port is not None:
        argv.extend(["-p", str(options.port)])
    if options.key_file:
        argv.extend(["-i", options.key_file])
    argv.extend(["-o", f"BatchMode={'yes' if options.batch_mode else 'no'}"])
    argv.extend(["-o", f"StrictHostKeyChecking={strict}"])
    if options.known_hosts_file:
        argv.extend(["-o", f"UserKnownHostsFile={options.known_hosts_file}"])
    if options.proxy_jump:
        argv.extend(["-o", f"ProxyJump={options.proxy_jump}"])
    if options.forward_agent:
        argv.extend(["-o", "ForwardAgent=yes"])
    if options.request_tty:
        argv.append("-tt")
    argv.append(target)
    if command is not None:
        argv.append(command)
    return argv


def _run_argv_paced(
    argv: list[str],
    stdin_bytes: bytes,
    stdin_delay: float,
    timeout: int | float | None,
    limits: OutputLimits | None,
    warnings: tuple[str, ...],
) -> TransportResult:
    try:
        process = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
        )
    except OSError as exc:
        return TransportResult(
            False,
            "",
            f"OpenSSH execution failed: {exc}",
            -1,
            warnings=warnings,
            error_code="openssh_execution_failed",
            retryable=False,
            outcome="failed",
        )

    stdout_chunks: list[bytes] = []
    stderr_chunks: list[bytes] = []

    def drain(stream: BinaryIO | None, chunks: list[bytes]) -> None:
        if stream is None:
            return
        try:
            while chunk := stream.read(64 * 1024):
                chunks.append(chunk)
        finally:
            stream.close()

    import threading

    stdout_thread = threading.Thread(
        target=drain, args=(process.stdout, stdout_chunks), daemon=True
    )
    stderr_thread = threading.Thread(
        target=drain, args=(process.stderr, stderr_chunks), daemon=True
    )
    stdout_thread.start()
    stderr_thread.start()
    deadline = None if timeout is None else time.monotonic() + timeout

    try:
        chunks = stdin_bytes.splitlines(keepends=True) or [stdin_bytes]
        for index, chunk in enumerate(chunks):
            if process.stdin is None:
                break
            process.stdin.write(chunk)
            process.stdin.flush()
            if index + 1 < len(chunks):
                if deadline is not None and time.monotonic() + stdin_delay > deadline:
                    raise subprocess.TimeoutExpired(argv, timeout)
                time.sleep(stdin_delay)
        if process.stdin is not None:
            process.stdin.close()
        remaining = None if deadline is None else max(0, deadline - time.monotonic())
        process.wait(timeout=remaining)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()
        stdout_thread.join()
        stderr_thread.join()
        return TransportResult(
            False,
            _decode(b"".join(stdout_chunks)),
            f"command timed out after {timeout} seconds",
            -1,
            warnings=warnings,
            error_code="outcome_unknown",
            retryable=False,
            outcome="unknown",
        )
    except BrokenPipeError:
        process.wait()
    finally:
        if process.stdin is not None and not process.stdin.closed:
            process.stdin.close()

    stdout_thread.join()
    stderr_thread.join()
    completed = subprocess.CompletedProcess(
        argv,
        process.returncode,
        b"".join(stdout_chunks),
        b"".join(stderr_chunks),
    )
    return TransportResult.from_completed_process(
        completed, limits=limits, warnings=warnings
    )


def _run_argv(
    argv: list[str],
    stdin_bytes: bytes | None,
    timeout: int | float | None,
    runner: Callable[..., subprocess.CompletedProcess[Any]],
    limits: OutputLimits | None,
    warnings: tuple[str, ...],
    stdin_delay: float = 0,
) -> TransportResult:
    if stdin_bytes is not None and stdin_delay > 0:
        return _run_argv_paced(
            argv, stdin_bytes, stdin_delay, timeout, limits, warnings
        )
    try:
        completed = runner(
            argv,
            input=stdin_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            shell=False,
        )
    except subprocess.TimeoutExpired:
        return TransportResult(
            False,
            "",
            f"command timed out after {timeout} seconds",
            -1,
            warnings=warnings,
            error_code="outcome_unknown",
            retryable=False,
            outcome="unknown",
        )
    except OSError as exc:
        return TransportResult(
            False,
            "",
            f"OpenSSH execution failed: {exc}",
            -1,
            warnings=warnings,
            error_code="openssh_execution_failed",
            retryable=False,
            outcome="failed",
        )
    return TransportResult.from_completed_process(
        completed, limits=limits, warnings=warnings
    )


def _run_with_deferred_stdin(
    options: OpenSSHOptions,
    target: str,
    command: str | None,
    stdin_bytes: bytes,
    stdin_delay: float,
    timeout: int | float | None,
    runner: Callable[..., subprocess.CompletedProcess[Any]],
    limits: OutputLimits | None,
    warnings: tuple[str, ...],
) -> TransportResult:
    control_path = Path("/tmp") / f"ssh-skill-{uuid.uuid4().hex[:16]}.sock"
    auth_options = replace(options, request_tty=False, batch_mode=False)
    master_argv = build_ssh_argv(auth_options, target)
    master_argv[-1:-1] = ["-M", "-S", str(control_path), "-fN"]
    master_result = _run_argv(
        master_argv, None, timeout, runner, limits, warnings
    )
    if not master_result.success:
        control_path.unlink(missing_ok=True)
        return master_result

    try:
        session_argv = build_ssh_argv(options, target, command)
        target_index = -1 if command is None else -2
        session_argv[target_index:target_index] = ["-S", str(control_path)]
        return _run_argv(
            session_argv,
            stdin_bytes,
            timeout,
            runner,
            limits,
            warnings,
            stdin_delay,
        )
    finally:
        close_argv = build_ssh_argv(auth_options, target)
        close_argv[-1:-1] = ["-S", str(control_path), "-O", "exit"]
        _run_argv(close_argv, None, 5, runner, limits, warnings)
        control_path.unlink(missing_ok=True)


def run_openssh(
    options: OpenSSHOptions,
    target: str,
    command: str | None,
    stdin_bytes: bytes | None,
    timeout: int | float | None,
    *,
    stdin_delay: float = 0,
    runner: Callable[..., subprocess.CompletedProcess[Any]] = subprocess.run,
    limits: OutputLimits | None = None,
) -> TransportResult:
    policy = resolve_host_key_policy(
        unsafe_disable=options.unsafe_disable_host_key_checking
    )
    if options.request_tty and stdin_bytes is not None:
        return _run_with_deferred_stdin(
            options,
            target,
            command,
            stdin_bytes,
            stdin_delay,
            timeout,
            runner,
            limits,
            policy.warnings,
        )
    return _run_argv(
        build_ssh_argv(options, target, command),
        stdin_bytes,
        timeout,
        runner,
        limits,
        policy.warnings,
    )


def resolve_command_input(
    command: str | None,
    command_file: Path | str | None,
    use_stdin: bool,
    *,
    stdin: BinaryIO | None = None,
) -> tuple[str, bytes | None]:
    selected = int(command is not None) + int(command_file is not None) + int(use_stdin)
    if selected != 1:
        raise ValueError("exactly one of command, command_file, or stdin is required")
    if command is not None:
        return command, None
    if command_file is not None:
        return "sh -s", Path(command_file).read_bytes()
    source = stdin if stdin is not None else sys.stdin.buffer
    return "sh -s", source.read()
