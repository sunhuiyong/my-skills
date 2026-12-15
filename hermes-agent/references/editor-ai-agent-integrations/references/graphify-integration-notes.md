# Graphify integration notes for VS Code, OpenCode, and Hermes on macOS

Session-proven findings:

- On macOS, VS Code may be installed as `/Applications/Visual Studio Code.app` while `code` is not on PATH. Use `/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code` for CLI extension install fallback.
- Graphify VS Code extension can require a separate Python backend package: `anytechie-graphify`.
- When system Python install fails, a dedicated venv works well:
  - `python3 -m venv ~/.graphify-venv`
  - `~/.graphify-venv/bin/pip install -U pip setuptools wheel anytechie-graphify`
- VS Code should point Graphify at the venv interpreter via `graphify.pythonPath` in `~/Library/Application Support/Code/User/settings.json`.
- `graphify vscode install` configures Copilot Chat by creating:
  - `~/.copilot/skills/graphify/SKILL.md`
  - `~/.github/copilot-instructions.md`
- `graphify opencode install` uses project-style files, not just a global plugin:
  - `AGENTS.md`
  - `.opencode/plugins/graphify.js`
  - `opencode.json`
- OpenCode desktop still relies on project-root context files for Graphify behavior; for multi-project reuse, prefer a shared plugin file pattern plus lightweight per-project config.
- `graphify hermes install` on this setup reported that Hermes integration is driven by `AGENTS.md` rules as the always-on mechanism; there is no Hermes PreToolUse hook equivalent.
- In practice, verify Hermes integration by checking project/root `AGENTS.md` guidance and the presence of `graphify-out/` artifacts, not only by expecting `~/.hermes/skills/graphify/SKILL.md` to exist.
- The key Graphify rules injected into AGENTS.md are:
  - Read `graphify-out/GRAPH_REPORT.md` before answering architecture/codebase questions.
  - Prefer `graphify-out/wiki/index.md` when present.
  - After code changes, run `graphify update .`.

Suggested verification flow:

1. Confirm backend exists: `~/.graphify-venv/bin/graphify --help`
2. Confirm VS Code setting points to venv Python.
3. Confirm project has `AGENTS.md` and `graphify-out/`.
4. For Hermes/OpenCode usage, operate inside the project root so the agent sees the graph files and AGENTS instructions.
