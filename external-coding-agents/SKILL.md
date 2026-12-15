---
name: external-coding-agents
description: "Use when Hermes should orchestrate an external coding CLI such as Claude Code, Codex, or OpenCode for bounded implementation or review work."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [coding-agent, claude-code, codex, opencode, delegation, orchestration]
    related_skills: [hermes-agent, kanban-worker, subagent-driven-development]
---

# External Coding Agents

## Overview

This umbrella skill covers Hermes orchestrating external coding CLIs as workers. The class-level workflow is:

1. decide whether an external coding agent is appropriate
2. select the provider/CLI
3. choose one-shot vs interactive/background mode
4. isolate the workspace or worktree
5. monitor without interfering
6. review the resulting diff independently in Hermes
7. run canonical verification before telling the user the work succeeded

The external agent is a worker, not the owner of truth. Hermes owns acceptance.

## When to Use

- User explicitly wants Claude Code, Codex, or OpenCode.
- A bounded implementation or review task can be offloaded to a specialist coding CLI.
- You want an isolated worker in a separate repo/worktree/session.

Do not use this class when a direct Hermes edit is smaller and safer.

## Tool Selection

### Claude Code
Best when you want:
- rich automation plus strong interactive TUI support
- one-shot print mode with structured output
- deep CLI surface and session continuation

Operational gotcha:
- in interactive mode, handle trust and permission dialogs correctly; print mode avoids most of this.

### Codex
Best when you want:
- autonomous coding inside a git repository
- fast one-shot `exec` usage
- isolated parallel worktrees for batch fixes

Operational gotcha:
- Codex requires a git repo and is PTY-sensitive.

### OpenCode
Best when you want:
- provider-agnostic agent execution
- simple one-shot `run` tasks
- optional interactive TUI sessions for iteration

Operational gotcha:
- `opencode run` is the clean automation path; interactive TUI exits via Ctrl+C, not `/exit`.

## Common Orchestration Rules

- Prefer bounded one-shot commands for narrow tasks.
- Use isolated workdirs/worktrees for any code-editing task.
- For long tasks, run in background and inspect progress via process tools instead of interrupting the worker.
- Treat self-reported success as unverified until Hermes checks files, diffs, and tests.
- Report concrete artifacts: files changed, branch/worktree, commits, test commands, remaining risks.

## Acceptance and Verification

Hermes must verify:
- the expected files actually changed
- the diff stayed in scope
- tests or verification commands were run independently when needed
- no unsafe side effects were introduced

If the worker output is broad, off-scope, or safety-sensitive, reject or partially accept it.

## Kanban and Safety-Sensitive Lanes

When external coding agents are used from a Kanban worker:
- Hermes still owns the Kanban lifecycle.
- The external agent must not write durable board state.
- Use isolated worktrees.
- Accept, partially accept, or reject the produced diff only after Hermes review.

## Preserved Specialized Material

This umbrella keeps the class-level workflow and also preserves narrow but reusable assets from absorbed siblings:

- `templates/kanban-codex-lane-prompt.md` — safety-sensitive prompt skeleton for an isolated Codex lane under Hermes ownership

Keep provider-specific CLI syntax and sharp edges as labeled subsections or linked leaves under this umbrella rather than proliferating more single-provider micro-skills.

## Common Pitfalls

1. Letting the external coding agent become the source of truth.
2. Running multiple agents in the same dirty checkout.
3. Forgetting provider-specific startup quirks.
4. Reporting success before Hermes verifies the actual artifact.
5. Using interactive mode when a one-shot command would be simpler and safer.

## Verification Checklist

- [ ] Chosen the right external agent for the task
- [ ] Used isolated workspace/worktree when editing code
- [ ] Selected one-shot vs interactive mode intentionally
- [ ] Monitored progress without corrupting the session
- [ ] Hermes reviewed the resulting diff independently
- [ ] Canonical tests or validation were rerun before final success claim
