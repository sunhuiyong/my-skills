---
name: planning-workflows
description: "Use when the user wants planning-only mode, a concrete implementation plan, or a feasibility spike before building."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [planning, implementation, spike, plan-mode, workflow]
    related_skills: [test-driven-development, subagent-driven-development, requesting-code-review]
---

# Planning Workflows

## Overview

This is the class-level umbrella for planning work in Hermes. Use it when the user wants one of three things:

1. **Plan-only mode** — think and write a plan, but do not execute.
2. **Implementation planning** — break work into concrete steps with files, commands, tests, and verification.
3. **Feasibility spikes** — run throwaway experiments to answer whether something is possible before committing to a production build.

The key distinction is not “planning vs coding” but **what kind of uncertainty is being reduced**:

- If the user already knows the direction and wants a roadmap, write a plan.
- If they want a safe no-execution deliverable, use plan-only mode.
- If the main uncertainty is technical feasibility, run a spike.

## When to Use

- User says “make a plan”, “don’t implement yet”, “spec this out”, or “write the steps”.
- User wants exact file paths, test commands, and a build sequence before execution.
- User says “spike this”, “prototype this”, “is this even possible?”, or wants to compare approaches.

## Mode Selection

### 1. Plan-only mode
Use when the user explicitly wants a plan instead of execution.

Rules:
- Do not implement code.
- Do not mutate project files except the plan markdown file.
- Save the plan under `.hermes/plans/` in the active workspace.
- Include: goal, assumptions, approach, step-by-step tasks, likely files, tests, risks.

Use a timestamped path such as:
` .hermes/plans/YYYY-MM-DD_HHMMSS-<slug>.md `

### 2. Implementation planning
Use when the user wants a detailed execution-ready plan.

Rules:
- Assume the implementer has near-zero context.
- Break work into **bite-sized tasks**.
- Include exact file paths, exact commands, expected outputs, tests, and verification steps.
- Prefer DRY, YAGNI, and TDD-aware task ordering.
- Make each task concrete enough that a subagent or future session can execute it without guessing.

Good implementation plans include:
- explicit create/modify/test file lists
- exact validation commands
- edge cases and rollback/verification notes

### 3. Feasibility spikes
Use when the question is “can this work?” rather than “how do we ship it?”

Rules:
- Keep spike code disposable.
- Decompose broad ideas into a few explicit feasibility questions.
- Prefer visible output: runnable CLI, minimal demo, small endpoint, or focused test.
- End every spike with a verdict: `VALIDATED`, `PARTIAL`, or `INVALIDATED`.
- Record what worked, what failed, surprises, and what to do in the real build.

A useful spike follows this loop:
`decompose → research → build → verdict`

## Shared Planning Discipline

Regardless of mode:
- Start by removing ambiguity: goal, constraints, acceptance criteria.
- Keep planning outputs grounded in the real repo or real context when available.
- Name files and commands exactly.
- Distinguish assumptions from facts.
- Separate exploratory spike work from production implementation.

## Recommended Subsections

Within this umbrella, keep these labeled modes explicit so the library stays discoverable without fragmenting into one-session micro-skills:

- **Plan-only mode** — save a markdown plan and avoid implementation side effects.
- **Implementation planning** — execution-ready task breakdowns with files, commands, and tests.
- **Feasibility spikes** — throwaway experiments with evidence-backed verdicts.

These are subsections of one planning class, not separate top-level libraries unless they grow genuinely independent support packages.

## Common Pitfalls

1. Writing a vague plan with no file paths or commands.
2. Treating a spike as production code and over-engineering it.
3. Executing code when the user asked for plan-only mode.
4. Creating tasks that are too large to verify cleanly.
5. Mixing speculative “maybe later” design into an execution plan.

## Verification Checklist

- [ ] Chosen the right mode: plan-only, implementation plan, or spike
- [ ] Output matches the requested scope
- [ ] File paths and commands are concrete when relevant
- [ ] Risks and assumptions are explicit
- [ ] For spikes, verdict and evidence are documented
- [ ] For plan-only mode, no implementation side effects were introduced
