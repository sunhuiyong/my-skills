---
name: apple-apps
description: "Use for Apple personal-app workflows on macOS: Notes, Reminders, Messages, and Find My."
version: 1.0.0
author: Hermes Agent
license: MIT
platforms: [macos]
metadata:
  hermes:
    tags: [apple, macos, notes, reminders, imessage, findmy]
    related_skills: [macos-computer-use, obsidian]
---

# Apple Apps

## Overview

This umbrella skill covers the class of Apple personal-app automation Hermes can do on macOS:

- **Apple Notes** for synced notes
- **Apple Reminders** for synced tasks and due/alarm management
- **Messages / iMessage / SMS** for personal texting from macOS
- **Find My** for device and AirTag location lookups

These belong together because they are all user-facing Apple ecosystem apps with macOS permission requirements and cross-device sync semantics.

## When to Use

- User wants something to appear in an Apple app on their devices.
- User mentions Notes, Reminders, Messages/iMessage/SMS, or Find My.
- The right outcome is personal Apple ecosystem state, not just agent memory or a generic chat message.

## App Selection

### Apple Notes
Use for synced notes and lightweight note organization.
Do not use for Obsidian-style Markdown knowledge management.

Key limitation:
- editing notes with images/attachments is limited.

### Apple Reminders
Use for synced personal reminders and list management.

Key rule:
- `due` and `alarm` are different fields; an earlier nudge should be represented as an alarm, not by moving the due time.

### Messages / iMessage / SMS
Use for sending or reading personal Messages.app conversations.

Key rule:
- always confirm recipient and message content before sending.

### Find My
Use for locating devices or AirTags when the user owns them.

Key rule:
- there is no real CLI/API; this is UI-automation and screenshot/vision driven work.

## Shared Permission Model

Expect to need some combination of:
- Automation permission
- Full Disk Access
- Screen Recording
- app-specific macOS permissions

If the task is GUI-heavy or Find My driven, `macos-computer-use` may be the better companion skill.

## Relationship to GUI Automation

`macos-computer-use` remains a separate umbrella-grade skill. Use this Apple-apps umbrella for app selection and domain semantics; load `macos-computer-use` when the job requires direct GUI control, screen capture, element clicking, or background desktop driving.

This is especially relevant for Find My, which is conceptually an Apple app workflow but operationally often depends on GUI automation and vision.

## Common Pitfalls

1. Using Apple apps when the user really wanted agent memory or a cron alert.
2. Confusing reminder due time with alarm/notification time.
3. Sending a message without explicit confirmation of recipient/content.
4. Forgetting that Find My relies on UI automation rather than a supported API.
5. Ignoring macOS permission prompts.

## Verification Checklist

- [ ] Chosen the correct Apple app for the requested outcome
- [ ] Required macOS permissions are considered
- [ ] User-facing side effects were confirmed when appropriate
- [ ] Sync expectations match the Apple ecosystem use case
- [ ] App-specific limitations were accounted for
