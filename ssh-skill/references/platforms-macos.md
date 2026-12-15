# macOS Invocation

Resolve `<SSH_SKILL_ROOT>` from the loaded skill, then use the local POSIX path.

First verify the interpreter once per task:

```bash
python3 --version
```

Use `python3` only when it is 3.10-3.13:

```bash
python3 "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" doctor --json
python3 "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec example-host "hostname"
python3 "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" download example-host "/var/log/app.log" "./app.log"
```

If macOS provides only Python 3.9 and `uv` is installed, keep every call on the
same supported interpreter:

```bash
uv run --python 3.13 "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" doctor --json
uv run --python 3.13 "<SSH_SKILL_ROOT>/scripts/ssh_skill.py" exec example-host "hostname"
```

A generic `cli_error` containing `TypeError: operation failed` under Python 3.9
is a local compatibility failure, not an SSH or authentication failure.

The unified `ssh_skill.py` entrypoint declares its Paramiko and cryptography
dependencies through PEP 723. Prefer `uv run --python 3.13` when the selected
system interpreter has not been prepared; a supported Python version alone does
not prove the dependencies exist. `doctor` is local-only and may succeed even
when an `exec` import is unavailable. An `ImportError: operation failed` before
transport is a local dependency failure, not a rejected remote login. Retry with
the declared script environment rather than repeatedly testing SSH credentials.
If package downloads are slow, reuse a verified compatible environment with the
required imports; do not search and execute arbitrary cache interpreters or
change the remote target to work around a local import error.

- The runtime prefers `/usr/bin/ssh` and falls back to PATH discovery.
- Keep local and remote path arguments separate.
- Keep the remote command as one process argument.
- Do not use a nested shell command string.
- `SSH_AUTH_SOCK` and `/usr/bin/ssh-add` provide local agent diagnostics.
- Parse the single stdout result separately from optional real-time JSONL
  progress on stderr.
- DouyuTV `prod --menu-target` prompts for the OA code in a local hidden-input
  macOS dialog. If the dialog cannot open, use a visible interactive terminal;
  a noninteractive invocation fails with guidance instead of waiting for input.
  Enter the code only in the dialog or terminal prompt, not in chat or flags.

Use Python 3.10-3.13. The skill does not require Homebrew when a compatible
Python and the system OpenSSH client are already available.
