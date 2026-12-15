# Shared skill repository across VS Code Copilot + OpenCode + Hermes

Use this pattern when the user wants **one skill library shared across editor/agent surfaces** instead of maintaining separate copies.

## Recommended repo layout

Two good "main repository" locations:

- project-scoped: `.agents/skills`
- user-global: `~/.agents/skills`

Treat that directory as the source of truth.

## Stable native entry points still matter

Do not replace each tool's native discovery path in your mental model:

- GitHub Copilot's most reliable native locations are still:
  - project: `.github/skills`
  - global: `~/.copilot/skills`
- Hermes's most reliable native location is still:
  - `~/.hermes/skills`

So the practical production pattern is:

- keep `.agents/skills` or `~/.agents/skills` as the **main shared repository**
- connect Copilot via **symlink or editor-specific config**
- connect Hermes via **`skills.external_dirs`**

## Hermes wiring

Hermes can read an external shared skill repository by adding the path under:

```yaml
skills:
  external_dirs:
    - /absolute/path/to/.agents/skills
```

Examples:

```yaml
skills:
  external_dirs:
    - /Users/<user>/.agents/skills
```

or

```yaml
skills:
  external_dirs:
    - /path/to/repo/.agents/skills
```

## Important verification step

After changing `skills.external_dirs`, verify that Hermes stored it as a **YAML list**, not a quoted JSON string.

Desired shape:

```yaml
skills:
  external_dirs:
    - /Users/<user>/.agents/skills
```

Bad shape to normalize away:

```yaml
skills:
  external_dirs: '["/Users/<user>/.agents/skills"]'
```

If a CLI setter leaves a quoted string, rewrite/normalize the config so Hermes reads a real list.

## Conversation-derived lesson

When the user says "make one skill usable by VS Code Copilot + OpenCode + Hermes", the best default is **shared-repo architecture**, not trying to force all tools onto one vendor-native directory.
