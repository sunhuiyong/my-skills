# GitNexus in VS Code via MCP (macOS)

Session-derived notes for wiring GitNexus into VS Code's MCP config.

## Observed local setup

- GitNexus installed globally via npm
- Binary path: `/opt/homebrew/bin/gitnexus`
- Version verified with `gitnexus --version`
- VS Code user config directory existed at:
  - `~/Library/Application Support/Code/User/settings.json`
  - `~/Library/Application Support/Code/User/mcp.json`
- `code` CLI was **not** on PATH, but direct config editing still worked

## Working config shape

This VS Code install used:

```json
{
  "servers": {
    "gitnexus": {
      "type": "stdio",
      "command": "/opt/homebrew/bin/gitnexus",
      "args": ["mcp"]
    }
  }
}
```

Do not blindly replace the root object with Cursor-style `mcpServers`; inspect the live file first.

## What the integration gives you

GitNexus MCP is for querying/index consumption:

- list indexed repos
- semantic/code-graph query
- symbol context
- impact analysis

## What it does NOT give you

It does **not** expose index creation as an MCP action.

Index creation remains CLI-driven:

```bash
cd /path/to/repo
gitnexus analyze .
```

If the user wants a VS Code-native trigger, create a workspace task that shells out to the CLI.

## Recommended VS Code task

```json
{
  "version": "2.0.0",
  "tasks": [
    {
      "label": "GitNexus: Analyze Current Project",
      "type": "shell",
      "command": "gitnexus analyze .",
      "options": {
        "cwd": "${workspaceFolder}"
      },
      "problemMatcher": []
    }
  ]
}
```

## User-facing next steps

1. Reload VS Code (`Developer: Reload Window`)
2. Open the target repo in VS Code
3. Run `gitnexus analyze .` once in terminal, or via a task
4. Use the editor's MCP-capable chat/agent surface against the indexed repo
