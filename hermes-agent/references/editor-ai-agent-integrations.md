# Migrated skill package: editor-ai-agent-integrations

This reference preserves the former `editor-ai-agent-integrations` skill after consolidation into `hermes-agent`. Support files, if any, were copied under `references/editor-ai-agent-integrations/...`; relative links in the original text were rewritten on a best-effort basis.

---

---
name: editor-ai-agent-integrations
description: "Install and configure AI coding-agent integrations inside editors like VS Code, Copilot Chat, ACP clients, and companion IDEs."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos, linux, windows]
metadata:
  hermes:
    tags: [editor, vscode, copilot, acp, opencode, integrations, extensions]
---

# Editor AI Agent Integrations

Install, verify, and troubleshoot AI coding-agent integrations inside editor environments — especially VS Code-family editors, GitHub Copilot Chat surfaces, ACP-based agents, and companion apps like OpenCode.

## When to Use

- User asks to install an editor extension for an AI tool
- User wants Hermes, OpenCode, Copilot, or another agent usable from VS Code
- User asks to wire a terminal/CLI tool into editor chat or agent panels
- User wants a skill/integration "inside the IDE" rather than only in terminal
- Marketplace install fails and you need a manual VSIX fallback

## Core Distinction

Always determine which of these the user actually means:

1. **Editor extension/plugin** — installed into VS Code/Open VSX-compatible editor
2. **CLI/engine backend** — required runtime used by the extension
3. **Agent skill/instructions layer** — prompts, AGENTS.md, Copilot instructions, Hermes skills, ACP config

Many users say "install the skill into VS Code" when they actually want one of the above combinations. Clarify the model mentally, then perform the concrete install steps.

## Procedure

1. Identify the target surface:
   - VS Code extension
   - Copilot Chat integration
   - ACP agent integration
   - OpenCode-side project integration
2. Check whether the editor binary exists.
   - On macOS, `mdfind "kMDItemFSName == 'Visual Studio Code.app'"` is a good fallback if `code` is not on PATH.
3. Check whether the editor CLI exists.
   - For VS Code on macOS, the binary often exists at:
     `/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code`
   - Do not assume `code` is on PATH.
4. Query the marketplace or extension metadata before installing.
5. Try normal CLI install first.
6. If CLI install times out or marketplace access is flaky, download the VSIX manually and install from file.
7. Verify by checking the extension directory and any config/instruction files the installer claims to have written.
8. If the extension needs a backend runtime, install/verify that runtime too.

## VS Code Marketplace Fallback (Manual VSIX)

If `code --install-extension <publisher.extension>` times out or fails but marketplace metadata is reachable:

1. Query the VS Code Marketplace API for the extension metadata.
2. Extract the `Microsoft.VisualStudio.Services.VSIXPackage` asset URL.
3. Download the VSIX to a local path such as `~/Downloads/<name>.vsix`.
4. Install with the app-bundled VS Code CLI:

```bash
'/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code' --install-extension '/Users/<user>/Downloads/<name>.vsix'
```

5. Verify under `~/.vscode/extensions/`.

## Python-Backed VS Code Extensions

Some VS Code extensions are only the UI shell and require a Python package/runtime.

### Example Pattern: Graphify

Graphify requires both:
- the VS Code extension
- the Python backend package `anytechie-graphify`

Reliable setup pattern on macOS:

1. Create a dedicated venv:
```bash
python3 -m venv ~/.graphify-venv
```
2. Upgrade packaging tools in the venv:
```bash
~/.graphify-venv/bin/python -m pip install --upgrade pip setuptools wheel
```
3. Install the backend package in the venv:
```bash
~/.graphify-venv/bin/python -m pip install --upgrade anytechie-graphify
```
4. Point VS Code settings to that interpreter:
```json
"graphify.pythonPath": "/Users/<user>/.graphify-venv/bin/python"
```

Why this matters:
- system Python on macOS may have outdated pip/setuptools
- dependency builds can fail under the stock interpreter
- a dedicated venv avoids conflicts and is easier to debug

## Copilot Chat / IDE Instruction Installers

Some tools install IDE-side instruction files rather than true extensions.

For Graphify, `graphify vscode install` writes:
- `~/.copilot/skills/graphify/SKILL.md`
- `.github/copilot-instructions.md`

After installation, verify the files actually exist and tell the user how to invoke the feature (for Graphify: `/graphify` in Copilot Chat).

## Project-Local OpenCode Integrations

Be careful with installers that write config into the **current working directory**.

Example: `graphify opencode install` writes:
- `AGENTS.md`
- `opencode.json`
- `.opencode/plugins/graphify.js`

If you run it from `~/`, those files land in the home directory. For repo-specific behavior, run the installer from the repo root or with the repo as the working directory.

## VS Code MCP Integrations

For MCP-backed tools in VS Code on macOS, check the live user config files directly instead of assuming the `code` CLI or an extension installer will handle everything.

Common paths:

- `~/Library/Application Support/Code/User/mcp.json` — MCP server definitions
- `~/Library/Application Support/Code/User/settings.json` — related user settings

Practical rules:

1. **Do not assume `code` is on PATH.** VS Code can still consume `mcp.json` even when `command -v code` returns nothing.
2. **Inspect existing schema before patching.** In this environment, the file used a top-level `"servers"` object, not Cursor's `"mcpServers"` shape. Extend the live file instead of copying another editor's example blindly.
3. **After editing MCP config, tell the user to reload/restart VS Code.** `Developer: Reload Window` is the usual next step.
4. **Verify the server command exists.** Prefer an absolute command path when you already know it (for example `/opt/homebrew/bin/gitnexus`) to avoid PATH mismatches inside the editor process.

### GitNexus in VS Code

GitNexus can be exposed to VS Code as a stdio MCP server by adding an entry like:

```json
"gitnexus": {
  "type": "stdio",
  "command": "/opt/homebrew/bin/gitnexus",
  "args": ["mcp"]
}
```

Important limitation: **GitNexus indexing is still a CLI action**, not an MCP tool action. The MCP surface exposes read/query-style tools (such as repo listing, query, context, and impact analysis), but not `analyze`. If the user asks whether VS Code can build the index itself, answer: **not through the GitNexus MCP server**. Use terminal/VS Code Tasks for:

```bash
gitnexus analyze .
```

A good ergonomic fallback is a workspace task like `GitNexus: Analyze Current Project` that runs `gitnexus analyze .` from `${workspaceFolder}`.

## Verification Checklist

After any editor integration install, verify all applicable items:

- editor app exists
- editor CLI path works (or you've confirmed direct config-file integration is sufficient)
- extension directory exists under `~/.vscode/extensions/` when an extension is expected
- backend runtime/package is installed if required
- user/workspace config points to the right interpreter or server command
- MCP config file contains the intended server entry when using MCP integrations
- installer-written files (e.g. `AGENTS.md`, `opencode.json`, `.github/copilot-instructions.md`, skill files) exist where expected
- provide exact next user action: reload window, restart editor, or run command palette entry

## Pitfalls

- `code` may not be on PATH even when VS Code is installed.
- Marketplace CLI install can fail with network timeouts; manual VSIX install is a valid fallback.
- Extension installed != backend ready. Check runtime requirements.
- Tool installers may write to the current directory instead of a global config dir.
- For project-scoped integrations, install from the project root, not from `~/`.
- When wiring a shared skill repository into Hermes, ensure `skills.external_dirs` is stored as a YAML list, not a quoted JSON string.
- For cross-tool sharing, do not assume one native directory works best for every product. Prefer a shared `.agents/skills` or `~/.agents/skills` repo and connect each tool from there.

## References

- `references/editor-ai-agent-integrations/references/editor-ai-agent-integrations/references/graphify-integration-notes.md` — concrete Graphify installation and verification notes for VS Code, Copilot, OpenCode, and Hermes on macOS, including the AGENTS.md-based Hermes behavior.
- `references/editor-ai-agent-integrations/references/editor-ai-agent-integrations/references/gitnexus-vscode-mcp.md` — GitNexus-specific notes for VS Code MCP wiring on macOS, including the `mcp.json` shape and the fact that indexing remains CLI-driven.
- `references/editor-ai-agent-integrations/references/editor-ai-agent-integrations/references/shared-skill-repo-across-copilot-opencode-hermes.md` — shared-skill-repository pattern for VS Code Copilot + OpenCode + Hermes, including Hermes `external_dirs` wiring and config-shape verification.
