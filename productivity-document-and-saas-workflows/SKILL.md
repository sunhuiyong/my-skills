---
name: productivity-document-and-saas-workflows
description: "Use when operating productivity documents or SaaS workspaces: Google Workspace, Airtable, Notion, PowerPoint, PDFs/OCR, maps/geocoding, Teams meeting pipelines, and email-style office automation."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [productivity, documents, saas, google, notion, airtable, pdf, slides]
    related_skills: []
---

# Productivity Document and SaaS Workflows

## Overview

This umbrella covers office/document automation and SaaS workspace operations. The class-level goal is to turn user intent into concrete workspace changes or extracted artifacts while preserving IDs, links, and verification evidence.

## When to Use

- Google Workspace, Airtable, Notion, email, calendar, file, or record workflows.
- PowerPoint creation/editing, PDF edits, OCR/document extraction.
- Maps/geocoding/route/timezone lookups.
- Teams meeting summary pipeline operations.

## Workflow

1. Resolve the target workspace, account, document, table, or file before mutating anything.
2. For reads/extractions, return concise grounded summaries with source IDs or paths.
3. For writes, verify by reading back the changed record/document/file.
4. Preserve machine handles: URLs, document IDs, record IDs, file paths, job IDs.

## Concise project and technical proposals

When the user wants a project document to be concise, do not merely shorten sentences while keeping every implementation detail in place. Split the deliverable into:

- a concise main document containing the current problems, selected technical direction, major rollout stages, and approval-relevant boundaries; and
- a linked implementation-detail document containing data structures, format comparisons, pseudocode, compatibility mechanics, gray-release predicates, metrics, tests, and rollback details.

For this user's project proposals, make the background explicitly state the problems that exist now; a neutral description of the current system is not enough. When two changes have different risks or sequencing, show them as separate major stages and let each stage have its own allowlist, deterministic UID-bucket rollout, full-release condition, monitoring, and rollback boundary. Add native document references in both directions and read back both documents before reporting completion.

Detailed workflow: [`references/project-doc-splitting.md`](references/project-doc-splitting.md).

## Chat-ready HTML deliverables

When the user wants an HTML file that can be opened directly from chat, treat portability as part of correctness:

1. Produce a self-contained HTML file with CSS embedded in `<style>`; avoid relative stylesheets, scripts, fonts, images, and navigation dependencies unless packaging a complete archive was explicitly requested.
2. Keep the primary lesson/article usable without neighboring files. Relative course navigation may remain as a convenience, but the attached page's main content and styling must not depend on it.
3. Open the exact attachment path in a browser, inspect the rendered layout, and verify long tables/code blocks use safe wrapping or horizontal scrolling.
4. Attach the `.html` itself using the channel's native file mechanism and include its stable path in the completion report.
5. Treat explicit format constraints as hard requirements. If the user says “HTML only” or “不要 PDF”, do not generate, attach, or advertise a PDF fallback.
6. Do not assume a chat client will inline-preview HTML. Promise only that the attachment is self-contained and directly openable; if an alternate format is useful, ask first unless the user already authorized it.

Detailed checklist: [`references/chat-ready-html.md`](references/chat-ready-html.md).

## Specialist Notes

Absorbed tool-specific instructions are stored as `references/<old-skill>.md`; migrated support files are under `references/<old-skill>/...`.

## Common Pitfalls

- Confusing similarly named workspaces, bases, calendars, or documents.
- Treating a local file conversion as successful without opening or validating output.
- Dropping record/document IDs from the final response.

## Verification Checklist

- [ ] Target scope was resolved before mutation.
- [ ] Side effects were read back or otherwise verified.
- [ ] Final answer includes stable handles and any local paths.
