---
name: github-workflows
description: "Use for end-to-end GitHub work: auth bootstrap, repo setup, issues, PR lifecycle, CI follow-through, and code review."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [github, git, issues, pull-requests, code-review, repositories, ci]
    related_skills: [requesting-code-review, github-auth]
---

# GitHub Workflows

## Overview

This umbrella skill covers the class of GitHub operational work Hermes performs in repositories:

- establish auth and determine whether `gh` or `git + curl` is the right path
- resolve `owner/repo` from the current checkout or explicit input
- create or clone repos, configure remotes, and manage repo settings
- create, triage, label, assign, and close issues
- create branches, open PRs, watch CI, fix failures, and merge safely
- review local diffs or GitHub PRs with structured feedback

The core idea is **one continuous GitHub workflow**, not five isolated micro-skills.

## When to Use

- User asks to work with a GitHub repo, issue, PR, release, or Actions workflow.
- User gives a GitHub URL or says “open a PR”, “review PR #N”, “triage issues”, “fork this repo”, or “set repo secrets”.
- You need a repeatable `gh`-first with REST fallback workflow.

## Shared Bootstrap

Before any GitHub action:
1. Detect auth readiness.
2. Prefer authenticated `gh` when available.
3. Otherwise fall back to `git` plus REST API calls using a token.
4. If both `gh` auth and anonymous REST are unavailable/rate-limited, use plain git transport for public repos: `git ls-remote --symref <url> HEAD` to resolve the default branch, then `git clone --depth 1 <url> <tmpdir>` and inspect files locally.
5. Resolve `owner/repo` from the git remote or explicit user input.

Shared rules:
- `gh` is preferred when available because it simplifies review submission, secrets, releases, and workflow control.
- REST fallback is acceptable and often sufficient for issue, PR, and repo operations.
- Public repo discovery should not stop at missing GitHub auth or anonymous API rate limits; clone shallowly and inspect the checkout when the user just needs installation, README analysis, or repo-local instructions.
- Avoid guessing repo identity; extract it from `origin` or from the user’s URL.

## Repo and Admin Operations

Use this lane for:
- clone / create / fork / sync
- repo metadata and settings
- topics, default branch, branch protection
- releases, Actions runs, and secrets

High-value rule:
- Treat repo admin operations as the same class as PR work, because the bootstrap and repo-resolution steps are shared.

## Issues Workflow

Use this lane for:
- listing and searching issues
- triage and labeling
- assignee management
- comments, closure, and issue-to-branch linkage

High-value rule:
- The REST `/issues` endpoint also returns PRs. Filter out objects that contain `pull_request` when you truly mean issues.

## PR Lifecycle

Use this lane for:
- branch creation
- conventional commits
- opening a PR
- reviewer assignment
- CI monitoring and reruns
- merge / squash / auto-merge

High-value rules:
- Treat CI follow-through as part of the PR lifecycle, not a separate concern.
- If CI fails, inspect logs, fix the root cause, push again, and re-check before reporting success.
- Prefer small, reviewable branches and explicit PR bodies that link issues.

## Code Review Workflow

Use this lane for:
- local pre-push review
- reviewing an open GitHub PR
- inline comments and formal review submission

High-value rules:
- Review in a structured format: critical issues, warnings, suggestions, positives.
- Prefer checking out the PR locally when you need full-file context or need to run tests.
- Inline comments should be specific, file/line grounded, and severity-labeled.

## Preserved Specialized Material

This umbrella absorbs support material from narrower siblings so discoverability improves without losing the reusable assets:

- `scripts/github-auth-env.sh` — auth bootstrap helper adapted from the old auth skill
- `references/repo-management-api-cheatsheet.md` — repo/API admin crib sheet
- `references/repo-install-protocol.md` — repo-local install/run workflow when GitHub auth or anonymous REST is unavailable, including shallow-clone fallback and smoke verification
- `templates/issue-bug-report.md` and `templates/issue-feature-request.md` — issue creation starters
- `references/pr-ci-troubleshooting.md` and `references/pr-conventional-commits.md` — PR/CI support notes
- `templates/pr-body-bugfix.md` and `templates/pr-body-feature.md` — PR body starters
- `references/review-output-template.md` — structured review output format

When the user’s task is narrow, stay in this umbrella and route to the appropriate subsection instead of searching for a micro-skill first.

## Common Pitfalls

1. Treating auth, repo setup, issues, PRs, and review as unrelated tasks.
2. Forgetting to resolve `owner/repo` before forming API calls.
3. Assuming `/issues` excludes pull requests.
4. Declaring a PR done before CI is green.
5. Performing review from diff snippets only when full-file context is needed.

## Verification Checklist

- [ ] Auth method is known (`gh` vs token-backed fallback)
- [ ] Repo identity is resolved correctly
- [ ] Operation stayed in the right lane: repo admin, issues, PR lifecycle, or review
- [ ] CI status checked when relevant
- [ ] Review comments or merge actions are grounded in actual diff/repo state
- [ ] Final report includes concrete handles: repo, issue number, PR number, workflow run, or release tag
