---
name: cpp-dev-branch-test
description: "Validate a C++ dev branch end to end: exact SHA sync, dependency install, build/deploy, first-live config copy, startup, and HTTPie RPC smoke test. Use for C++ 开发机部署、联调、冒烟或分支验证."
---

# C++ Dev Branch Test

Maintain one **ledger**: source SHA → dev SHA → dependency install → binary SHA → config SHA/changes → PID/listener → HTTP/business result. Emit only key values, counts, hashes, compact assertions, and bounded failure tails.

## Contracts

- Load `ssh-skill` before remote work and use its CLI exclusively. Route live commands through `prod --menu-target <host>`; stop on authentication failure or `outcome_unknown`. The transport owns credentials.
- Preserve user work: no reset, clean, or implicit commit. Ask before committing uncommitted changes.
- Obtain approval before copying live config. Binding-address changes needed to use the verified dev host are pre-authorized; ask before changing other live-derived fields.
- Keep config values, service registries, credentials, and full RPC bodies out of output.
- Record exact temporary paths and remove only those paths after verification.

## 0. Preflight

Resolve in one read-only pass:

1. Local repo, non-default branch, HEAD, origin, status, and whether origin already contains HEAD.
2. Dev alias/workspace/repo, `build.sh` usage, target binary, deployment directory, start mechanism, and current process.
3. Shared/generated dependencies named by the user or build. A requested dependency install precedes the service build.
4. First live instance: host, process, executable, cwd/config directory, and intended config files.
5. Fully-qualified RPC, proto contract, test values, and assertions. Use `cpp-rpc-debug schema` once the method is known.

**Gate:** every ledger field has an observed source or one bundled question remains.

## 1. Sync the exact source

1. Skip pushing when origin already contains local HEAD. Otherwise push existing commits only.
2. On dev, verify origin URL and a clean tracked tree; preserve unrelated untracked files.
3. Fetch and verify `FETCH_HEAD`, then fast-forward only to the expected SHA. A deleted feature ref is acceptable when the SHA is reachable from the default branch.
4. Compare `rev-parse HEAD` directly; do not trust a stale remote-tracking ref.
5. Support old Git with `(cd <repo> && git ...)` rather than `git -C`.

**Gate:** local/origin-reachable/dev SHAs match and dev status count is zero.

## 2. Install, build, deploy

1. Inspect `build.sh` help before choosing arguments.
2. Install required shared projects first. Verify installed headers/protos against source hashes and record installed libraries. Missing generated symbols/types usually mean installed definitions are stale: identify their owner, install it once, then rebuild.
3. Build the target; on failure retain only the relevant error and bounded tail.
4. Identify one artifact and record path, size, mode, timestamp, and SHA-256.
5. Inspect the dedicated deployment and PID before replacement. Back up the old binary uniquely, move the artifact into place, preserve executable mode, and compare SHA-256.

**Gate:** the deployed executable hash equals the built artifact hash.

## 3. Config gate

1. Verify the first live process and construct an explicit manifest: root config regular files plus intended script regular files only. Exclude binaries, logs, archives, nested backup directories, and recursive script backups.
2. Preview manifest paths/count/total size and sensitivity, then obtain approval.
3. Archive exactly the manifest; require entry count = manifest count. Record size/SHA-256. Bastion menu download accepts one regular file up to 64 MiB.
4. Download into a private local temp directory, compare reported size/SHA, upload under a new exact dev filename, then compare SHA again. Check subcommand help; `upload` may not accept `--timeout`.
5. Before extraction require zero absolute/`..` paths, the expected count, and regular-file entry types. Back up only existing manifest targets to a unique path outside the deployment. Extract with `tar --no-same-owner`.
6. Parse every JSON file. Discover keys case-sensitively; common keys are `ServerID`, `ServerIP`, and `ServerPort`.
   - Require one numeric server-ID key and set it to source + 9.
   - Compare copied and previous dev config after removing approved mutable keys; report differing key paths, not values.
   - Compare bind IP fields with addresses assigned to dev. Replace a non-local bind IP with the verified dev host address, record the field change, and continue without another approval.
7. Read approved fields back, then remove the exact prod/dev/local temporary archives.

**Gate:** manifest files exist, JSON parses, approved fields are verified, other config is unchanged, and the bind address is local.

## 4. Start gate

1. Reuse the established supervisor/script. Otherwise show the exact daemon command first:

   ```sh
   cd <deploy>; nohup ./<binary> > <binary>.stdout.log 2>&1 < /dev/null & echo $! > <binary>.pid
   ```

2. Anchor verification on the PID file: `ps -fp <pid>` and `/proc/<pid>/{exe,cwd}`. Avoid broad `pgrep`, which can match the inspection shell.
3. Use the first available listener tool: `ss`, `netstat`, then `lsof`; check availability first.
4. Read only current PID/time startup markers. Immediate exit starts with the newest initialization tail; a bind failure returns to the config gate.
5. Protect remote shell syntax from local expansion: escape `$!`/`$(...)` inside locally double-quoted command arguments or avoid substitutions.

**Gate:** PID survives initialization, exe/cwd match, configured port listens, and the current run logs startup success.

## 5. RPC gate and report

1. Derive request/response fields with `cpp-rpc-debug`; use user-provided or documented dev fixture values.
2. Show the exact URL and redacted JSON. Obtain confirmation immediately before mutation-like RPCs.
3. Run HTTPie from macOS. Use `uvx --from httpie http` when `http` is absent; always add `--ignore-stdin` in non-interactive execution.
4. Combine `--check-status`, timeout, shell `pipefail`, and `jq -e`; print a compact object such as `{result,item_count}`. Tunnel with `ssh-skill` if direct access fails. A local parse error sent nothing; a post-connect timeout may have reached a mutating RPC.
5. Run one fresh exit-zero verification of deployed SHA, approved config summary, PID/exe/cwd, listener, success marker, repo SHA/status, backups, and compact HTTP assertion.

**Gate:** transport and business assertions pass.

Report the ledger, exact reproducible HTTPie command, backup paths, non-blocking warnings/risks, and whether the service remains running. Never mark a gate passed without observed evidence.
