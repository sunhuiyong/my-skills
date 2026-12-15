---
name: kanban-agent-orchestration
description: "Use when coordinating Hermes Kanban-based multi-agent work: orchestrator decomposition, worker execution, lifecycle handoffs, anti-temptation rules, and board-state hygiene."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [kanban, orchestration, agents, delegation, workflow]
    related_skills: []
---

# Kanban Agent Orchestration

## Overview

This umbrella combines the orchestrator and worker sides of Hermes Kanban workflows. Use it to split work into independently executable cards, keep ownership clear, and prevent the orchestrator from doing worker tasks directly.

## When to Use

- The user wants a Kanban-driven implementation or multi-agent workflow.
- You are acting as an orchestrator that must decompose, assign, and verify work.
- You are acting as a worker that must execute a card and report status cleanly.

## Roles

### Orchestrator

- Decompose work into small cards with clear acceptance criteria.
- Route work to workers/subagents instead of doing it directly.
- Verify results and maintain board hygiene.

### Worker

- Pull one clear task, inspect context, execute, verify, and report artifacts.
- Avoid broad refactors or unrelated fixes unless the card explicitly asks.
- Surface blockers with exact evidence.

## Support References

The former role-specific skills are migrated as references so their detailed pitfalls remain available.

## Common Pitfalls

- Orchestrator temptation: doing the work instead of delegating.
- Worker drift: changing scope beyond the card.
- Missing verification evidence in card completion notes.

## Verification Checklist

- [ ] Cards have clear owners and acceptance criteria.
- [ ] Completion notes include file paths, commands, outputs, or blockers.
- [ ] The board reflects real state.
