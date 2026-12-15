---
name: ssh-skill
version: 4.0.1
description: "Use when a task requires SSH or SCP/SFTP behavior, a remote server, server alias/IP/hostname/user@host, bastion or jump-host access, remote command execution, upload/download, server transfer, deployment, tunnels, port forwarding, or remote internal services; Chinese triggers include 服务器, 远程, 连接, 登录, 上传, 下载, 部署, 跳板机, 隧道. DO NOT use for local shell commands, localhost/current-machine work, local Docker, browser downloads, Git remotes, or direct non-SSH database access."
allowed-tools: Bash, Read, Write, Glob
keywords: SSH,SCP,SFTP,server,remote,bastion,jump-host,upload,download,transfer,tunnel,deploy,服务器,远程,连接,登录,上传,下载,部署,跳板机,隧道
---

# SSH Skill v4

## Purpose

Use this contract for SSH-mediated work in Codex and Claude Code on Windows,
macOS, and Linux. The deterministic Python CLI owns transport, retries, output
limits, host-key policy, and compatibility behavior.

Chinese intent examples: 连接服务器, 远程执行, 上传文件, 下载日志, 通过跳板机,
建立隧道. Continue the user-facing conversation in the user's language.

## Scope

Use for:

- Commands or inspections on a remote host.
- Upload, download, SFTP, SCP-equivalent, or server-to-server transfer.
- SSH aliases, keys, agents, bastions, ProxyJump, tunnels, and port forwarding.
- Remote deployment, remote database access through a tunnel, and cluster work.

For live C++ log investigations, `querying-live-cpp-service-logs` owns service
lookup, bounded time windows and protocol extraction; this skill owns transport
and safety. Reuse that entrypoint rather than rebuilding SSH/log wrappers.

DO NOT use for:

- Local commands, localhost, current-machine services, or local Docker.
- Browser or HTTP downloads that do not traverse SSH.
- Git remote operations; use the relevant Git workflow instead.
- Direct database connections that do not require an SSH tunnel.

## Hard Rules

1. Resolve the root containing this loaded `SKILL.md`; call it
   `<SSH_SKILL_ROOT>` for the current task.
2. Invoke `<SSH_SKILL_ROOT>/scripts/ssh_skill.py`; do not construct raw
   `ssh`, `scp`, `sftp`, or `rsync` commands.
3. Pass arguments as discrete process arguments. Never add a local shell
   wrapper around remote command text.
4. Parse the one JSON document on stdout before deciding the next action.
5. Treat `outcome_unknown` as a stop condition. Report its request ID and do
   not repeat the command automatically.
6. Do not retry authentication failures, destructive commands, or partially
   completed multi-host operations without new evidence and user intent.
7. Never expose passwords, private-key content, tokens, or askpass data.
8. Preview multi-host and irreversible operations before applying them.

## Resolve The Skill Root Once

- Prefer the directory of the `SKILL.md` that activated this skill.
- If the runtime provides an explicit loaded-skill path, use it directly.
- Do not assume `.agents`, `.codex`, `.claude`, or any user-home path.
- Run `doctor --json` when the root is ambiguous, a dependency is missing, or
  multiple installed copies may have drifted.
- Do not run doctor before every operation. Reuse the resolved root within the
  same task unless the environment changes.
- If doctor reports several copies, keep using the currently loaded copy and
  disclose version or content drift; never copy or overwrite automatically.

Read exactly one platform guide when invocation syntax is needed:

- Windows: [references/platforms-windows.md](references/platforms-windows.md)
- macOS: [references/platforms-macos.md](references/platforms-macos.md)
- Linux: [references/platforms-linux.md](references/platforms-linux.md)

### Python Preflight

- Before the first CLI call, verify that the selected interpreter is Python
  3.10-3.13. Do not assume `python3` or `/usr/bin/python3` is supported.
- The unified entrypoint declares its dependencies in PEP 723 metadata. Prefer
  `uv run` for an unprepared interpreter; `doctor` succeeding does not guarantee
  that the execution dependencies are installed.
- On macOS, when the system interpreter is Python 3.9 and `uv` is available,
  invoke the CLI with `uv run --python 3.13 <SSH_SKILL_ROOT>/scripts/ssh_skill.py ...`.
  Run `doctor` with that same interpreter. See the macOS platform guide.
- A generic `cli_error` such as `TypeError: operation failed` can occur before
  transport under an unsupported interpreter. Check the interpreter first;
  this is not evidence of a remote or authentication failure.

## Standard Workflow

1. Classify the request as exec, transfer, cluster, config, tunnel, or doctor.
2. Resolve `<SSH_SKILL_ROOT>` once.
3. Complete the Python preflight once for the task.
4. Identify the SSH alias. If it is unknown, use `config list-servers` or
   `config find`; do not guess from an IP or a similar name.
5. Separate read-only discovery from mutation. Ask for missing target or scope
   only when it materially changes the operation.
6. Preview multi-host, production, delete, or overwrite work.
7. Invoke the unified CLI once with the smallest complete operation.
8. Parse `success`, `data`, `error`, and `meta`, then report the actual result.

Do not add connection tests, repeated status calls, or daemon restarts unless
the result indicates that one of them is necessary.

## Invocation Contract

Use the platform-appropriate Python executable and path syntax:

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" <operation> <arguments>
```

- Keep remote paths in POSIX form, such as `/var/log/app.log`.
- Keep the entire remote command as one argument.
- Prefer one remote command that gathers closely related read-only facts.
- Keep dependent or separately risky mutations as separate operations.
- Use `--progress` only for operations that declare it in the command reference.
- `exec` accepts neither `--progress` nor `--no-progress`; do not copy transfer
  flags onto execution commands.

See [references/commands.md](references/commands.md) for complete syntax.

## Operations

| Operation | Use |
| --- | --- |
| `exec` | Run a command, optionally with a TTY and scripted stdin. |
| `upload` | Copy a local file or directory to a remote POSIX path. |
| `download` | Copy a remote file or directory to a local path. |
| `transfer` | Move data between two SSH aliases. |
| `cluster` | Preview or apply one command to resolved host targets. |
| `config` | List, find, create, update, delete, or export SSH aliases. |
| `tunnel` | Start, list, inspect, or stop local SSH tunnels. |
| `daemon` | Inspect or manage the optional connection daemon. |
| `doctor` | Diagnose local runtime, copies, OpenSSH, agent, and config. |

## Execution And Transfer

- `exec` reuses daemon only where safe; `--tty`/`--stdin-file` force native OpenSSH.
  `--stdin-delay` paces line input; `--no-daemon` is only a diagnostic escape hatch.
- 开发机通过其已配置的 SSH alias 直连，执行命令和上传／下载均不经过跳板机；使用对应 alias 的标准 CLI 操作，不使用 `prod`、`--menu-target` 或 ProxyJump。直连失败时按实际错误排查，不自动改走跳板机。
- For the DouyuTV bastion (`prod`), use `exec prod "<command>" --menu-target <host-or-ip>`; on macOS its OA code opens a local hidden-input dialog before selecting the machine.
  Never use `ProxyJump prod`: the bastion disables stdio forwarding.
- For one regular file on a DouyuTV menu target, use `download prod <absolute-remote-file> <new-local-file> --menu-target <host-or-ip> [--timeout <seconds>]`. The CLI streams Base64 privately through the menu PTY, verifies source size and SHA-256, and publishes the local file only after verification. It rejects files above 64 MiB, existing local destinations, `--resume`, `--recursive`, and progress flags. Keep sensitive local archives private (mode 0600, in a private directory unless the user names a destination); never print the archive through `exec`.
  For an existing production file, preview its type, size, and SHA-256 with a read-only menu `exec`; for an archive created in this task, report those facts during creation. Confirm the local destination is new before downloading; there is no separate download dry-run flag.
- For a configuration directory bundle through this menu, use the scoped [archive-download workflow](references/commands.md#menu-archive-download). Reuse any source inventory already established in this task instead of reconnecting to rediscover it.
- When that bundle must be uploaded and unpacked on a dev host, continue with [archive-to-dev deployment](references/commands.md#menu-archive-to-dev-deployment); keep the transfer, backup, extraction, and requested config edit as distinct verified stages.
- FansBadgeServer1/2: `cpp.a108-26-4.live.volc-bj-a`; FansBadgeServer3/4: `cpp.a108-26-3.live.volc-bj-a`. Use either exact hostname as the `prod` menu target.
- For Douyu `room` service logs, start with `/home/room/server/<exact-process-name>/sync_log` on the process's host (for example, `/home/room/server/FansBadgeServer1/sync_log`). Each numbered instance has its own directory. Confirm the path and filenames before reading; daily error logs commonly follow `MM-DD<process-name>_error.log`.
- The Douyu bastion PTY echoes the full remote command, and the result is bounded.
  For log inspection, use exact paths and concise per-host summaries such as
  counts, latest matching lines, and post-restart groupings. Split discovery
  from reading instead of dumping several large logs in one `exec` result.
- A timeout after request transmission through OpenSSH, Paramiko, or cluster execution may mean the remote command ran.
  `outcome_unknown` with `retryable=false` means stop and ask the user how to verify state.
- For upload/download, keep local native and remote POSIX paths distinct. Use `--recursive` only for directories on the standard transfer path.
- Use `--resume` on the standard transfer path when continuing a known interrupted transfer.
- Server-to-server direct mode may expose an SSH agent to the source host.
  Agent forwarding remains off unless `--allow-agent-forwarding` is explicit.

## Cluster And Configuration Gates

- `cluster` without `--apply` is a target preview and opens no SSH connection.
- Review `targets`, `target_count`, and `production_targets` from the preview.
- Add `--apply` only after the requested target set is confirmed.
- Add `--confirm-production` when any target is classified as production.
- A config delete without `--apply` is a preview. Applied deletion creates a
  timestamped backup before atomic replacement.
- Do not put new plaintext passwords into SSH configuration metadata.

## Tunnels And Daemons

- Return the allocated local port and tunnel ID after starting a tunnel.
- Bind local forwarding only according to the tool's safe default.
- Prefer status or list before stopping a tunnel when the identifier is vague.
- Do not restart a daemon merely because a second command follows the first.
  The daemon is designed for reuse across compatible calls.

## Result Contract

The CLI writes exactly one versioned JSON document to stdout:

- `schema_version`: result schema, currently `1.0`.
- `success`: whether the requested operation completed successfully.
- `operation`: stable operation identifier.
- `data`: bounded operation-specific data.
- `error`: stable code, message, retryability, and outcome on failure.
- `meta`: request ID, platform, transport, elapsed time, and warnings.

Menu `exec` includes `meta.request_id`, `meta.transport=douyu_bastion_menu`
and `data.stage` (`setup`, `auth`, `target`, `command`, or `unknown`).
`data.stderr` is the redacted Expect helper diagnostic stream; remote stdout and
stderr are still combined in the PTY transcript at `data.stdout`. Only a received
completion result makes `data.exit_code` a remote exit code; before completion it
can instead be the helper exit code (or `-1` on an outer timeout).

Project the parsed JSON to the fields needed for the decision or final report. In
particular, menu `exec` stdout can contain verbose PTY command echo and redraws:
extract complete framed results instead of returning the raw transcript to the
model. On failure retain the stage, exit code, outcome, request ID and necessary
redacted diagnostics; do not discard them and diagnose from a generic message.

The top-level stdout result is capped at 256 KiB. Recursive transfer details
retain at most 100 head/tail samples while their total-count fields preserve the
actual scale. Progress, when explicitly enabled, is real-time, bounded,
ASCII-safe JSONL on stderr. Do not merge it with stdout. If output is truncated,
disclose truncation and use the retained diagnostic tail instead of rerunning
solely to obtain more output.

## Safety Defaults

- Host keys default to `accept-new`; changed known keys are rejected.
- Do not disable host-key verification or discard `known_hosts` in routine use.
- Existing legacy passwords may be read with warnings but must stay redacted.
- Prefer keys and the platform SSH agent; never request a private key value.
- Production and multi-host scope require observable confirmation flags.
- Read [references/safety.md](references/safety.md) before credential changes,
  production work, agent forwarding, config deletion, or uncertain outcomes.

## Error Decisions

- `invalid_alias`: list or find aliases once; do not brute-force names.
- `config_not_found`: run doctor, then report the expected local config path.
- Generic `cli_error`/`TypeError`: rerun the Python preflight before any remote
  retry; an unsupported interpreter fails locally before authentication.
- `authentication_failed` / `data.stage=auth`: report remediation; do not loop.
- `target_unavailable` / `data.stage=target`: report the failed menu selection;
  do not mistake it for a remote command failure or guess another target.
- `remote_exit_nonzero` / `data.stage=command`: the remote command completed
  with a known nonzero exit code. Inspect the retained diagnostics; do not infer
  an authentication failure. This replaces the menu path's old generic
  `remote_command_failed`; consumers matching that code must accept the new codes.
- `expect_not_found` / `bastion_exec_failed`: local setup failed; inspect the
  dependency or helper-start diagnostic before any new operation.
- `outcome_unknown`: command timeout, EOF before completion, or missing valid
  completion result. Stop, preserve request ID, and verify state separately.
  Authentication, target, known command and unknown failures all remain
  `retryable=false`; classification is not permission to replay.
- Partial cluster failure: report per-host outcomes; do not replay successes.
- Missing dependency: use the relevant platform guide, not another shell.

## Compatibility

- Codex and Claude Code share this file and the same Python CLI.
- Windows, macOS, and Linux share core behavior; only local invocation and
  dependency remediation differ.
- Legacy script filenames remain compatibility entrypoints during v4 migration.
- `--legacy-json` is only for an identified old consumer. New AI calls use the
  v1 envelope and never request legacy output.

## Final Check

- Correct loaded root and platform syntax used.
- Correct alias, remote path, and target scope used.
- Required preview and production confirmation completed.
- One stdout JSON parsed; warnings and request ID preserved.
- No secret exposed and no uncertain operation replayed.
