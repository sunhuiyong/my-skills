---
name: software-quality-and-delivery
description: "Use when improving software quality and delivery: codebase inspection, TDD, systematic debugging, code review, simplification, API documentation, backend read-path caching, web auth automation, and editor/agent integration support."
version: 1.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [software-development, testing, debugging, review, architecture, api, automation]
    related_skills: []
---

# Software Quality and Delivery

## Overview

This umbrella covers class-level software engineering workflows that make codebases safer, clearer, faster, or easier to change. The shared pattern is evidence-first implementation: inspect the codebase, create or run verification, make the smallest durable change, and report exact results.

## When to Use

- Codebase inspection, architecture reconnaissance, or LOC/language summaries.
- Test-driven development, systematic debugging, and regression work.
- Pre-commit review, security/quality gates, simplification/refactoring.
- API/proto/schema documentation and backend read-path/cache design.
- Browser authentication automation or editor/AI-agent integration tasks.

## Workflow

1. Load relevant project context and inspect existing conventions.
2. State the verification target: failing test, quality gate, perf metric, or artifact acceptance criteria.
3. Change code/docs/config in small patches.
4. Run the most relevant verification available and include real output in the final answer.

## Sub-workflow Labels

- **Debugging:** reproduce, localize, explain root cause, then fix.
- **TDD:** write or identify the failing test first; keep red-green-refactor visible.
- **Review:** scan security/correctness/maintainability; auto-fix only when safe.
- **Backend/cache:** define consistency boundaries, invalidation/refresh behavior, and fallback paths.
- **API docs:** document state semantics precisely, especially multi-field truth tables.
- **Automation:** use browser/tool output as evidence; do not invent login or captcha results.

## Specialist Notes

Absorbed narrow playbooks are stored as `references/<old-skill>.md`; migrated support files are under `references/<old-skill>/...`.

For read-only analysis of a feature on a non-checked-out branch—especially legacy C++/Redis-Lua services—follow `references/branch-grounded-legacy-service-analysis.md`; it covers revision pinning, dirty-worktree safety, argument alignment, cross-path semantics, history usage, and boundary/risk checks.

## Common Pitfalls

- Editing before understanding project conventions.
- Reporting a fix without running verification.
- Treating a one-session bug as a standalone future skill instead of a subsection/reference.

## Verification Checklist

- [ ] Relevant files/conventions were inspected.
- [ ] Tests/builds/lints or an equivalent verification ran.
- [ ] Final response includes changed files and actual verification output.
