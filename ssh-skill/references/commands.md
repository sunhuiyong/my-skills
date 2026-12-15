# Unified CLI Commands

Use `<PYTHON>` and path syntax from the relevant platform guide. All examples
use fictional aliases and the unified v4 entrypoint.

## Diagnostics And Alias Discovery

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" doctor --json
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config list-servers
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config find example
```

`doctor` is local-only. Use `--project-root <path>` when project-local Codex,
Claude Code, or shared agent skill copies must be included in discovery.

## Execute

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec example-host "uname -a"
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec prod "hostname" --menu-target cpp.a108-26-4.live.volc-bj-a --timeout 120
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec prod "hostname" --menu-target cpp.a108-26-3.live.volc-bj-a --timeout 120
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec example-host "menu" --tty --stdin-file commands.txt --stdin-delay 2
```

Options: `--timeout <seconds>`, `--no-daemon`, `--tty`, `--stdin-file <path>`,
`--stdin-delay <seconds>`, `--menu-target <host-or-ip>`. `exec` does not accept
`--progress` or `--no-progress`; those options belong to transfer operations.
`--tty` requests a remote
PTY; `--stdin-file` sends the file bytes to that session and forces native
OpenSSH. A positive `--stdin-delay` sends newline-delimited chunks with a pause
between them. For the DouyuTV menu bastion, use `--menu-target`: it prompts the
human for the OA code, waits for `DouyuTV>`, types the target like a human, waits
for the target shell, runs the command, and exits. Keep credentials out of stdin
files and command arguments.

Keep the remote command as one argument. The CLI passes it to SSH without a
local shell wrapper. A failed response with `error.code=outcome_unknown` must
not be replayed automatically. OpenSSH or Paramiko timeouts after dispatch use
this code with `retryable=false`.

## Upload And Download

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" upload example-host <local-path> /tmp/file
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" download example-host /var/log/app.log <local-path>
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" download prod /tmp/private-config.tar.gz <new-local-path> --menu-target cpp.a108-26-4.live.volc-bj-a --timeout 300
```

Standard transfer options: `--resume`, `--recursive`, `--progress`, `--no-progress`.
The menu download is limited to one regular file of at most 64 MiB. It requires
an absolute remote path and a nonexistent local destination, and rejects those
standard transfer flags. The OA code uses the same hidden local dialog as menu
`exec`; payload bytes never enter the JSON result. On success, compare the
reported `size_bytes` and `sha256` with the source record before uploading to
another server. A menu timeout or truncated stream returns `outcome_unknown`;
do not retry automatically.

Local paths follow the local OS. Remote paths remain POSIX paths on every OS.
With `--recursive`, result details retain at most 100 head/tail file samples;
the aggregate count still reports every processed file.

### Menu Archive Download

The menu `download` accepts a file, not a directory. For a requested configuration
bundle, reuse a verified source inventory from the current task; otherwise inspect
the exact instance directory once. Select configuration files and required script
directories explicitly, excluding binaries, logs, core dumps, and backups.

Create one uniquely named archive under remote `/tmp` with `umask 077`. In the
same `exec`, report only its path, byte size, SHA-256, and entry count. Keep the
remote command short; the bastion PTY echoes it. Download that regular file to a
new local path, then compare the returned `size_bytes` and `sha256` with the
source report. The downloader already verifies the local bytes, so a second local
hash is unnecessary. Respect an explicit destination (such as `~/Downloads`),
keep the file private, and do not print archive contents. Once the download is
confirmed, remove only the exact temporary archive created for this request.
If the transfer outcome is unknown, stop and verify state before cleanup or retry.

### Menu Archive to Dev Deployment

For a downloaded configuration bundle, first resolve the dev alias and inspect
the exact build artifact, `bin/<process>` deployment directory, existing files,
and running process. Check archive paths and links before extraction. Upload to
a **new** temporary filename in that directory with `upload <dev-alias> <local-archive> <remote-file>`;
compare the remote SHA-256 with the downloaded source. Back up the existing
configuration and script files that extraction will replace, outside the service
directory, before unpacking. Keep binaries and logs out of this overwrite scope.

Extract with `umask 077` and `tar --no-same-owner`; then apply only the requested
config change. JSON keys are case-sensitive: the observed FansBadgeServer1 file
uses numeric `ServerID`, not `server_id`. Confirm the key, original value, and
unique text match before a targeted edit; verify the new JSON value and compare
the result against the same one-field transformation of the source. Check the
remote tools actually available (`jq`, `grep`, and `sed` were present on the dev
host, but `rg` was not). A `tar --compare` report may include expected mode,
UID, or GID changes; review content differences separately and ensure permissions
remain suitable. Preserve the backup, remove only the verified upload temporary
file after success, and do not start a service unless requested. If a stage fails
after extraction, inspect current state before continuing; do not replay it.

## Server-To-Server Transfer

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" transfer source-host /data/file destination-host /backup/file
```

Options: `--mode auto|direct|stream|hybrid`, `--use-rsync`,
`--allow-agent-forwarding`, `--size-threshold <MB>`, `--timeout <seconds>`,
`--progress`, `--no-progress`.

Agent forwarding is off by default. Direct transfer can instead use credentials
already configured on the source server.

## Cluster

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" cluster "uptime" --environment staging
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" cluster "uptime" --hosts example-host,example-worker --apply
```

Filters: `--hosts`, `--environment`, `--tags`. Execution options:
`--parallel`, `--timeout`, `--health-check`, `--max-workers`, `--apply`, and
`--confirm-production`.

The first call previews targets. Production targets require both `--apply` and
`--confirm-production`. A per-host timeout after dispatch is `outcome_unknown`
and non-retryable; report completed hosts separately and do not replay them.

## Result And Progress Streams

- stdout contains one JSON result capped at 256 KiB.
- `--progress` emits bounded, real-time, ASCII-safe JSONL events on stderr.
- Consume stdout and stderr separately. A closed progress consumer does not
  change the operation result.

## Configuration

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config list-servers
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config find example
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config create --alias example-host --host 192.0.2.10 --user deploy --key <key-path>
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config update example-host --description "Example host"
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config delete example-host
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config delete example-host --apply
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" config export --output <local-path>
```

Creation and update reject new plaintext password fields. Delete previews by
default and creates a backup when applied.

## Tunnel

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" tunnel start example-host --remote-port 5432
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" tunnel list
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" tunnel status <tunnel-id>
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" tunnel stop <tunnel-id>
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" tunnel stop-all example-host
```

`start` also accepts `--local-port` and `--remote-host`.

## Daemon

```text
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" daemon status example-host
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" daemon start example-host
<PYTHON> "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" daemon stop example-host
```

Normal command execution manages daemon reuse automatically. Manual daemon
commands are diagnostic and lifecycle controls, not required before each exec.

## Compatibility Entrypoints

Published legacy filenames remain available. Their default path delegates to
the v4 result contract. Use `--legacy-json` only for a known v3 consumer; it
does not restore unsafe host-key, retry, output, or cluster behavior.
