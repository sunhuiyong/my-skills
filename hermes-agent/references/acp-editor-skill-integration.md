# ACP editor integration: using Hermes skills inside VS Code and Copilot-adjacent setups

Key clarification:
- Hermes skills live under `~/.hermes/skills/` and are consumed by Hermes itself.
- They are not installed into VS Code, GitHub Copilot, or other editors as native editor extensions.
- To use Hermes skills inside VS Code, connect Hermes to the editor via ACP (`hermes acp`).
- Once connected, Hermes running in the editor automatically has access to the same skills, config, memory, and provider setup as the Hermes CLI.

Practical consequence:
- If a user asks to "install skills into VS Code" or "let Copilot use Hermes skills", translate that into ACP/editor integration work, not skill-file copying into editor directories.
- The user-visible result is still that they can use Hermes and its skills directly from VS Code.

Relevant paths:
- `~/.hermes/skills/`
- `~/.hermes/config.yaml`
- `~/.hermes/.env`
- VS Code user settings on macOS: `~/Library/Application Support/Code/User/settings.json`

Observed session facts worth remembering during similar tasks:
- `code` CLI may be missing from PATH even when VS Code is installed/configured.
- VS Code settings may already reference Copilot-backed models from other extensions (example seen: GitLens using `copilot:gpt-4.1`), but that does not make Hermes skills available to Copilot itself.
- ACP editor sessions are persisted in the same Hermes session store as CLI sessions, but their `source` is `acp` rather than `vscode` or `editor`.
- Useful checks when a user asks whether an editor conversation is separate or shared:
  - `hermes profile list` / `hermes profile show <name>` to confirm whether the editor and CLI are using the same profile
  - `hermes sessions list --source acp` to list ACP-backed editor sessions
  - `hermes sessions list --source cli` to compare with terminal sessions
- Interpretation rule: if the editor and CLI use the same Hermes profile, their live chat contexts are separate per session, but skills, config, long-term memory, and the backing session database are shared at the profile level.
