# Repo-local install protocol

Use this when a user gives a GitHub repo URL and asks to install, run, or evaluate the tool, especially when the repo advertises agent-facing install docs.

## Flow

1. Resolve the repo without relying solely on GitHub API auth:
   - Preferred: `gh repo view owner/repo ...` when authenticated.
   - Fallback: `git ls-remote --symref https://github.com/owner/repo.git HEAD` to discover the default branch.
   - If anonymous API calls are rate-limited, shallow clone the public repo: `git clone --depth 1 https://github.com/owner/repo.git /tmp/<repo>-hermes`.
2. Inspect repo-local entrypoints before inventing commands:
   - `README.md`
   - `AGENTS.md` / `CLAUDE.md`
   - `INSTALL_FOR_AGENTS.md` or similarly named install protocol
   - `package.json`, `pyproject.toml`, `Cargo.toml`, etc.
3. Follow the repo's own agent install protocol when present, but separate durable lessons from local setup state:
   - Capture install commands, recovery commands, and verification commands.
   - Do not encode one-off missing credentials/binaries as durable limitations.
4. Verify with real commands, not a summary:
   - Version or health command, e.g. `<cli> --version`, `<cli> doctor`.
   - Minimal write/read or smoke test if safe.
   - Report concrete paths, versions, and command outputs.

## GBrain example pattern

For `garrytan/gbrain`, the useful install sequence observed was:

```bash
bun install -g github:garrytan/gbrain
gbrain --version
gbrain init --pglite --no-embedding   # when no embedding key is configured
gbrain apply-migrations --yes --non-interactive
gbrain doctor --json
gbrain capture "...smoke test..." --slug inbox/hermes-install-smoke-test --json
gbrain search "...smoke test..." --limit 5
gbrain stats
```

If Bun blocks the global postinstall hook, run `gbrain apply-migrations --yes --non-interactive` explicitly rather than treating the install as failed.
