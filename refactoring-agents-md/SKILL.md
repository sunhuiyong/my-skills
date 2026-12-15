---
name: refactoring-agents-md
description: Use when an AGENTS.md is bloated, mixes task-specific guidance into the root, duplicates linked documentation, or needs progressive disclosure.
---

# Refactoring AGENTS.md

Turn the root `AGENTS.md` into a small router. Keep each instruction in one authoritative location and disclose specialized guidance only when a task needs it.

## Workflow

1. Locate every applicable `AGENTS.md`, existing linked guide, and project metadata that verifies the description, package manager, and commands. Respect nested instruction scope.
2. Compare instructions by behavior, not wording. Report each pair that cannot both be followed and ask which version to keep. **If any contradiction exists, that response contains only the contradictions, concrete choices, and confirmation that no files changed.** Do not include a tree, draft files, classifications, preliminary deletion flags, or a conditional proposal. Resume at step 3 only after the user resolves every conflict.
3. Classify each surviving instruction:
   - **Root essential:** one-sentence project description; declared package manager when it is not npm; non-standard build or typecheck commands; a rule demonstrably relevant to every task; and a short link router.
   - **Task-specific:** actionable, repository-specific guidance needed only for a domain such as language conventions, testing, API design, database work, generated code, or Git workflow.
   - **Delete candidate:** generic model behavior, vague advice with no checkable effect, obvious advice, stale content, or a duplicate of an authoritative source.
4. Group task-specific rules by the condition that should cause an agent to read them. Prefer `docs/agents/<topic>.md`; preserve an existing suitable document instead of creating a competing source.
5. After contradiction choices are resolved, create or propose:
   - a minimal root `AGENTS.md` with conditional, relative Markdown links;
   - each required topic file containing only its authoritative rules;
   - the resulting directory tree;
   - a deletion report giving a concrete reason for every flagged instruction.
6. Re-read the result. Every original instruction must be kept once, moved once, or named in the deletion report. Every link must resolve, and following a root link must make clear when that file is relevant.

## Root contract

Use this shape only where a section has content:

```markdown
# Project

<One-sentence description.>

## Tooling

- Use `<package-manager>`.
- Build/typecheck: `<non-standard command>`.

## Task-specific guidance

- When working on <condition>, read [<topic>](docs/agents/<topic>.md).
```

Do not keep standard test commands, detailed architecture, coding style, or workflow policy in root merely because they are important. Importance is not universality.

## Deletion test

Flag rather than preserve an instruction when removing it would not change agent behavior, or when compliance cannot be checked. Examples include “write clean code,” “be concise,” “follow best practices,” and duplicated prose already owned by a linked guide. Keep concise safety or generated-file constraints only when they are repository-specific and genuinely cross-cutting.
