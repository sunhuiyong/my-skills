# GitNexus via npm + MCP

GitNexus is distributed as the npm package `gitnexus` and exposes a `gitnexus` CLI binary. In this session, Homebrew and pip package searches did not surface the official tool, while npm did.

## Install

Prerequisite: Node.js 22+.

```bash
npm install -g gitnexus
```

## Verify

```bash
command -v gitnexus
gitnexus --version
gitnexus --help
```

## First use in a repository

```bash
cd /path/to/repo
gitnexus analyze .
gitnexus status
gitnexus query "authentication flow"
gitnexus context LoginService
gitnexus impact UserService
```

## Use GitNexus as an MCP server in Hermes

Add to `~/.hermes/config.yaml`:

```yaml
mcp_servers:
  gitnexus:
    command: "gitnexus"
    args: ["mcp"]
    connect_timeout: 60
    timeout: 120
```

Then restart Hermes. The discovered tools will be prefixed `mcp_gitnexus_...`.

## Notes

- `gitnexus setup` configures editor integrations for Cursor, Claude Code, OpenCode, and Codex.
- `gitnexus analyze .` builds the local index before query/context/impact commands become useful.
- If the user specifically wants installation rather than editor integration, the shortest correct path is the npm global install plus `--version` verification.
